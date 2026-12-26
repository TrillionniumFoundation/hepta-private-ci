from ctypes import create_string_buffer
from statistics import median

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check
from .codec import combine, SIZE

IN, OUT = 9*SIZE, 10*SIZE


def serialize(words):
    return b"".join(v.to_bytes(SIZE, "little") for v in words)


def pack(base, changes):
    check(len(changes) == 8, "shape")
    return serialize((base,)+tuple(changes))


def unpack(data):
    return tuple(int.from_bytes(data[i:i+SIZE], "little") for i in range(0, OUT, SIZE))


class Native:
    def __init__(self, function):
        self.call = function
        self.buf = create_string_buffer(OUT)

    def encoded(self, data):
        check(self.call(data, len(data), self.buf, OUT) == 0, "native status")
        return self.buf.raw

    def __call__(self, *args):
        return unpack(self.encoded(pack(*args)))


def verify(calls, args):
    frames = [(pack(*item), serialize(combine(*item))) for item in args]
    for backend in ("c", "hia"):
        execute = Native(calls[backend])
        for data, expected in frames:
            check(execute.encoded(data) == expected, "native output")
        for n, size in ((0, OUT), (IN-1, OUT), (IN+1, OUT), (IN, IN), (IN, OUT+1), (IN, 0)):
            buf = create_string_buffer(b"Z"*(OUT+1), OUT+1)
            status = execute.call(bytes(n), n, buf, size)
            check(status == 100 and buf.raw == b"Z"*(OUT+1), "bad shape")
    return dict(per_backend=len(frames), bad_shapes=6)


def repeat(calls, args, reverse):
    frames = [pack(*v) for v in args]
    answers = [combine(*v) for v in args]
    outputs = [serialize(v) for v in answers]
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
                fn = pack if key == "pack" else combine if key == "python" else native[key]
                start = tick()
                out = [fn(*v) for v in args]
                dt = elapsed(start)
                check(out == (frames if key == "pack" else answers), "warm call")
            if rep:
                samples[name].append(dt)
    return dict(count=len(args), input_bytes=len(raw), output_bytes=len(expected), samples=samples,
                medians={k: list(map(median, zip(*v, strict=True))) for k, v in samples.items()})
