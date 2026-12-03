# a film's or a show's stills (resources/skins/Default/1080i/
# moviepipe-stills.xml): the info page's row of frames opens it on enter, a
# lightbox over that page: the picture 1520x855, the page dimmed, left/right
# browse, esc back. the frames are tmdb's fanart list through tmdb helper;
# the row itself only has the thumbnails
import xbmcgui

from arr import notify
from kodi import files
from tmdb import HELPER, info
from windows import window


class Stills(xbmcgui.WindowXMLDialog):
    def onInit(self):
        if getattr(self, "started", False):
            return
        self.started = True
        self.index = max(0, min(len(self.images) - 1, self.start))
        self.show()

    def show(self):
        self.setProperty("image", self.images[self.index])
        self.setProperty(
            "count", f"{self.title} · {self.index + 1} / {len(self.images)}"
        )

    def onAction(self, action):
        a = action.getId()
        if a in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU):
            self.close()
        elif a == xbmcgui.ACTION_MOVE_LEFT:
            self.index = (self.index - 1) % len(self.images)
            self.show()
        elif a == xbmcgui.ACTION_MOVE_RIGHT:
            self.index = (self.index + 1) % len(self.images)
            self.show()


def images(kind, tmdb):
    # tmdb helper's fanart of the film or show: a file item per backdrop,
    # its path the picture
    path = f"{HELPER}?info=fanart&tmdb_type={kind}&tmdb_id={tmdb}"
    found = files(path, media="files")
    # the lightbox is 1520 wide: the original, not the list's w1280 thumb
    return [
        (f.get("file") or (f.get("art") or {}).get("thumb")).replace(
            "/w1280/", "/original/"
        )
        for f in found
        if f.get("file") or (f.get("art") or {}).get("thumb")
    ]


def stills(kind="movie", tmdb=None, start=1):
    # start: the row's CurrentItem (1-based), the picture that was entered
    try:
        tmdb = int(tmdb)
        start = max(0, int(start or 1) - 1)
    except (TypeError, ValueError):
        return
    found = images("tv" if kind == "tv" else "movie", tmdb)
    if not found:
        notify("Movie pipe", "No stills on TMDb")
        return
    title = (
        info("Window(Home).Property(moviepipe.title)")
        or info("ListItem.Title")
        or "Stills"
    )
    # a dialog over the info page: esc is back there
    w = window(
        Stills,
        "moviepipe-stills.xml",
        images=found,
        start=start,
        title=title,
    )
    w.doModal()
    del w
