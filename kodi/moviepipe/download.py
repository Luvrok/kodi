# what "Download…" does with a film or a show (the menu c, context.py, and
# tmdb helper's player, default.py): the film goes to radarr, the show to
# sonarr, the trackers' releases come in a list (releases.choose), the one
# picked downloads. nobody downloads on their own: nothing picked, nothing
# is added. a show asks which seasons, then each one's releases, one after
# another
import time

import xbmc
import xbmcgui

from arr import Api, Error, waiting
from releases import choose

# s: a film or a show looked up or added, radarr and sonarr wait for their
# servers of metadata (skyhook) up to 100 s
LOOKUP = 150


def lookup(radarr, tmdb):
    # a film radarr doesn't have: looked up, added, and then radarr
    # refreshes it in a command of its own with the film's other names and
    # translations. the trackers know the film by those, so the search
    # waits for that command
    m = radarr.get("/movie/lookup/tmdb", timeout=LOOKUP, tmdbId=tmdb)
    # wanted from the day it's announced, the profile keeps cams out
    m.update(radarr.new(), monitored=True, minimumAvailability="announced")
    m["addOptions"] = {"searchForMovie": False}
    m = radarr.post("/movie", m, timeout=LOOKUP)
    refreshed(radarr, m["id"])
    try:
        return radarr.get(f"/movie/{m['id']}")
    except Error:
        return m


def refreshed(radarr, movie):
    # radarr's "Refresh Movie" for it, waited for: with the tmdb title
    # alone a tracker search misses the film by its usual name
    monitor = xbmc.Monitor()
    for _ in range(LOOKUP):
        try:
            found = radarr.get("/command")
        except Error:
            return
        if not isinstance(found, list):
            return
        mine = [
            c
            for c in found
            if c.get("commandName") == "Refresh Movie"
            and movie in (c.get("body") or {}).get("movieIds", [])
        ]
        if not mine or all(c.get("status") not in ("queued", "started") for c in mine):
            return
        if monitor.waitForAbort(1):
            return


def movie(tmdb):
    radarr = Api("radarr")
    have = radarr.get("/movie", tmdbId=tmdb)
    added = not have
    if have:
        m = have[0]
    else:
        m = waiting(
            "Radarr",
            "Looking up the film…",
            lambda: lookup(radarr, tmdb),
        )
        if m is None:
            return
    if not m.get("isAvailable"):
        # still in cinemas (or earlier): nothing on the trackers, no release
        # to pick. a film just looked up leaves radarr again
        when = (m.get("digitalRelease") or m.get("inCinemas") or "")[:10]
        if added:
            try:
                radarr.delete(f"/movie/{m['id']}")
            except Error:
                pass
        raise Error(
            f"Not out yet{', digital ' + when if when else ''}: download it when it's out"
        )
    title = f"{m['title']} ({m['year']})"
    if choose(radarr, title, movieId=m["id"]) is None and added:
        # nothing picked: not even radarr's to look for later
        radarr.delete(f"/movie/{m['id']}")


def episodes(sonarr, series):
    # a show just added gets its episodes a few seconds later
    for _ in range(60):
        found = sonarr.get("/episode", seriesId=series)
        if found:
            return found
        time.sleep(1)
    raise Error("sonarr: the show has no episodes")


def track(sonarr, s, whole, chosen):
    # the add (its seasons monitored as asked) or, for a show sonarr has
    # already, the seasons asked for now. before: what was monitored
    # before this, to undo a season or an episode the user gives up
    added = not s.get("id")
    before = (
        {x["seasonNumber"]: x.get("monitored", False) for x in s["seasons"]}
        if not added
        else {}
    )
    if added:
        for x in s["seasons"]:
            x["monitored"] = whole and x["seasonNumber"] in chosen
        s.update(
            sonarr.new(),
            monitored=True,
            seasonFolder=True,
            seriesType="anime" if "Anime" in s.get("genres", []) else "standard",
        )
        s["addOptions"] = {"monitor": "skip", "searchForMissingEpisodes": False}
        s = sonarr.post("/series", s, timeout=LOOKUP)
    else:
        s = sonarr.get(f"/series/{s['id']}")
        wanted = all(
            x["monitored"] for x in s["seasons"] if x["seasonNumber"] in chosen
        )
        if (whole and not wanted) or not s["monitored"]:
            for x in s["seasons"]:
                x["monitored"] = x["monitored"] or (
                    whole and x["seasonNumber"] in chosen
                )
            s["monitored"] = True
            s = sonarr.put(f"/series/{s['id']}", s)
    return s, before


def show(tmdb, kind, season, episode):
    sonarr = Api("sonarr")
    found = waiting(
        "Sonarr",
        "Looking up the show…",
        lambda: sonarr.get("/series/lookup", timeout=LOOKUP, term=f"tmdb:{tmdb}"),
    )
    if found is None:
        return
    if not found:
        raise Error("sonarr didn't find the show")
    s = found[0]
    title = s["title"]

    if kind == "tvshow":
        numbers = [x["seasonNumber"] for x in s["seasons"] if x["seasonNumber"] > 0]
        picked = xbmcgui.Dialog().multiselect(
            f"{title}: seasons", [f"Season {n}" for n in numbers]
        )
        if not picked:
            return
        chosen = [numbers[i] for i in picked]
    else:
        chosen = [season]
    # an episode alone: none of its season
    whole = kind != "episode"
    added = not s.get("id")

    tracked = waiting(
        title, "Adding the show…", lambda: track(sonarr, s, whole, chosen)
    )
    if tracked is None:
        return
    s, before = tracked

    found = waiting(
        title, "Waiting for the episodes…", lambda: episodes(sonarr, s["id"])
    )
    if found is None:
        return
    got = False
    if not whole:
        name = f"{title} S{season:02}E{episode:02}"
        ep = next(
            (
                e
                for e in found
                if (e["seasonNumber"], e["episodeNumber"]) == (season, episode)
            ),
            None,
        )
        if ep is None:
            raise Error(f"sonarr: no episode {name}")
        was = ep.get("monitored", False)
        sonarr.put("/episode/monitor", {"episodeIds": [ep["id"]], "monitored": True})
        got = choose(sonarr, name, seriesId=s["id"], episodeId=ep["id"]) is not None
        if not got and not was:
            # given up: sonarr's next rss sync would find it itself
            sonarr.put(
                "/episode/monitor", {"episodeIds": [ep["id"]], "monitored": False}
            )
    else:
        # one season's releases after another, esc on one goes to the next
        skipped = []
        for n in chosen:
            if (
                choose(sonarr, f"{title}, season {n}", seriesId=s["id"], seasonNumber=n)
                is None
            ):
                skipped.append(n)
        got = len(skipped) < len(chosen)
        # a season wanted only for this and given up is not wanted: sonarr
        # would find one itself
        skipped = [n for n in skipped if not before.get(n)]
        if skipped and not added:
            s = sonarr.get(f"/series/{s['id']}")
            for x in s["seasons"]:
                if x["seasonNumber"] in skipped:
                    x["monitored"] = False
            sonarr.put(f"/series/{s['id']}", s)
    if not got and added:
        sonarr.delete(f"/series/{s['id']}")
