# a film's or a show's similar page (resources/skins/Default/1080i/
# moviepipe-similar.xml): what tmdb recommends for it, a wall of posters, the
# tile in focus and its info on top. the film page's SIMILAR button
# (../skin-gruvbox/1080i/Includes_MoviePipe.xml) opens it, a dialog over that
# page so esc is back there. enter on a film is its player (Download...), on
# a show its page; i the page of either, c its menu, t its trailer, o its
# tmdb page in the browser, r the wall again
import threading
import time

import xbmc
import xbmcgui

from browser import browse, url
from keys import letter
from kodi import show_info
from tmdb import helper, info, settle
from trailer import trailer
from windows import window

# the posters, and whether the page has any (the empty label)
ROW = 500


class Similar(xbmcgui.WindowXMLDialog):
    def onInit(self):
        if getattr(self, "started", False):
            return
        self.started = True
        self.closing = False
        self.loads = 0
        self.stamp = ""
        self.setProperty(
            "title", "Similar shows" if self.kind == "tv" else "Similar films"
        )
        self.setProperty("sub", "TMDb recommendations")
        self.setProperty("empty", "Loading…")
        self.show()

    def gone(self):
        return self.closing

    def show(self):
        # nextpage=false: one page of posters, no next tile at the end
        params = {
            "info": "recommendations",
            "tmdb_type": self.kind,
            "tmdb_id": self.tmdb,
            "nextpage": "false",
        }
        if self.stamp:
            # r: a new path, tmdb helper asked again
            params["reload"] = self.stamp
        self.loads += 1
        threading.Thread(
            target=self.loaded, args=(self.loads, helper(**params)), daemon=True
        ).start()

    def loaded(self, load, path):
        # the old posters (or none) stay till this page is in
        if self.gone() or load != self.loads:
            return
        self.setProperty("path", path)
        found = settle(ROW, self.gone)
        if self.gone() or load != self.loads:
            return
        self.setProperty("empty", "" if found else "Nothing on TMDb")
        if found:
            self.first(ROW)
            # the window opened empty: kodi's focus request came before the
            # posters did, ask again now
            xbmc.executebuiltin(f"SetFocus({ROW})")

    def first(self, cid):
        # asked from a thread: the window may be gone by now
        try:
            self.getControl(cid).selectItem(0)
        except RuntimeError:
            pass

    def focused(self, label):
        return info(f"Container({ROW}).ListItem.{label}")

    def item_tmdb(self):
        # a tmdb helper list item: its unique id or the property
        return self.focused("UniqueID(tmdb)") or self.focused("Property(tmdb_id)")

    def onAction(self, action):
        a = action.getId()
        key = letter(action)
        if a in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU):
            self.closing = True
            self.close()
        elif key == "r":
            self.stamp = str(time.time())
            self.setProperty("empty", "Loading…")
            self.show()
        elif self.getFocusId() != ROW:
            return
        elif a == xbmcgui.ACTION_SHOW_INFO:
            # kodi's page of the film or show in focus; the wall stays under
            # it, esc back here
            if self.item_tmdb():
                show_info()
        elif key == "t":
            found = self.item_tmdb()
            if found:
                trailer(self.kind, found)
        elif key == "o":
            found = self.item_tmdb()
            if found:
                browse(url("tmdb", self.kind, found))


def similar(kind="movie", tmdb=None):
    # an id, or nothing (the button is only there for films and shows tmdb
    # knows)
    try:
        tmdb = int(tmdb)
    except (TypeError, ValueError):
        return
    # a dialog over the page it came from: esc is back there
    w = window(
        Similar,
        "moviepipe-similar.xml",
        kind="tv" if kind == "tv" else "movie",
        tmdb=tmdb,
    )
    w.doModal()
    w.closing = True
    del w
