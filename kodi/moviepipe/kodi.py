# kodi's json-rpc: its library and a plugin's folder (./delete.py,
# ./discover.py), and its own page of a film or a show (./person.py,
# ./discover.py's i)
import json

import xbmc

from arr import Error


def rpc(method, **params):
    found = json.loads(
        xbmc.executeJSONRPC(
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        )
    )
    if "error" in found:
        raise Error(f"kodi: {method}: {found['error'].get('message')}")
    return found.get("result") or {}


def files(directory, media="files", **params):
    # a folder of a plugin or a library, its items as kodi sees them
    return (
        rpc("Files.GetDirectory", directory=directory, media=media, **params).get(
            "files"
        )
        or []
    )


INFO = "Window.IsVisible(movieinformation)"


def show_info():
    # i: kodi's own page of the film or show in focus. it is a dialog, and
    # one already open under this page - the film the page was opened from -
    # does not open again above it: kodi fills that one where it is. closed
    # first, asked for again, it is the newest dialog and comes up on top
    if not xbmc.getCondVisibility(INFO):
        return
    xbmc.executebuiltin("Dialog.Close(movieinformation,true)")
    xbmc.executebuiltin("Action(Info)")
