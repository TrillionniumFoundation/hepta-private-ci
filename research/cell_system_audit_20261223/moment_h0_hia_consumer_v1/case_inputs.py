"""Reuse the frozen 2,549 input frames without reordering or selecting outcomes."""

from fractions import Fraction
from hashlib import sha256
import importlib.util
from pathlib import Path
import struct
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_cases():
    old = Path(__file__).resolve().parent.parent / "moment_h0_native_v1"
    modules = []
    for name, filename in (("reference", "reference.py"), ("frozen_h0_cases", "verify_cases.py")):
        require(name not in sys.modules, "reference module already loaded; use a fresh process")
        spec = importlib.util.spec_from_file_location(name, old / filename)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        modules.append(module)
    reference, old_cases = modules
    frames = []

    class Collector:
        def invoke(self, label, source, output, workspace, *, legal):
            status, expected = reference.transition(source, output, workspace)
            require((status == 64) == legal, "frozen input classification mismatch")
            if legal:
                words = struct.unpack("<8Q", expected)
                ordinary, weighted = reference.fraction_oracles(source)
                exact = tuple(Fraction(value, words[5]) for value in words[2:5])
                require(weighted == (words[1], exact), "unnormalized Fraction mismatch")
                require(ordinary is None if words[6] == 0 else ordinary == (words[1], exact),
                        "normalized Fraction mismatch")
            frames.append(dict(label=label, source=source, output=output, workspace=workspace,
                               legal=legal, status=status, expected=expected))

    counts = old_cases.qualify(Collector(), require)
    require(len(frames) == 2549, "frozen frame count changed")
    return frames, counts, old_cases


def workload_case(frame):
    initial = (frame["source"], frame["output"], frame["workspace"])
    final = (frame["source"], frame["expected"], frame["workspace"])
    return {"function": "f0", "arguments": [{"bytes_hex": data.hex()} for data in initial],
            "expected": {"status": "returned", "values": [frame["status"]], "buffers": [
                {"argument": index, "kind": kind, "byte_length": len(data),
                 "sha256": sha256(data).hexdigest()}
                for index, (kind, data) in enumerate(zip(("readbuf", "mutbuf", "mutbuf"), final))]}}


def lease_frames(frames, cases):
    make = cases.frame
    vectors = [
        ("positive_hold", make(1, (1, 0, 0, 0, 0, 0, 0), (0, 0, 0), 1, (0, 1))),
        ("positive_write", make(1, (1, 1, 1, 1, 1, 1, 1), (0, 0, 0), 1, (0, 1))),
        ("positive_reset", make(1, (1, 0, 0, 0, 0, 0, 0), (1, 1, 1), 1, (0, 1))),
        ("valid_zero", make(1, (1, 1, 0, 0, 1, 0, 0), (0, 0, 1), 0, (0, 1))),
        ("zero_mass", make(1, (0, 0, 0, 0, 0, 0, 0), (0, 0, 0), -1, (0, 1))),
        ("maximum_domain", make(2048, cases.moments(((4096, (-2048, -2048, 1)),)),
                                (2048, 2048, 1), -2048, (2**22, 2**22))),
    ]
    selected = []
    for label, source in vectors:
        matches = [frame for frame in frames if frame["legal"] and frame["source"] == source]
        require(bool(matches), "predeclared lease vector absent from frozen inputs")
        selected.append((label, matches[0]))
    for label in ("schema_0", "scale_zero"):
        selected.append((label, next(frame for frame in frames if frame["label"] == "reject." + label)))
    selected.extend((("cold_positive_write", selected[1][1]), ("cold_schema_0", selected[6][1])))
    return selected
