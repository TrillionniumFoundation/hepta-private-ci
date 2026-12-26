"""One explicitly approved bundle per process. Quiesce the process on stale approval."""
from contextlib import contextmanager
import json
import select
import struct
import subprocess
from time import perf_counter_ns as wall

import numpy as np
from prefix import encoded
from stream_owner import require
from ..codec import Bundle, HEADER, digest


def marker(x):
    require(type(x) is int and 0 <= x < 32, "five flags")
    return [(x >> i) & 1 for i in range(5)]


def quantize(first, last):
    width = len(last)-1
    require(width in (2, 5) and first.shape == (6, width), "layout")
    words = np.rint(4096*np.concatenate([first.ravel(), last]))
    require(np.all((words >= -32768) & (words <= 32767)), "Q12 range")
    return (HEADER.pack(b"HMCELL3\0", 1, 5, width, 1, 4096, len(words))
            + words.astype("<i2").tobytes())


def layout(raw):
    magic, schema, inputs, width, outputs, scale, count = HEADER.unpack_from(raw)
    require((magic, schema, inputs, outputs, scale) == (b"HMCELL3\0", 1, 5, 1, 4096)
            and width in (2, 5) and count == 7*width+1 and len(raw) == 24+count*2, "header")
    return width, struct.unpack_from(f"<{count}h", raw, 24)


def forward(raw, x):
    width, params = layout(raw)
    features = marker(x)+[1]
    hidden = [max(-4096, min(4096, sum(v*params[j*width+i] for j, v in enumerate(features))))
              for i in range(width)]
    return sum(v*params[6*width+i] for i, v in enumerate(hidden+[4096]))


def pack(stamp, raw):
    width, _ = layout(raw)
    manifest = encoded(dict(schema="hepta.memory.native-model.v1", model_id="q12-continuation",
                            generation=stamp.generation, weights_sha256=digest(raw),
                            encoder_sha256=digest(b"encoder"), preprocessor_sha256=digest(b"preprocessor"),
                            source_set_sha256=stamp.source, input_dimension=5, hidden_width=width,
                            output_bits=1))
    return Bundle(stamp, raw, manifest.decode("ascii"), digest(manifest))


def edit(binary, raw, data, meter):
    start = wall()
    wire = encoded({"Edit": dict(weights=list(raw), examples=data)})+b"\n"
    response = subprocess.run([binary], input=wire, check=True, timeout=20, env={},
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    result = json.loads(response.stdout)
    new = bytes(result["weights"])
    require(new[:48] == raw[:48] and result["rank"] == 3, "fixed representation")
    change = sum((a-b)**2 for a, b in zip(layout(raw)[1], layout(new)[1], strict=True))
    require(change == result["delta_sq"] <= 4096**2 and
            all(forward(new, x) == y*2**22 for x, y in data), "Q12 edit")
    meter.update(edits=1, edit_sent=len(wire), edit_received=len(response.stdout),
                 edit_ns=wall()-start, changed=int(change > 0))
    return new


def exchange(child, obj, meter, key):
    wire = encoded(obj)+b"\n"
    child.stdin.write(wire)
    child.stdin.flush()
    require(select.select([child.stdout], [], [], 15)[0], "worker timeout")
    out = child.stdout.readline(1024)
    require(out.endswith(b"\n"), "worker stopped")
    meter.update({key+"_sent": len(wire), key+"_received": len(out)})
    return json.loads(out)


@contextmanager
def session(binary, bundle, check, meter):
    start = wall()
    check()
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={},
                          stderr=subprocess.DEVNULL) as p:
        try:
            generation = bundle.stamp.generation
            packet = dict(weights=list(bundle.weights), manifest=bundle.manifest,
                          generation=generation, pin=bundle.pin, source=bundle.stamp.source)
            require(exchange(p, {"Load": packet}, meter, "load") == generation, "load")
            check()
            meter.update(loads=1, load_ns=wall()-start)

            def predict(x, *, key="query"):
                t = wall()
                check()
                before = wall()
                reply = exchange(p, [generation, x], meter, key)
                after = wall()
                require(reply["q24"] == forward(bundle.weights, x) and reply["resident"] > 0
                        and reply["bit"] == int(reply["q24"] >= 0), "native result")
                check()
                meter.update({key+"_n": 1, key+"_ns": wall()-t, key+"_rpc_ns": after-before})
                return 2*reply["bit"]-1

            yield predict
        finally:
            end = wall()
            p.stdin.close()
            require(p.wait(timeout=20) == 0, "worker exit")
            meter.update(close_ns=wall()-end)
