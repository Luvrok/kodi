# the menu (c) of a film, show, season or episode (addon.xml): "Download…"
# with its tmdb id and "Delete from disk" with its id in kodi's library.
# ./download.py and ./delete.py do it
import sys

import xbmcgui

from arr import Error, error
from delete import delete
from download import movie, show


def main():
    tag = sys.listitem.getVideoInfoTag()
    kind = tag.getMediaType()
    try:
        if sys.argv[1] == "delete":
            delete(kind, tag.getDbId())
        elif kind == "movie":
            movie(int(tag.getUniqueID("tmdb")))
        elif kind == "tvshow":
            show(int(tag.getUniqueID("tmdb")), kind, None, None)
        else:
            show(int(tag.getUniqueID("tvshow.tmdb")), kind, tag.getSeason(), tag.getEpisode())
    except Error as e:
        error(e)
    except Exception as e:  # noqa: BLE001 - show what the plugin would hide
        xbmcgui.Dialog().ok("Movie pipe", f"{type(e).__name__}: {e}")


main()
