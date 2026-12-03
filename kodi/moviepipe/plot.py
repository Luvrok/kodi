# the full text of the film page's plot and the person page's bio, in kodi's
# viewer. the plot runs on the info page, its ListItem is the film. the bio
# is not a ListItem: person.py keeps it on Home while its page is open
import xbmcgui

from tmdb import info


def plot():
    # the plugin runs on the info page: its ListItem is the film
    text = info("ListItem.Plot")
    if not text:
        return
    title = info("ListItem.Title") or "Plot"
    xbmcgui.Dialog().textviewer(title, text)


def bio():
    home = xbmcgui.Window(10000)
    text = home.getProperty("moviepipe.bio")
    if not text:
        return
    title = home.getProperty("moviepipe.bio.title") or "Biography"
    xbmcgui.Dialog().textviewer(title, text)
