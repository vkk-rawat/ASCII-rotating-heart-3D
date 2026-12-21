"""A rotating 3D heart drawn with ASCII characters, in the spirit of donut.c.

Keys: a / d spin slower / faster about X, w / s faster / slower about Y, q or Ctrl+C quits.

The heart is the classic outline  x = 16 sin^3 u,  y = 13 cos u - 5 cos 2u - 2 cos 3u - cos 4u,
puffed out into a cushion: at latitude a the outline is shrunk by cos a and lifted to z = DEPTH sin a.
The surface is sampled once per terminal size; each frame only turns the samples, projects them and
keeps the nearest one in every character cell.
"""
import contextlib
import functools
import math
import os
import shutil
import sys
import time

import numpy as np

RAMP = ".,-~:;=!*#$@"                                # unlit to fully lit
LIGHT = np.array([-1.0, 1.0, -1.0]) / math.sqrt(3)  # towards the light: left, up and the viewer's side (-z)
DEPTH = 7.0                                          # half the heart's thickness, in outline units
ROUND = 3.0                                          # rounds off the cusps at the cleft and the tip
EYE = 4.0                                            # distance from the viewer to the centre, in heart radii
REACH = 1 / math.sqrt(1 - 1 / EYE ** 2)              # how far from the centre the heart can appear to reach
GAP = 1.3                                            # widest gap between neighbouring samples, in columns
DEPTHS = 4096 * (EYE - 1)                            # nearness = DEPTHS / distance stays at or below 4096
SPIN = 0.6                                           # starting spin about each axis, radians per second
FPS = 30
HELP = "a/d: X spin -/+   s/w: Y spin -/+   q: quit"


def outline(u):
    """The heart outline and its derivative. A little sin u in x rounds the two cusps, so the
    puffed-out surface has a normal everywhere."""
    s, c = np.sin(u), np.cos(u)
    x = (16 - ROUND) * s ** 3 + ROUND * s
    y = 13 * c - 5 * np.cos(2 * u) - 2 * np.cos(3 * u) - np.cos(4 * u)
    dx = (3 * (16 - ROUND) * s * s + ROUND) * c
    dy = -13 * s + 10 * np.sin(2 * u) + 6 * np.sin(3 * u) + 4 * np.sin(4 * u)
    return x, y, dx, dy


@functools.lru_cache(maxsize=8)
def heart(spacing):
    """Samples of the heart, centred and shrunk to fit the unit ball, no two neighbours more than
    `spacing` apart: points (x, y, z, 1) and outward unit normals (nx, ny, nz, 1), two 4 x n float32 arrays."""
    u = np.linspace(0, 2 * math.pi, 4097)
    x, y, _, _ = outline(u)
    middle = (y.max() + y.min()) / 2                       # the heart turns about its middle
    radius = np.hypot(x, y - middle).max()                 # and its rim is what reaches farthest from it
    along = np.append(0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))) / radius   # arc length round the rim
    # Rings of latitude from the rim (a = 0) to the pole, spaced for the steepest meridian.
    lat = np.linspace(0, math.pi / 2, 1025)
    steep = np.hypot(np.hypot(x, y).max() * np.sin(lat), DEPTH * np.cos(lat)) / radius
    climb = np.append(0, np.cumsum((steep[1:] + steep[:-1]) / 2 * np.diff(lat)))
    points, normals = [], []
    for a in np.interp(np.linspace(0, climb[-1], math.ceil(climb[-1] / spacing) + 1), climb, lat):
        count = max(1, math.ceil(along[-1] * math.cos(a) / spacing))
        px, py, dx, dy = outline(np.interp((np.arange(count) + 0.5) * along[-1] / count, along, u))
        shrink, rise = math.cos(a), math.sin(a)
        for side in (1, -1) if a > 0 else (1,):          # the front ring and its mirror image behind
            points.append([shrink * px, shrink * py - middle, np.full(count, side * DEPTH * rise)])
            normals.append([-DEPTH * shrink * dy, DEPTH * shrink * dx, side * rise * (dx * py - px * dy)])
    points, normals = np.hstack(points) / radius, np.hstack(normals)
    normals /= np.sqrt((normals ** 2).sum(0))
    ones = np.ones((1, points.shape[1]))
    return np.vstack([points, ones]).astype(np.float32), np.vstack([normals, ones]).astype(np.float32)


def shade_table():
    """The character for each of the 256 brightness steps packed into a sample; step 0 is empty space."""
    facing = (np.arange(256) - 128) / 127                  # cosine between the normal and the light
    table = np.frombuffer(RAMP.encode(), np.uint8)[(np.clip(facing, 0, 1) * (len(RAMP) - 1e-9)).astype(int)]
    table[0] = ord(" ")
    return table


SHADES = shade_table()


def frame(angle_x, angle_y, width, height):
    """The heart turned by angle_x about X, then by angle_y about Y: `height` lines of `width` characters."""
    radius = min(height / 2, (width - 1) / 4) - 1          # how far the heart may reach, in rows, leaving a margin
    if radius < 1:
        return "\n".join([" " * width] * height)
    scale = radius / REACH                                 # rows per unit at the centre's distance
    points, normals = heart(GAP * (EYE - 1) / EYE / (2 * scale))   # up close, perspective magnifies
    cx, sx, cy, sy = math.cos(angle_x), math.sin(angle_x), math.cos(angle_y), math.sin(angle_y)
    # Turn about X, then about Y, then move EYE away from the viewer, who looks along +z.
    turn = np.array([[cy, sy * sx, sy * cx, 0], [0, cx, -sx, 0], [-sy, cy * sx, cy * cx, EYE]])
    # (x, y, z, 1) -> (column - 1/2, row, 1) times the distance from the viewer, over DEPTHS.
    # A row is as tall as two columns are wide.
    lens = np.array([[2 * scale * EYE, 0, (width - 1) / 2], [0, -scale * EYE, height / 2], [0, 0, 1]])
    view = (lens @ turn / DEPTHS).astype(np.float32)
    column, row, distance = view[0] @ points, view[1] @ points, view[2] @ points   # faster than view @ points
    near = 1 / distance                                    # DEPTHS / distance: bigger is nearer
    cell = (np.floor(row * near) * (width + 1) + column * near).astype(np.intp)
    # One float per sample: the whole part says how near it is, the fraction how brightly it is lit,
    # so keeping the biggest per cell keeps the nearest sample and its shade together.
    lamp = np.append(LIGHT @ turn[:, :3] * (127 / 256), 128.5 / 256).astype(np.float32)
    key = np.floor(near) + lamp @ normals
    canvas = np.zeros(height * (width + 1), np.float32)    # one spare column per row for the line break
    np.maximum.at(canvas, cell, key)                       # each sample fills two columns side by side,
    np.maximum.at(canvas, cell + 1, key)                   # a square patch as tall as one row
    text = SHADES[(canvas * 256).astype(np.intp) & 255]
    text[width::width + 1] = ord("\n")
    return text[:-1].tobytes().decode("ascii")


@contextlib.contextmanager
def keyboard():
    """Yield a function that returns the keys pressed since its last call, without waiting for any."""
    if os.name == "nt":
        import ctypes
        import msvcrt
        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.GetStdHandle.restype = ctypes.c_void_p     # a handle is as wide as a pointer
        out = ctypes.c_void_p(kernel32.GetStdHandle(-11))   # standard output
        mode = ctypes.c_ulong()
        console = kernel32.GetConsoleMode(out, ctypes.byref(mode))   # fails when output is redirected

        def read_keys():
            keys = ""
            while msvcrt.kbhit():
                key = msvcrt.getwch()
                if key in ("\x00", "\xe0"):                  # arrows and function keys: a prefix and a code
                    msvcrt.getwch()
                else:
                    keys += key
            return keys
        try:
            if console:
                kernel32.SetConsoleMode(out, mode.value | 4)  # 4: act on escape sequences
            yield read_keys
        finally:
            if console:
                kernel32.SetConsoleMode(out, mode.value)
    else:
        import select
        import termios
        import tty
        is_tty = os.isatty(0)
        saved = termios.tcgetattr(0) if is_tty else None

        def read_keys():
            if is_tty and select.select([0], [], [], 0)[0]:
                return os.read(0, 64).decode("latin-1").split("\x1b")[0]   # drop arrow-key sequences
            return ""
        try:
            if is_tty:
                tty.setcbreak(0)                             # keys arrive at once, unechoed; Ctrl+C still works
            yield read_keys
        finally:
            if is_tty:
                termios.tcsetattr(0, termios.TCSAFLUSH, saved)


def run(frames=None):
    """Animate until q or Ctrl+C, or for `frames` frames when that is given."""
    speed_x = speed_y = SPIN
    angle_x = angle_y = 0.0
    size = None
    with keyboard() as read_keys:
        try:
            sys.stdout.write("\x1b[?1049h\x1b[?25l")        # a screen of our own, without a cursor
            then = time.perf_counter()
            while frames is None or frames > 0:
                for key in read_keys().lower():
                    if key in "q\x03":
                        return
                    speed_x += SPIN / 7 * ((key == "d") - (key == "a"))
                    speed_y += SPIN / 7 * ((key == "w") - (key == "s"))
                now = time.perf_counter()
                angle_x += speed_x * (now - then)
                angle_y += speed_y * (now - then)
                then = now
                if size != shutil.get_terminal_size():       # the first frame, or the terminal was resized
                    size = shutil.get_terminal_size()
                    # The last column stays empty, as writing there can wrap; the last line is the help.
                    sys.stdout.write("\x1b[2J\x1b[%dH%s" % (size.lines, HELP[:size.columns - 1]))
                sys.stdout.write("\x1b[H" + frame(angle_x, angle_y, size.columns - 1, size.lines - 1))
                sys.stdout.flush()
                if frames is not None:
                    frames -= 1
                time.sleep(max(0, now + 1 / FPS - time.perf_counter()))
        finally:
            sys.stdout.write("\x1b[?25h\x1b[?1049l")        # the cursor and the old screen back
            sys.stdout.flush()


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        pass
