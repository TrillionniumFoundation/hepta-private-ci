"""Approved single-model consumption. Width is part of the admitted manifest."""
from contextlib import contextmanager
import subprocess
from time import perf_counter_ns as clock

from prefix import encoded
from stream_owner import require
from ....codec import Bundle, digest
from ..port import exchange
from .model import forward, parse


def pack(stamp, raw):
    width, _ = parse(raw)
    manifest = encoded(dict(schema="hepta.memory.native-model.v1", model_id="q12-continuation",
                            generation=stamp.generation, weights_sha256=digest(raw),
                            encoder_sha256=digest(b"encoder"), preprocessor_sha256=digest(b"preprocessor"),
                            source_set_sha256=stamp.source, input_dimension=6, hidden_width=width,
                            output_bits=1))
    return Bundle(stamp, raw, manifest.decode("ascii"), digest(manifest))


@contextmanager
def session(binary, bundle, check, meter):
    start = clock()
    check()
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={},
                          stderr=subprocess.DEVNULL) as p:
        try:
            version = bundle.stamp.generation
            packet = dict(weights=list(bundle.weights), manifest=bundle.manifest,
                          generation=version, pin=bundle.pin, source=bundle.stamp.source)
            require(exchange(p, {"Load": packet}, meter, "load") == version, "generation")
            check()
            meter.update(loads=1, load_ns=clock()-start)

            def predict(x, key):
                begin = clock()
                check()
                before = clock()
                reply = exchange(p, [version, x], meter, key)
                after = clock()
                require(reply["q24"] == forward(bundle.weights, x) and reply["resident"] > 0
                        and reply["bit"] == int(reply["q24"] >= 0), "native result")
                check()
                meter.update({key+"_n": 1, key+"_ns": clock()-begin,
                              key+"_rpc_ns": after-before})
                meter["max_resident"] = max(meter["max_resident"], reply["resident"])
                return 2*reply["bit"]-1

            yield predict
        finally:
            end = clock()
            p.stdin.close()
            require(p.wait(timeout=20) == 0, "worker exit")
            meter.update(close_ns=clock()-end)
