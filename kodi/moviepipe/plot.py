# the film page's full description: the plot over three lines opens kodi's
# text viewer with all of it. the plugin runs on the info page, its ListItem
# is the film, so the text does not travel in the plugin path
import xbmcgui

from tmdb import info


def plot():
    # the plugin runs on the info page: its ListItem is the film
    text = info("ListItem.Plot")
    if not text:
        return
    title = info("ListItem.Title") or "Plot"
    xbmcgui.Dialog().textviewer(title, text)
