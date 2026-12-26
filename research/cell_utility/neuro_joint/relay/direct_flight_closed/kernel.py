"""HIA v9 and C on identical signed 8! numerators."""
from ctypes import create_string_buffer
from statistics import median
from struct import Struct
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check
from .formula import share, legal_pairs

INPUT, OUTPUT = Struct("<QQ"), Struct("<8q")
IN, OUT = INPUT.size, OUTPUT.size
pack = INPUT.pack


class Native:
    def __init__(self, function):
        self.call = function
        self.buf = create_string_buffer(OUT)

    def encoded(self, data):
        check(self.call(data, len(data), self.buf, OUT) == 0, "native status")
        return self.buf.raw

    def __call__(self, *args):
        return OUTPUT.unpack(self.encoded(pack(*args)))


def verify(calls):
    frames = [(pack(*item), OUTPUT.pack(*share(*item))) for item in legal_pairs()]
    shapes = ((0, OUT), (IN-1, OUT), (IN+1, OUT), (IN, OUT-1), (IN, OUT+1), (IN, 0))
    invalid = [(a, b) for a in range(256) for b in range(256) if not a or a & b]
    invalid.extend([(256, 0), (1, 256), (1 << 63, 0), (1, 1 << 63), ((1 << 64)-1, 0)])
    for backend in ("c", "hia"):
        execute = Native(calls[backend])
        for data, expected in frames:
            check(execute.encoded(data) == expected, "native output")
        sentry = b"Z"*(OUT+1)
        buf = create_string_buffer(sentry, OUT+1)
        for n, size in shapes:
            status = execute.call(bytes(n), n, buf, size)
            check(status == 100 and buf.raw == sentry, "bad shape")
        for key in invalid:
            status = execute.call(pack(*key), IN, buf, OUT)
            check(status == 101 and buf.raw == sentry, "bad pair")
    return dict(per_backend=len(frames), bad_shapes=len(shapes), bad_pairs=len(invalid))


def repeat(calls, args, reverse):
    frames = [pack(*v) for v in args]
    answers = [share(*v) for v in args]
    outputs = [OUTPUT.pack(*v) for v in answers]
    expected = b"".join(outputs)
    raw = b"".join(frames)
    buf = create_string_buffer(len(expected))
    native = {k: Native(calls[k]) for k in ("c", "hia")}
    methods = ("python", "pack", "hia_abi", "c_abi", "hia_full", "c_full", "hia_loop", "c_loop")
    if reverse:
        methods = tuple(reversed(methods))
    samples = {k: [] for k in methods}
    for rep in range(10):
        pos = rep % len(methods)
        for name in methods[pos:]+methods[:pos]:
            key, _, stage = name.partition("_")
            if stage == "loop":
                buf.raw = b"Z"*len(expected)
                start = tick()
                status = calls["repeat"](calls[key], raw, len(raw), buf, len(buf))
                dt = elapsed(start)
                check(status == 0 and buf.raw == expected, "warm loop")
            elif stage == "abi":
                fn = native[key].encoded
                start = tick()
                out = [fn(v) for v in frames]
                dt = elapsed(start)
                check(out == outputs, "warm ABI")
            else:
                fn = pack if key == "pack" else share if key == "python" else native[key]
                start = tick()
                out = [fn(*v) for v in args]
                dt = elapsed(start)
                check(out == (frames if key == "pack" else answers), "warm call")
            if rep:
                samples[name].append(dt)
    return dict(count=len(args), input_bytes=len(raw), output_bytes=len(expected), samples=samples,
                medians={k: list(map(median, zip(*v, strict=True))) for k, v in samples.items()})
