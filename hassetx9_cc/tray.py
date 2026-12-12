"""tray: a StatusNotifierItem icon with a small menu.

GTK4 and libadwaita have no tray API, and libayatana-appindicator is a GTK3
library that cannot be loaded next to GTK4 in the same process.  So the icon and
its menu are spoken directly over the session bus: org.kde.StatusNotifierItem
for the icon and com.canonical.dbusmenu for the menu.  Every host that draws SNI
icons understands that — KDE, Waybar, Quickshell, the GNOME AppIndicator
extension, Xfce with the plugin.

If no host is around the module simply reports `active = False` and the window
keeps its old behaviour (closing it quits).
"""
import os

from gi.repository import Gio, GLib

from .i18n import tr

WATCHER = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
MENU = "com.canonical.dbusmenu"
PROPS = "org.freedesktop.DBus.Properties"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"

_ID_SHOW = 1
_ID_SEP1 = 2
_ID_AUTOSTART = 3
_ID_SEP2 = 4
_ID_QUIT = 5

_NODE = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <method name="Activate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="ContextMenu">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="Scroll">
      <arg name="delta" type="i" direction="in"/>
      <arg name="orientation" type="s" direction="in"/>
    </method>
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconPixmap" type="a(iiay)" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
  </interface>
  <interface name="com.canonical.dbusmenu">
    <property name="Version" type="u" access="read"/>
    <property name="TextDirection" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconThemePath" type="as" access="read"/>
    <method name="GetLayout">
      <arg name="parentId" type="i" direction="in"/>
      <arg name="recursionDepth" type="i" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="revision" type="u" direction="out"/>
      <arg name="layout" type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="properties" type="a(ia{sv})" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg name="id" type="i" direction="in"/>
      <arg name="name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="Event">
      <arg name="id" type="i" direction="in"/>
      <arg name="eventId" type="s" direction="in"/>
      <arg name="data" type="v" direction="in"/>
      <arg name="timestamp" type="u" direction="in"/>
    </method>
    <method name="EventGroup">
      <arg name="events" type="a(isvu)" direction="in"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <method name="AboutToShow">
      <arg name="id" type="i" direction="in"/>
      <arg name="needUpdate" type="b" direction="out"/>
    </method>
    <method name="AboutToShowGroup">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="updatesNeeded" type="ai" direction="out"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <signal name="LayoutUpdated">
      <arg name="revision" type="u"/>
      <arg name="parent" type="i"/>
    </signal>
    <signal name="ItemsPropertiesUpdated">
      <arg name="updatedProps" type="a(ia{sv})"/>
      <arg name="removedProps" type="a(ias)"/>
    </signal>
  </interface>
  <interface name="org.freedesktop.DBus.Properties">
    <method name="Get">
      <arg name="interface_name" type="s" direction="in"/>
      <arg name="property_name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="GetAll">
      <arg name="interface_name" type="s" direction="in"/>
      <arg name="values" type="a{sv}" direction="out"/>
    </method>
    <method name="Set">
      <arg name="interface_name" type="s" direction="in"/>
      <arg name="property_name" type="s" direction="in"/>
      <arg name="value" type="v" direction="in"/>
    </method>
  </interface>
</node>
"""


def _icon_base():
    here = os.path.dirname(os.path.abspath(__file__))
    return [
        (os.path.join(here, "..", "icons", "png"), "hassetx9-controlcenter-%d.png"),
        (os.path.join("/usr/share/icons/hicolor/64x64/apps"), "hassetx9-controlcenter.png"),
        (os.path.join("/usr/share/icons/hicolor/128x128/apps"), "hassetx9-controlcenter.png"),
        (os.path.join(here, "..", "icons"), "hassetx9-controlcenter.svg"),
    ]


def _pixmaps():
    """tsx icon as ARGB32 rows, which is what StatusNotifierItem expects"""
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
    except Exception:
        return []
    out = []
    for base, pattern in _icon_base():
        if "%d" in pattern:
            files = [(size, os.path.join(base, pattern % size)) for size in (64, 128)]
        else:
            files = [(64, os.path.join(base, pattern))]
        for size, path in files:
            if not os.path.exists(path) or path.endswith(".svg"):
                continue
            try:
                pix = GdkPixbuf.Pixbuf.new_from_file(path)
                pix = pix.add_alpha(True, 0, 0, 0) if not pix.get_has_alpha() else pix
                w, h = pix.get_width(), pix.get_height()
                n, stride, data = pix.get_n_channels(), pix.get_rowstride(), pix.get_pixels()
                rows = bytearray()
                for y in range(h):
                    row = data[y * stride:y * stride + w * n]
                    for x in range(w):
                        r, g, b = row[x * n], row[x * n + 1], row[x * n + 2]
                        a = row[x * n + 3] if n == 4 else 255
                        rows += bytes((a, r, g, b))
                out.append((w, h, bytes(rows)))
            except Exception:
                continue
        if out:
            break
    return out


class Tray:
    """the icon and menu; `active` is True once a host has taken the item"""

    def __init__(self, on_show, on_quit, autostart_get, autostart_set, title, subtitle):
        self._on_show = on_show
        self._on_quit = on_quit
        self._autostart_get = autostart_get
        self._autostart_set = autostart_set
        self._title = title
        self._subtitle = subtitle
        self._pixmaps = _pixmaps()
        self._revision = 1
        self._connection = None
        self._active = False
        self._seen = False
        self._name = "org.kde.StatusNotifierItem-%d-1" % os.getpid()
        self._watcher_sub = None
        node = Gio.DBusNodeInfo.new_for_xml(_NODE)
        self._item_ifaces = [i for i in node.interfaces
                             if i.name in (ITEM, PROPS)]
        self._menu_ifaces = [i for i in node.interfaces
                             if i.name in (MENU, PROPS)]
        Gio.bus_own_name(Gio.BusType.SESSION, self._name, Gio.BusNameOwnerFlags.NONE,
                         self._on_bus, self._on_name_acquired, self._on_name_lost)

    # ---- lifecycle -------------------------------------------------------
    @property
    def active(self):
        return self._active

    def _on_bus(self, connection, _name):
        self._connection = connection
        for iface in self._item_ifaces:
            connection.register_object(ITEM_PATH, iface, self._call, None, None)
        for iface in self._menu_ifaces:
            connection.register_object(MENU_PATH, iface, self._call, None, None)
        self._watch_watcher(connection)

    def _on_name_acquired(self, connection, _name):
        # the watcher checks that the name exists, so register only now that it does
        self._register(connection)

    def _on_name_lost(self, *_):
        self._active = False

    def _watch_watcher(self, connection):
        if self._watcher_sub is not None:
            return
        self._watcher_sub = connection.signal_subscribe(
            "org.freedesktop.DBus", "org.freedesktop.DBus.NameOwnerChanged",
            None, "/org/freedesktop/DBus", None,
            Gio.DBusSignalFlags.NONE, self._watcher_changed)

    def _watcher_changed(self, connection, _sender, _path, _iface, _signal, params):
        name, _old, new = params.unpack()
        if name == WATCHER and new and not self._seen:
            self._register(connection)

    def _register(self, connection):
        try:
            connection.call_sync(WATCHER, WATCHER_PATH, WATCHER,
                                 "RegisterStatusNotifierItem",
                                 GLib.Variant("(s)", (self._name,)), None,
                                 Gio.DBusCallFlags.NONE, 2000, None)
            host = connection.call_sync(
                WATCHER, WATCHER_PATH, PROPS, "Get",
                GLib.Variant("(ss)", (WATCHER, "IsStatusNotifierHostRegistered")),
                None, Gio.DBusCallFlags.NONE, 2000, None)
            self._active = bool(host.unpack()[0])
        except GLib.Error:
            self._active = False
        self._seen = self._active
        return self._active

    # ---- properties ------------------------------------------------------
    @staticmethod
    def _text(value):
        return value() if callable(value) else value

    def _item_props(self):
        return {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", "hassetx9-controlcenter"),
            "Title": GLib.Variant("s", self._text(self._title)),
            "Status": GLib.Variant("s", "Active"),
            "IconName": GLib.Variant("s", "hassetx9-controlcenter"),
            "IconPixmap": GLib.Variant("a(iiay)", self._pixmaps),
            "Menu": GLib.Variant("o", MENU_PATH),
            "ItemIsMenu": GLib.Variant("b", False),
            "ToolTip": GLib.Variant("(sa(iiay)ss)",
                                    ("hassetx9-controlcenter", self._pixmaps,
                                     self._text(self._title),
                                     self._text(self._subtitle))),
        }

    def _menu_props(self):
        return {
            "Version": GLib.Variant("u", 3),
            "TextDirection": GLib.Variant("s", "ltr"),
            "Status": GLib.Variant("s", "normal"),
            "IconThemePath": GLib.Variant("as", []),
        }

    def _props(self, iface):
        if iface == ITEM:
            return self._item_props()
        if iface == MENU:
            return self._menu_props()
        return {}

    # ---- menu ------------------------------------------------------------
    def _item(self, item_id):
        """id -> the dbusmenu property dict"""
        if item_id == _ID_SHOW:
            return {"label": GLib.Variant("s", tr("tray.show"))}
        if item_id == _ID_SEP1 or item_id == _ID_SEP2:
            return {"type": GLib.Variant("s", "separator")}
        if item_id == _ID_AUTOSTART:
            try:
                checked = bool(self._autostart_get())
            except Exception:
                checked = False
            return {
                "label": GLib.Variant("s", tr("tray.autostart")),
                "toggle-type": GLib.Variant("s", "checkmark"),
                "toggle-state": GLib.Variant("i", 1 if checked else 0),
            }
        if item_id == _ID_QUIT:
            return {"label": GLib.Variant("s", tr("tray.quit"))}
        return None

    def _layout(self, parent_id, depth=2):
        props = self._item(parent_id) if parent_id else {}
        if props is None:
            return None
        children = []
        if parent_id == 0 and depth != 0:
            for child_id in (_ID_SHOW, _ID_SEP1, _ID_AUTOSTART, _ID_SEP2, _ID_QUIT):
                child = self._layout(child_id, depth - 1)
                if child is not None:
                    children.append(GLib.Variant("v", child))
        return GLib.Variant("(ia{sv}av)", (parent_id, props, children))

    def _bump(self):
        self._revision += 1
        if self._connection is not None:
            self._connection.emit_signal(None, MENU_PATH, MENU, "LayoutUpdated",
                                         GLib.Variant("(ui)", (self._revision, 0)))

    # ---- calls -----------------------------------------------------------
    def _call(self, connection, _sender, path, iface, method, params, invocation):
        try:
            if iface == ITEM:
                if method in ("Activate", "SecondaryActivate", "ContextMenu"):
                    self._on_show()
                invocation.return_value(None)
                return
            if iface == MENU:
                self._menu_call(connection, method, params, invocation)
                return
            if iface == PROPS:
                self._props_call(connection, path, method, params, invocation)
                return
        except Exception as exc:                     # never kill the bus loop
            invocation.return_dbus_error("org.freedesktop.DBus.Error.Failed", str(exc))
            return
        invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", method)

    def _props_call(self, connection, path, method, params, invocation):
        if method == "Get":
            iface, name = params.unpack()
            value = self._props(iface).get(name)
            if value is None:
                invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownProperty", name)
                return
            invocation.return_value(GLib.Variant("(v)", (value,)))
            return
        if method == "GetAll":
            (iface,) = params.unpack()
            invocation.return_value(GLib.Variant("(a{sv})", (self._props(iface),)))
            return
        invocation.return_dbus_error("org.freedesktop.DBus.Error.PropertyReadOnly", method)

    def _menu_call(self, connection, method, params, invocation):
        if method == "GetLayout":
            parent_id, depth, _names = params.unpack()
            layout = self._layout(parent_id, depth)
            if layout is None:
                invocation.return_dbus_error("com.canonical.dbusmenu.Error", "no such item")
                return
            invocation.return_value(GLib.Variant.new_tuple(
                GLib.Variant("u", self._revision), layout))
            return
        if method == "GetGroupProperties":
            ids, _names = params.unpack()
            wanted = ids or [0, _ID_SHOW, _ID_SEP1, _ID_AUTOSTART, _ID_SEP2, _ID_QUIT]
            rows = []
            for item_id in wanted:
                props = self._item(item_id) if item_id else self._item(_ID_SHOW)
                if props is not None:
                    rows.append((item_id, props))
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (rows,)))
            return
        if method == "GetProperty":
            item_id, name = params.unpack()
            props = self._item(item_id) or {}
            value = props.get(name)
            if value is None:
                invocation.return_dbus_error("com.canonical.dbusmenu.Error", "no such property")
                return
            invocation.return_value(GLib.Variant("(v)", (value,)))
            return
        if method == "Event":
            item_id, event_id, _data, _time = params.unpack()
            self._menu_event(item_id, event_id)
            invocation.return_value(None)
            return
        if method == "EventGroup":
            (events,) = params.unpack()
            for item_id, event_id, _data, _time in events:
                self._menu_event(item_id, event_id)
            invocation.return_value(GLib.Variant("(ai)", ([],)))
            return
        if method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
            return
        if method == "AboutToShowGroup":
            invocation.return_value(GLib.Variant("(aiai)", ([], [])))
            return
        invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", method)

    def _menu_event(self, item_id, event_id):
        if event_id != "clicked":
            return
        if item_id == _ID_SHOW:
            self._on_show()
        elif item_id == _ID_AUTOSTART:
            try:
                self._autostart_set(not self._autostart_get())
            except Exception:
                pass
            self._bump()
        elif item_id == _ID_QUIT:
            self._on_quit()
