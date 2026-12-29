"""Build the HIA v9 integer guard locally and exhaust its input ranges."""
import argparse
import ctypes
import json
from pathlib import Path
import struct
import tempfile
import numpy as np
from guard import ROOT, MODES, h, decode, readout

Q = 1 << 24
MID = 0x3f000000
ONE = 0x3f800000
LIMIT = (1 << 17)-3


def header(mode):
    h.need(mode in (1, 5, 101, 105), "invalid mode")
    return struct.pack("<3Q", mode, *( (15, 21) if mode in (1, 101) else (25, 26) ))


class Native:
    def __init__(self, root):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        raw = (ROOT/"guarded.hepta").read_bytes()
        dest = Path(root)/"guard.so"
        built = build_core(assemble_program(raw), dest, kind="shared", backend="native",
                           foreign_buffer_exports=(("guarded", 1<<20),))
        h.need(built["ok"] and built["artifact_sha256"] == h.sha(dest.read_bytes()), "local build")
        self.info = {k: built[k] for k in ("core_sha256", "implementation_sha256", "artifact_sha256",
                                          "target", "artifact_bytes", "machine_text_bytes")}
        self.info["source_sha256"] = h.sha(raw)
        self.lib = ctypes.CDLL(str(dest.resolve()))
        self.func = self.lib.guarded
        self.func.restype = ctypes.c_uint64
        self.func.argtypes = (ctypes.c_void_p, ctypes.c_uint64)*2
        self.calls = self.lanes = self.bad = 0

    def raw(self, packet, length, bad=False):
        h.need(0 < len(packet) <= (1 << 20) and 0 < length <= (1 << 20), "ABI frame")
        src = ctypes.create_string_buffer(packet, len(packet))
        dst = ctypes.create_string_buffer(length)
        status = self.func(src, len(packet), dst, length)
        h.need(src.raw == packet, "input mutation")
        h.need(status == int(bad), ("return", status, "expected", int(bad)))
        if bad:
            self.bad += 1
            return None  # Discard all bytes even if the failure was late in the batch.
        self.calls += 1
        self.lanes += length//8
        return np.frombuffer(dst.raw, "<u8")

    def run(self, mode, words):
        h.need(words.dtype == np.uint32 and words.ndim == 1 and 0 < words.size <= LIMIT, "words")
        result = self.raw(header(mode)+words.astype("<u8").tobytes(), 8*words.size)
        h.need(result.max() <= (ONE if mode > 100 else Q), "output width")
        return result.astype("<u4")


def bound_native(kernel, cost, blob, mode, words):
    from guard import assign
    h.need(type(cost) is int and cost in (1, 5), "unsupported policy")
    h.need(blob == assign(cost) and mode in (cost, 100+cost), "profile mismatch")
    return kernel.run(mode, words)


def negatives(kernel):
    valid = header(5)
    word = lambda k: struct.pack("<Q", k)
    cases = {
        "wrong mode": (word(3)+valid[8:]+word(0), 8),
        "mixed weights": (word(101)+valid[8:]+word(ONE), 8),
        "changed second neuron": (valid[:16]+word(25)+word(0), 8),
        "empty": (valid, 8),
        "partial word": (valid+bytes(7), 7),
        "short result": (valid+bytes(16), 8),
        "extra result": (valid+bytes(8), 16),
        "too large Q24": (valid+word(Q+1), 8),
        "negative zero": (header(101)+word(1<<31), 8),
        "F32 greater than 1": (header(105)+word(ONE+1), 8),
        "NaN": (header(101)+word(0x7fc00000), 8),
        "infinity": (header(105)+word(0x7f800000), 8),
        "late invalid": (header(105)+word(MID)+word((1<<64)-1), 16)}
    for raw, out in cases.values():
        kernel.raw(raw, out, True)
    return list(cases)


def independent(q, cost):
    # Closed forms with a single ties-up rounding, not the two-ReLU implementation.
    x = q.astype("i8")
    if cost == 1:
        low = 2*x <= Q
        middle = 10*x <= 7*Q
        linear = (10*x-Q+4)//8
    else:
        low = 6*x <= 5*Q
        middle = 15*x <= 13*Q
        linear = (30*x-5*Q+12)//24
    top = (30*x+9*Q+20)//40
    return np.where(low, x, np.where(middle, linear, top))


def exhaust(kernel, cost, floating, blob):
    mode = cost+100*int(floating)
    lo, hi = (MID, ONE) if floating else (0, Q)
    calls = kernel.calls
    changed = 0
    max_delta_word = 0
    for first in range(lo, hi+1, LIMIT):
        words = np.arange(first, min(first+LIMIT, hi+1), dtype="<u4")
        dst = kernel.run(mode, words)
        if floating:
            original = words.view("<f4")
            q = (original.astype(float)*Q).astype("i8")
            z = (dst.view("<f4").astype(float)*Q).astype("i8")
            python_words = readout(blob, original).view("<u4")
            max_delta_word = max(max_delta_word, int(abs(dst.astype("i8")-python_words).max()))
            h.need(max_delta_word <= 2, "rounding drift")
        else:
            q, z = words.astype("i8"), dst.astype("i8")
        h.need(np.array_equal(independent(q, cost), z), "piecewise oracle")
        h.need(np.array_equal(q < Q//2, z < Q//2), "half-threshold breach")
        if cost == 5:
            h.need(np.array_equal(6*q <= 5*Q, 6*z <= 5*Q), "risk-threshold breach")
        changed += int((q != z).sum())
    return dict(mode=mode, native_calls=kernel.calls-calls, enumerated=hi-lo+1, changed=changed,
                oracle_disagreements=0, alert_flips=0,
                max_float32_words_from_sequential=max_delta_word if floating else None)


def replay(kernel, blobs):
    from guard import statistics
    archive = bytes.fromhex((h.HERE/"history.hex").read_text())
    rows = {}
    for panel, size, primary, spans, y, old in decode(archive):
        cases = {}
        for name, cost in MODES.items():
            updated = bound_native(kernel, cost, blobs[name], 100+cost, old.view("<u4")).view("<f4")
            seq = readout(blobs[name], old)
            # Keep F32 source precision until the decision. Q24 host probabilities are checked separately.
            pq = np.floor(old.astype("d")*Q+.5).astype("<u4")
            qout = bound_native(kernel, cost, blobs[name], cost, pq)
            h.need(np.array_equal(qout, independent(pq, cost)), "Q24 path")
            max_error = float(abs(seq-updated).max())
            h.need(max_error <= 2/Q, "native score")
            r = statistics(spans, y, old, updated)
            h.need(r["alerts"][str(cost)]["flips"] == 0, "native historical alarm")
            qold, qnew = pq.astype("d")/Q, qout.astype("d")/Q
            qa, qb = h.alerts(qold, cost), h.alerts(qnew, cost)
            h.need(np.array_equal(qa, qb), "Q24 alarm")
            r.update(max_from_fp32=max_error, q24_primary_shift_before_edit=int(
                    (h.alerts(qold, primary) != h.alerts(old.astype("d"), primary)).sum()),
                     q24_protected_flips=0, q24_edited_changed=int((pq != qout).sum()))
            cases[name] = r
        rows.setdefault(panel, {})[size] = cases
    return rows


def run():
    weights = json.loads(h.read(ROOT/"readouts.json",
        "596b4db842613af65e1fee62a28627f787514e1ca66007c3d2dc0d35dbcdf041"))
    blobs = {k: bytes.fromhex(v) for k, v in weights["blobs"].items()}
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        engine = Native(temp)
        refused = negatives(engine)
        full = [exhaust(engine, cost, floating, blobs[name]) for name, cost in MODES.items()
                for floating in (False, True)]
        before, lanes = engine.calls, engine.lanes
        small = np.array([0, 1, MID-1, 0x00800000, 0x3e800000], dtype="<u4")
        for mode in [101, 105]:
            h.need(np.array_equal(engine.run(mode, small), small), "low identity")
        historical = replay(engine, blobs)
        return dict(scope="independent integer HIA readout on stored success scores, no deployment",
                    compiler=engine.info, controls=refused, rejected=engine.bad,
                    exhaustive=full, exhaustive_calls=before, exhaustive_lanes=lanes,
                    low_identity_lanes=10, historical_lanes=engine.lanes-lanes-10,
                    success_calls=engine.calls, success_lanes=engine.lanes,
                    replay=historical, authority="DENY_ALL")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--create", action="store_true")
    a = p.parse_args()
    info = run()
    path = ROOT/"NATIVE.json"
    if a.create:
        with path.open("x") as f:
            print(json.dumps(info, indent=2, allow_nan=False), file=f)
    h.need(json.loads(path.read_bytes()) == info, "HIA evidence changed")
    print(json.dumps({k:v for k,v in info.items() if k not in ("replay", "controls")}, indent=2))
