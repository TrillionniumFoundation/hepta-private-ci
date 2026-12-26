"""Do not concatenate deployments. Reuse the same buffers within one deployment."""
from ctypes import create_string_buffer
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check
from ..direct_flight_closed.kernel import OUTPUT
from .adapter import python, allocate, prepare, encode

HOST, NATIVE = 8, 512
BACKENDS = ("hia", "c", "hia_batch", "c_batch")


def timed(fn, expected):
    start = tick()
    for _ in range(HOST):
        result = fn()
    duration = elapsed(start)
    check(result == expected, "host replay")
    return duration


def measure(events, tape, prepared, expected, calls, kernels, reverse, panel):
    pairs = list(prepared.terms)
    vectors = python(pairs)
    blob = encode(pairs)
    outputs = b"".join(OUTPUT.pack(*row) for row in vectors)
    buf = create_string_buffer(max(1, len(outputs)))
    stages = {"prepare": lambda: timed(lambda: prepare(events, tape), prepared)}

    def add(name, action, answer):
        stages[name] = lambda: timed(action, answer)

    def driver(label, method):
        def run():
            buf.raw = b"Z"*len(buf)
            t = tick()
            status = calls["drive"](calls[label], blob, len(blob), buf, len(outputs),
                                    int(method.bulk), NATIVE)
            duration = elapsed(t)
            check(status == 0 and buf[:len(outputs)] == outputs, "native repetition")
            return duration
        return run

    for key in ("python",)+BACKENDS:
        native = key != "python"
        kernel = kernels[key] if native else python
        add(key+"/terms", lambda fn=kernel: fn(pairs), vectors)
        add(key+"/allocate", lambda fn=kernel: allocate(prepared, fn), expected)
        add(key+"/full", lambda fn=kernel: allocate(prepare(events, tape), fn), expected)
        if native:
            frames = kernel.frame(pairs)
            encoded = kernel.encoded(frames)
            check(kernel.read(encoded) == vectors, "aligned raw answers")
            add(key+"/frame", lambda obj=kernel: obj.frame(pairs), frames)
            add(key+"/abi", lambda obj=kernel, arg=frames: obj.encoded(arg), encoded)
            add(key+"/decode", lambda obj=kernel, arg=encoded: obj.read(arg), vectors)
            stages[key+"/driver"] = driver(key, kernel)

    samples = {k: [] for k in stages}
    names = list(stages)
    for repeat in range(10):
        cut = (panel+repeat*3) % len(names)
        order = names[cut:]+names[:cut]
        for key in reversed(order) if reverse else order:
            duration = stages[key]()
            if repeat:
                samples[key].append(duration)
    return samples
