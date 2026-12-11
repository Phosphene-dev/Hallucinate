"""What a screen reader finds on every page: each control it would announce has a name, and each enabled one can
be reached from the keyboard. Walks Qt's accessibility tree (the one a screen reader reads), not the QML items."""
from PySide6.QtCore import Q_ARG, QMetaObject, Qt
from PySide6.QtGui import QAccessible
from test_screens import PAGES, app_window  # noqa: F401

NAMED = {QAccessible.Role.Button, QAccessible.Role.CheckBox, QAccessible.Role.RadioButton, QAccessible.Role.ComboBox,
         QAccessible.Role.Slider, QAccessible.Role.EditableText, QAccessible.Role.SpinBox, QAccessible.Role.MenuItem,
         QAccessible.Role.PageTab, QAccessible.Role.Link, QAccessible.Role.ListItem}
FOCUSED = {QAccessible.Role.Button, QAccessible.Role.CheckBox, QAccessible.Role.RadioButton, QAccessible.Role.ComboBox,
           QAccessible.Role.Slider}


def _walk(iface, nameless, unreachable, depth=0):
    if iface is None or not iface.isValid() or depth > 80:
        return
    state, role = iface.state(), iface.role()
    if not state.invisible:
        name = (iface.text(QAccessible.Text.Name) or "").strip()
        obj = iface.object()
        what = (role.name, obj.metaObject().className().split("_QML")[0] if obj is not None else "",
                str(obj.property("placeholderText") or obj.property("text") or "")[:50] if obj is not None else "")
        # (Qt reads no name out for a password field: its description, the placeholder or one set, stands in)
        described = state.passwordEdit and (iface.text(QAccessible.Text.Description) or "").strip()
        if role in NAMED and not name and not described:
            nameless.append(what)
        if role in FOCUSED and not state.focusable and not state.disabled:
            unreachable.append((*what[:2], name))
    for i in range(iface.childCount()):
        _walk(iface.child(i), nameless, unreachable, depth + 1)


def test_every_control_has_a_name_and_can_be_reached_from_the_keyboard(qapp, app_window):  # noqa: F811
    window, objects, warnings = app_window
    QAccessible.setActive(True)
    library, user_lib = objects["library"], objects["userLib"]
    song = library.allTracks()[0]
    pid = user_lib.createPlaylist("Screen reader")
    user_lib.addToPlaylist(pid, song["path"])
    steps = [(page, "go", (page,)) for page in (*PAGES, "stations", "podcasts", "genres")]
    steps += [("album", "openAlbum", (song["album_key"],)), ("artist", "openArtist", (song["album_artist"],)),
              ("playlist", "openPlaylist", (pid, "Screen reader")), ("search", "showSearch", ())]
    found = {}
    try:
        for page, method, args in steps:
            QMetaObject.invokeMethod(window, method, Qt.ConnectionType.DirectConnection,
                                     *[Q_ARG("QVariant", a) for a in args])
            for _ in range(3):
                qapp.processEvents()
            nameless, unreachable = [], []
            _walk(QAccessible.queryAccessibleInterface(window), nameless, unreachable)
            if nameless or unreachable:
                found[page] = {"no name": sorted(set(nameless)), "not reachable": sorted(set(unreachable))}
    finally:
        user_lib.deletePlaylist(pid)
        QAccessible.setActive(False)
    assert not found, found
    assert not warnings, warnings[:3]
