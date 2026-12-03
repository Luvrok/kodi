# what "Delete from disk" does (the menu c, context.py): radarr or sonarr
# delete it with its files (they can, kodi can't write there), kodi's
# library forgets it. radarr and sonarr don't download it again: the film
# or show is gone from them, a season or an episode isn't wanted any more.
# what they don't have (a pack downloaded before they were installed, or
# added to kodi by hand) kodi deletes itself
import os
import shutil

import xbmcgui

from arr import Api, C, Error, notify
from kodi import rpc


def inside(path, folder):
    # a file or folder of kodi's under radarr's or sonarr's folder. an empty
    # one (a film radarr has with no path yet) is under no folder
    if not path or not folder:
        return False
    folder = folder.rstrip("/") + "/"
    return (path.rstrip("/") + "/").startswith(folder)


def erase(path):
    # a film radarr doesn't know (downloaded before it was installed, or
    # added to kodi by hand): its file and what is named after it - kodi's
    # nfo and art (Name-poster.png), subtitles (Name.ru.srt) - then the
    # folder if that left it empty. the library's files are kodi's user's,
    # so kodi can do this itself
    folder, name = os.path.split(path)
    stem = os.path.splitext(name)[0]
    try:
        names = os.listdir(folder)
    except OSError as e:
        raise Error(f"can't delete {path}: {e.strerror}")
    if name not in names:
        raise Error(f"can't delete {path}: it isn't there")
    for entry in names:
        if (
            entry == name
            or entry.startswith(stem + ".")
            or entry.startswith(stem + "-")
        ):
            try:
                os.remove(os.path.join(folder, entry))
            except OSError as e:
                raise Error(f"can't delete {entry}: {e.strerror}")
    try:
        os.rmdir(folder)  # only when nothing else is left in it
    except OSError:
        pass


def kodi_files(show, season=None):
    # a show's files in kodi's library: kodi keeps them when they are gone
    # from the disk, so this is what a stale show is forgotten by
    params = {"tvshowid": show, "properties": ["file"]}
    if season is not None:
        params["season"] = season
    found = rpc("VideoLibrary.GetEpisodes", **params).get("episodes") or []
    return [x["file"] for x in found if x.get("file")]


def erase_show(folder, files):
    # a show sonarr doesn't know (a pack downloaded before it was
    # installed, or added to kodi by hand): its folder whole, the way
    # sonarr deletes a show, when kodi gave one under the library's. kodi
    # gives the folder the episodes are in, so a library that keeps
    # several shows in one folder falls back to the files one by one and
    # the folders that leaves empty
    root = os.path.normpath(C["library"]["sonarr"])
    folder = os.path.normpath(folder) if folder else ""
    if folder and folder != root and inside(folder, root) and os.path.isdir(folder):
        try:
            shutil.rmtree(folder)
        except OSError as e:
            raise Error(f"can't delete {folder}: {e.strerror}")
        return
    for path in files:
        if os.path.exists(path):
            erase(path)


def ids(details):
    unique = details.get("uniqueid") or {}

    def number(key):
        try:
            return int(unique.get(key) or 0)
        except ValueError:
            return 0

    return number("tmdb"), number("tvdb"), unique.get("imdb") or ""


def delete(kind, dbid):
    # kodi's own record of it: its files and ids, the show of a season or an
    # episode
    if kind == "movie":
        d = rpc(
            "VideoLibrary.GetMovieDetails",
            movieid=dbid,
            properties=["file", "uniqueid", "title", "year"],
        )["moviedetails"]
        tmdb, _, imdb = ids(d)
        radarr = Api("radarr")
        m = next(
            (
                m
                for m in radarr.get("/movie")
                if (tmdb and m.get("tmdbId") == tmdb)
                or (imdb and m.get("imdbId") == imdb)
                or inside(d["file"], m.get("path"))
            ),
            None,
        )
        if m is None:
            # not radarr's (downloaded before it was installed, say): its
            # file still is kodi's, so delete that one and forget the film
            name = f"{d['title']} ({d['year']})" if d.get("year") else d["title"]
            if not xbmcgui.Dialog().yesno(
                "Delete from disk",
                f"{name}\n\nRadarr doesn't have this film. Its file is deleted from the disk and Kodi forgets it, so it won't be downloaded again.",
            ):
                return
            erase(d["file"])
            rpc("VideoLibrary.RemoveMovie", movieid=dbid)
            notify(name, "Deleted")
            return
        name = f"{m['title']} ({m['year']})"
        if not xbmcgui.Dialog().yesno(
            "Delete from disk",
            f"{name}\n\nRadarr deletes the film and its files. It won't be downloaded again.",
        ):
            return
        radarr.delete(
            f"/movie/{m['id']}", deleteFiles="true", addImportExclusion="false"
        )
        rpc("VideoLibrary.RemoveMovie", movieid=dbid)
        notify(name, "Deleted")
        return

    if kind == "tvshow":
        show = dbid
    elif kind == "season":
        found = rpc(
            "VideoLibrary.GetSeasonDetails",
            seasonid=dbid,
            properties=["tvshowid", "season"],
        )["seasondetails"]
        show, number = found["tvshowid"], found["season"]
    else:
        e = rpc(
            "VideoLibrary.GetEpisodeDetails",
            episodeid=dbid,
            properties=["tvshowid", "season", "episode"],
        )["episodedetails"]
        show = e["tvshowid"]
    d = rpc(
        "VideoLibrary.GetTVShowDetails",
        tvshowid=show,
        properties=["file", "uniqueid", "title"],
    )["tvshowdetails"]
    tmdb, tvdb, imdb = ids(d)
    sonarr = Api("sonarr")
    s = next(
        (
            s
            for s in sonarr.get("/series")
            if (tmdb and s.get("tmdbId") == tmdb)
            or (tvdb and s.get("tvdbId") == tvdb)
            or (imdb and s.get("imdbId") == imdb)
            or inside(d["file"], s.get("path"))
        ),
        None,
    )
    if s is None:
        # not sonarr's (a pack downloaded before it was installed, say):
        # the library's files are kodi's user's, so delete those and
        # forget what was asked for
        if kind == "tvshow":
            name = d["title"]
            said = "Its folder is deleted from the disk and Kodi forgets the show"
        elif kind == "season":
            name = f"{d['title']}, season {number}"
            said = "Its files are deleted from the disk and Kodi forgets them"
        else:
            name = f"{d['title']} S{e['season']:02}E{e['episode']:02}"
            said = "Its file is deleted from the disk and Kodi forgets it"
        if not xbmcgui.Dialog().yesno(
            "Delete from disk",
            f"{name}\n\nSonarr doesn't have this show. {said}, so it won't be downloaded again.",
        ):
            return
        if kind == "tvshow":
            erase_show(d["file"], kodi_files(show))
            rpc("VideoLibrary.RemoveTVShow", tvshowid=show)
        else:
            paths = kodi_files(show, number) if kind == "season" else [e["file"]]
            for path in paths:
                if os.path.exists(path):
                    erase(path)
            # kodi drops what's gone from that show's folder
            if d["file"]:
                rpc(
                    "VideoLibrary.Clean",
                    directory=os.path.join(d["file"], ""),
                    showdialogs=False,
                )
        notify(name, "Deleted")
        return

    if kind == "tvshow":
        if not xbmcgui.Dialog().yesno(
            "Delete from disk",
            f"{s['title']}\n\nSonarr deletes the show and all its files. It won't be downloaded again.",
        ):
            return
        sonarr.delete(
            f"/series/{s['id']}", deleteFiles="true", addImportListExclusion="false"
        )
        rpc("VideoLibrary.RemoveTVShow", tvshowid=show)
        notify(s["title"], "Deleted")
        return

    if kind == "season":
        name = f"{s['title']}, season {number}"
        mine = [
            x
            for x in sonarr.get("/episode", seriesId=s["id"])
            if x["seasonNumber"] == number
        ]
    else:
        name = f"{s['title']} S{e['season']:02}E{e['episode']:02}"
        mine = [
            x
            for x in sonarr.get("/episode", seriesId=s["id"])
            if (x["seasonNumber"], x["episodeNumber"]) == (e["season"], e["episode"])
        ]
    files = sorted({x["episodeFileId"] for x in mine if x.get("episodeFileId")})
    if not xbmcgui.Dialog().yesno(
        "Delete from disk",
        f"{name}\n\nSonarr deletes its files ({len(files)}) and stops wanting it, so it won't be downloaded again.",
    ):
        return
    # not wanted first: with the files gone a wanted one is missing, and
    # missing is what sonarr goes and looks for
    if mine:
        sonarr.put(
            "/episode/monitor",
            {"episodeIds": [x["id"] for x in mine], "monitored": False},
        )
    if kind == "season":
        s = sonarr.get(f"/series/{s['id']}")
        for x in s["seasons"]:
            if x["seasonNumber"] == number:
                x["monitored"] = False
        sonarr.put(f"/series/{s['id']}", s)
    if files:
        sonarr.call("DELETE", "/episodefile/bulk", {"episodeFileIds": files})
    # kodi drops what's gone from that show's folder
    rpc("VideoLibrary.Clean", directory=os.path.join(d["file"], ""), showdialogs=False)
    notify(name, "Deleted")
