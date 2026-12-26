from ctypes import create_string_buffer
from statistics import median

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check
from ..direct_flight_retry.policy import decide
from .kernel import FLAGS, Native, pack

METHODS = ("python", "pack", "c_abi", "hia_abi", "c_full", "hia_full", "c_loop", "hia_loop")


def repeat(calls, args, reverse):
    frames = [pack(*x) for x in args]
    answers = [decide(*x) for x in args]
    values = b"".join(FLAGS.pack(*v) for v in answers)
    inputs = b"".join(frames)
    output = create_string_buffer(len(values))
    operations = {name: Native(calls[name]) for name in ("c", "hia")}
    samples = {k: [] for k in METHODS}
    order = tuple(reversed(METHODS)) if reverse else METHODS
    for rep in range(10):
        for name in order[rep % len(order):]+order[:rep % len(order)]:
            backend, _, mode = name.partition("_")
            if mode == "loop":
                output.raw = b"Z"*len(values)
                t = tick()
                status = calls["repeat"](calls[backend], inputs, len(inputs), output, len(output))
                dt = elapsed(t)
                check(status == 0 and output.raw == values, "bulk replay")
            else:
                if mode == "abi":
                    f = operations[backend].encoded
                    t = tick()
                    got = [f(frame) for frame in frames]
                else:
                    f = (decide if name == "python" else pack if name == "pack" else operations[backend])
                    t = tick()
                    got = [f(*x) for x in args]
                dt = elapsed(t)
                check(got == (frames if name == "pack" else answers), "all flags")
            if rep:
                samples[name].append(dt)
    center = {k: list(map(median, zip(*v))) for k, v in samples.items()}
    return dict(count=len(frames), input_bytes=len(inputs), output_bytes=len(values),
                samples=samples, medians=center)
