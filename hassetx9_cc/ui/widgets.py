"""widgets: the colour wheel and the fan curve, both drawn with Cairo and dragged with a mouse."""
import math

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, GObject  # noqa: E402

from .. import core  # noqa: E402

_wheel = None


def wheel_surface(size=288):
    """the hue ring as a raster: drawing one wedge per degree leaves visible seams near the middle"""
    global _wheel
    if _wheel is not None:
        return _wheel[0]
    px = bytearray(size * size * 4)
    half = size / 2.0
    radius = half - 1.0
    for y in range(size):
        dy = y + 0.5 - half
        for x in range(size):
            dx = x + 0.5 - half
            d = math.hypot(dx, dy)
            if d >= radius + 1:
                continue
            a = 1.0 if d <= radius - 1 else max(0.0, radius + 1 - d) * 0.5
            r, g, b = core.hue_rgb((math.atan2(dy, dx) / (2 * math.pi)) % 1.0,
                                   min(1.0, d / radius), 1)
            i = (y * size + x) * 4
            px[i] = int(b * a)          # cairo ARGB32 is BGRA in memory on little endian
            px[i + 1] = int(g * a)
            px[i + 2] = int(r * a)
            px[i + 3] = int(a * 255)
    surf = cairo.ImageSurface.create_for_data(px, cairo.FORMAT_ARGB32, size, size, size * 4)
    _wheel = (surf, px)                 # the bytes must outlive the surface
    return surf


class ColorWheel(Gtk.DrawingArea):
    """the hue is the angle, the distance from the middle is the saturation (the middle is white)"""

    __gsignals__ = {
        "picked": (GObject.SignalFlags.RUN_FIRST, None, (float, float)),
        "committed": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    def __init__(self, size=260):
        super().__init__()
        self._h = 0.72
        self._s = 0.85
        self._drag = False
        self.set_size_request(size, size)
        self.set_draw_func(self._draw)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._begin)
        drag.connect("drag-update", self._update)
        drag.connect("drag-end", self._end)
        self.add_controller(drag)
        click = Gtk.GestureClick()
        click.connect("pressed", self._click)
        self.add_controller(click)

    # ---------- state ----------
    def set_color(self, h, s):
        self._h, self._s = h % 1.0, max(0.0, min(1.0, s))
        self.queue_draw()

    def get_color(self):
        return self._h, self._s

    def _from_xy(self, x, y):
        w, h = self.get_width(), self.get_height()
        cx, cy = w / 2.0, h / 2.0
        r = max(1.0, min(cx, cy) - 10)
        dx, dy = x - cx, y - cy
        dist = math.hypot(dx, dy)
        ang = math.atan2(dy, dx) / (2 * math.pi)
        return (ang + 1.0) % 1.0, max(0.0, min(1.0, dist / r))

    def _emit(self, h, s):
        self._h, self._s = h, s
        self.queue_draw()
        self.emit("picked", h, s)

    def _begin(self, gesture, sx, sy):
        self._drag = True
        self._emit(*self._from_xy(sx, sy))

    def _update(self, gesture, ox, oy):
        ok, sx, sy = gesture.get_start_point()
        if ok:
            self._emit(*self._from_xy(sx + ox, sy + oy))

    def _end(self, gesture, ox, oy):
        self._drag = False
        ok, sx, sy = gesture.get_start_point()
        if ok:
            self._emit(*self._from_xy(sx + ox, sy + oy))
        self.emit("committed")

    def _click(self, gesture, n, x, y):
        self._emit(*self._from_xy(x, y))
        self.emit("committed")

    # ---------- drawing ----------
    def _draw(self, area, cr, w, h):
        cx, cy = w / 2.0, h / 2.0
        r = max(1.0, min(cx, cy) - 10)
        surf = wheel_surface()
        ts = surf.get_width()
        cr.save()
        cr.translate(cx - r, cy - r)
        cr.scale(2 * r / ts, 2 * r / ts)
        pattern = cairo.SurfacePattern(surf)
        pattern.set_filter(cairo.FILTER_BILINEAR)
        cr.set_source(pattern)
        cr.paint()
        cr.restore()

        cr.set_source_rgba(1, 1, 1, 0.14)
        cr.set_line_width(1)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.stroke()

        ang = self._h * 2 * math.pi
        mx = cx + math.cos(ang) * r * self._s
        my = cy + math.sin(ang) * r * self._s
        cr.set_source_rgba(0, 0, 0, 0.45)
        cr.arc(mx, my, 12, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.arc(mx, my, 8.5, 0, 2 * math.pi)
        cr.fill()
        rgb = core.hue_rgb(self._h, self._s, 1)
        cr.set_source_rgb(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
        cr.arc(mx, my, 5, 0, 2 * math.pi)
        cr.fill()


class CurveEditor(Gtk.DrawingArea):
    """temperature across, speed up; drag a point, right-click to remove, double-click to add"""

    __gsignals__ = {
        "changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "committed": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    LEFT, RIGHT, TOP, BOTTOM = 40, 16, 14, 30

    def __init__(self, height=210):
        super().__init__()
        self.points = [list(p) for p in core.DEFAULT_CURVE]
        self._drag = -1
        self.set_size_request(-1, height)
        self.set_draw_func(self._draw)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._begin)
        drag.connect("drag-update", self._update)
        drag.connect("drag-end", self._end)
        self.add_controller(drag)
        right = Gtk.GestureClick()
        right.set_button(3)
        right.connect("pressed", self._remove)
        self.add_controller(right)
        dbl = Gtk.GestureClick()
        dbl.connect("pressed", self._add)
        self.add_controller(dbl)

    def set_points(self, pts):
        self.points = core.clean_curve(pts)
        self.queue_draw()

    # ---------- geometry ----------
    def _plot(self):
        w, h = self.get_width(), self.get_height()
        return (self.LEFT, self.TOP, max(1, w - self.LEFT - self.RIGHT), max(1, h - self.TOP - self.BOTTOM))

    def _xy(self, t, s):
        x0, y0, pw, ph = self._plot()
        x = x0 + (max(20, min(110, t)) - 20) / 90.0 * pw
        y = y0 + (1 - max(0, min(100, s)) / 100.0) * ph
        return x, y

    def _value(self, x, y):
        x0, y0, pw, ph = self._plot()
        t = 20 + (x - x0) / pw * 90.0
        s = (1 - (y - y0) / ph) * 100.0
        return max(20, min(110, t)), max(0, min(100, s))

    def _nearest(self, x, y):
        best, dist = -1, 1e9
        for i, (t, s) in enumerate(self.points):
            px, py = self._xy(t, s)
            d = math.hypot(px - x, py - y)
            if d < dist:
                best, dist = i, d
        return best if dist < 22 else -1

    def _series(self):
        """the points plus the flat ends, because below the first and above the last the speed stays put"""
        pts = [list(p) for p in self.points]
        if pts[0][0] > 20:
            pts.insert(0, [20, pts[0][1]])
        if pts[-1][0] < 110:
            pts.append([110, pts[-1][1]])
        return pts

    def _begin(self, gesture, x, y):
        self._drag = self._nearest(x, y)

    def _update(self, gesture, ox, oy):
        if self._drag < 0:
            return
        ok, sx, sy = gesture.get_start_point()
        if not ok:
            return
        t, s = self._value(sx + ox, sy + oy)
        i = self._drag
        lo = self.points[i - 1][0] + 1 if i > 0 else 20
        hi = self.points[i + 1][0] - 1 if i < len(self.points) - 1 else 110
        self.points[i] = [max(lo, min(hi, int(round(t)))), int(round(s))]
        self.queue_draw()
        self.emit("changed")

    def _end(self, gesture, ox, oy):
        if self._drag < 0:
            return
        self._drag = -1
        self.points = core.clean_curve(self.points)
        self.queue_draw()
        self.emit("committed")

    def _remove(self, gesture, n, x, y):
        i = self._nearest(x, y)
        if i > 0 and i < len(self.points) - 1:
            del self.points[i]
            self.queue_draw()
            self.emit("committed")

    def _add(self, gesture, n, x, y):
        if n != 2:
            return
        t, s = self._value(x, y)
        if any(abs(p[0] - t) < 3 for p in self.points):
            return
        self.points.append([int(round(t)), int(round(s))])
        self.points = core.clean_curve(self.points)
        self.queue_draw()
        self.emit("committed")

    # ---------- drawing ----------
    def _draw(self, area, cr, w, h):
        x0, y0, pw, ph = self._plot()
        fg = area.get_style_context().get_color()
        dim = (fg.red, fg.green, fg.blue, 0.22)

        cr.set_line_width(1)
        for t in range(20, 111, 10):
            x = x0 + (t - 20) / 90.0 * pw
            cr.set_source_rgba(*dim)
            cr.move_to(x, y0)
            cr.line_to(x, y0 + ph)
            cr.stroke()
        for s in range(0, 101, 25):
            y = y0 + (1 - s / 100.0) * ph
            cr.set_source_rgba(*dim)
            cr.move_to(x0, y)
            cr.line_to(x0 + pw, y)
            cr.stroke()

        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.5)
        cr.set_font_size(10)
        for t in (20, 40, 60, 80, 100):
            x = x0 + (t - 20) / 90.0 * pw
            cr.move_to(x - 8, y0 + ph + 18)
            cr.show_text("%d°" % t)
        for s in (0, 50, 100):
            y = y0 + (1 - s / 100.0) * ph
            cr.move_to(6, y + 3)
            cr.show_text("%d%%" % s)

        pts = self._series()

        # a soft gradient under the curve
        cr.new_path()
        cr.move_to(*self._xy(pts[0][0], pts[0][1]))
        for t, s in pts[1:]:
            cr.line_to(*self._xy(t, s))
        cr.line_to(*self._xy(110, 0))
        cr.line_to(*self._xy(20, 0))
        cr.close_path()
        grad = cairo.LinearGradient(0, y0, 0, y0 + ph)
        grad.add_color_stop_rgba(0, fg.red, fg.green, fg.blue, 0.22)
        grad.add_color_stop_rgba(1, fg.red, fg.green, fg.blue, 0.02)
        cr.set_source(grad)
        cr.fill()

        # the line itself, with a soft glow under it
        for width, alpha in ((7.0, 0.10), (3.0, 0.95)):
            cr.new_path()
            for i, (t, s) in enumerate(pts):
                x, y = self._xy(t, s)
                if i == 0:
                    cr.move_to(x, y)
                else:
                    cr.line_to(x, y)
            cr.set_line_width(width)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.set_source_rgba(fg.red, fg.green, fg.blue, alpha)
            cr.stroke()

        for t, s in self.points:
            x, y = self._xy(t, s)
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.35)
            cr.arc(x, y, 9, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
            cr.arc(x, y, 5.5, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgba(0, 0, 0, 0.5)
            cr.set_line_width(1.5)
            cr.arc(x, y, 5.5, 0, 2 * math.pi)
            cr.stroke()
