"""Rasterize five local, generated SVG views. Does not open a browser."""
import ctypes as ct
import json
from pathlib import Path
import subprocess

import numpy as np

P, B, I = ct.c_void_p, ct.c_char_p, ct.c_int


def bind(lib, name, result, *args):
    f = getattr(lib, name)
    f.argtypes = list(args)
    f.restype = result
    return f


r = ct.CDLL('librsvg-2.so.2')
c = ct.CDLL('libcairo.so.2')
g = ct.CDLL('libgobject-2.0.so.0')
load = bind(r, 'rsvg_handle_new_from_data', P, B, ct.c_size_t, P)
surface = bind(c, 'cairo_image_surface_create', P, I, I, I)
context = bind(c, 'cairo_create', P, P)
render = bind(r, 'rsvg_handle_render_cairo', I, P, P)
flush = bind(c, 'cairo_surface_flush', None, P)
data = bind(c, 'cairo_image_surface_get_data', P, P)
stride = bind(c, 'cairo_image_surface_get_stride', I, P)
unref = bind(g, 'g_object_unref', None, P)
release = bind(c, 'cairo_surface_destroy', None, P)
close = bind(c, 'cairo_destroy', None, P)


def raster(svg):
    src = svg.encode('utf-8')
    assert b'<image' not in src and b'href' not in src and b'<script' not in src
    doc = load(src, len(src), None)
    dst = surface(0, 480, 548)
    canvas = context(dst)
    try:
        assert doc and render(doc, canvas)
        flush(dst)
        assert stride(dst) == 4*480
        raw = ct.string_at(data(dst), 480*548*4)
        return np.frombuffer(raw, dtype=np.uint32).reshape(548, 480)
    finally:
        close(canvas)
        release(dst)
        unref(doc)


def main():
    frames = json.loads(subprocess.check_output([
        'node', str(Path(__file__).resolve().parent/'verify.mjs'), '--raster']))
    regions = dict(plus=(150, 210, 198, 260), decimal=(308, 318, 362, 370),
                   negative=(224, 318, 270, 370))
    out = {}
    for name, svg in frames.items():
        canvas = raster(svg)
        assert np.all(canvas >> 24 == 255)
        assert np.all(canvas[:8] == 0xffeef1ef) and np.all(canvas[-8:] == 0xffeef1ef)
        y, x = np.nonzero(canvas == 0xfffae7a8)
        ink = int(np.sum(canvas == 0xff076e63))
        if name in regions:
            l, t, r, b = regions[name]
            assert len(x) > 800 and l <= min(x) <= max(x) < r and t <= min(y) <= max(y) < b
        else:
            assert not len(x)
        assert (ink == 0) == (name == 'withdrawn')
        out[name] = dict(highlightWithinRegion=True, opaque=True, amountColor=bool(ink))
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
