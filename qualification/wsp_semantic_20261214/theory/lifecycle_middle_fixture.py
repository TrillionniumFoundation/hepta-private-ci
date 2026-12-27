"""Independent synthetic scalar oracle for fresh suffix readmission.

This does not execute Rust, HIA, the 9,988-byte adapter ABI, or a market model.
The exact ReLU example and a separately labelled F32/libm GELU calculation
exercise the same fixed typed requests. No checkpoint or held-out data is read.
"""
from copy import deepcopy
from dataclasses import asdict, dataclass
from fractions import Fraction as Q
import ctypes
import ctypes.util
import hashlib
import json
from pathlib import Path
import struct


def f32(x):
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def encode(value):
    if isinstance(value, Q): return str(value)
    if isinstance(value, dict): return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)): return [encode(v) for v in value]
    return value


@dataclass(frozen=True)
class Request:
    name: str
    kind: str
    target: int


REQUESTS = (Request("A", "first", 1), Request("B", "first", 2),
            Request("C", "last", 2), Request("D", "last", 1))


class Arithmetic:
    def __init__(self, mode):
        self.mode = mode
        if mode == "exact_relu":
            self.h = lambda u: max(Q(0), u)
            self.cast = Q
            self.score = lambda u, v: self.h(u) * v
        else:
            libname = ctypes.util.find_library("m")
            if libname is None: raise RuntimeError("LIBM_REQUIRED_FOR_LABELLED_NUMERIC_CHECK")
            self.lib = ctypes.CDLL(libname)
            self.lib.erff.argtypes = [ctypes.c_float]
            self.lib.erff.restype = ctypes.c_float
            self.cast = f32
            self.h = lambda u: f32(f32(f32(0.5) * u) * f32(1. + self.lib.erff(f32(u * f32(2**-0.5)))))
            self.score = lambda u, v: f32(v * self.h(u))

    def snapshot(self, state):
        scalar = [str(state["u"]), str(state["v"])] if self.mode == "exact_relu" else \
            [struct.pack("<f", state[k]).hex() for k in ("u", "v")]
        return {"scalars": scalar, "owners": dict(state["owners"]), "accepted": list(state["accepted"])}

    def initial(self):
        return {"u": self.cast(Q(1, 2)), "v": self.cast(0), "owners": {}, "accepted": []}

    def install(self, state, request):
        before = self.snapshot(state)
        if request.kind == "first":
            proposed = self.cast(request.target)
            state["u"] = proposed
            residual = None
            accepted = True
            coordinate = "u"
        else:
            h = self.h(state["u"])
            bound = self.cast(Q(3, 2))
            real = self.cast(request.target) / h if h else self.cast(0)
            proposed = self.cast(max(-bound, min(bound, real)))
            residual = abs(self.score(state["u"], proposed) - self.cast(request.target))
            accepted = residual <= self.cast(Q(1, 4))
            coordinate = "v"
            if accepted: state["v"] = proposed
        if accepted:
            state["owners"][coordinate] = request.name
            state["accepted"].append(request.name)
        after = self.snapshot(state)
        if not accepted: assert before == after
        return encode({"request": request.name, "accepted": accepted,
            "hidden": self.h(state["u"]), "proposed": proposed,
            "residual": residual, "after": after})

    def fresh_survivors(self, accepted, removed, fail_after=None):
        state = self.initial(); decisions = []
        by_name = {r.name: r for r in REQUESTS}
        for name in accepted:
            if name == removed: continue
            decisions.append(self.install(state, by_name[name]))
            if fail_after == name: raise RuntimeError("SYNTHETIC_FAILURE_AFTER_FRESH_INSTALL")
        return state, decisions

    def remove_transaction(self, original, removed, fail_after=None):
        before = self.snapshot(original)
        try:
            candidate, decisions = self.fresh_survivors(original["accepted"], removed, fail_after)
        except RuntimeError:
            assert self.snapshot(original) == before
            return False, []
        original.clear(); original.update(candidate)
        return True, decisions


def run(mode):
    a = Arithmetic(mode)
    state = a.initial()
    old_decisions = [a.install(state, r) for r in REQUESTS[:3]]
    assert all(d["accepted"] for d in old_decisions)
    original = deepcopy(state)
    old_v = state["v"]
    ok, fresh = a.remove_transaction(state, "B")
    assert ok and [d["accepted"] for d in fresh] == [True, False]
    assert state["u"] == 1 and state["v"] == 0 and state["accepted"] == ["A"]
    stale = {"u": a.cast(1), "v": old_v, "owners": {"u":"A", "v":"C"}, "accepted":["A","C"]}
    stale_residual = abs(a.score(stale["u"],stale["v"]) - 2)
    assert stale_residual > a.cast(Q(1,4))
    assert a.snapshot(stale) != a.snapshot(state)
    # Accepted history only: after C has been rejected it is not a survivor in
    # the next deletion, regardless of whether a different state could admit it.
    ok_again, again = a.remove_transaction(state, "A")
    assert ok_again and not again and not state["accepted"] and state["v"] == 0
    # Original D accepted, and after removing B it is freshly accepted again.
    longer = a.initial()
    old_long = [a.install(longer, r) for r in REQUESTS]
    assert all(d["accepted"] for d in old_long)
    expected, expected_decisions = a.fresh_survivors(longer["accepted"], "B")
    assert [d["accepted"] for d in expected_decisions] == [True, False, True]
    before_long = a.snapshot(longer)
    succeeded, _ = a.remove_transaction(longer, "B", fail_after="D")
    assert not succeeded and a.snapshot(longer) == before_long
    return {"mode":mode, "old_ABC":old_decisions, "delete_B_fresh":fresh,
        "old_C_stale_residual":encode(stale_residual), "stale_patch_is_different":True,
        "rejected_C_not_resurrected":True, "old_ABCD":old_long,
        "delete_B_fresh_ABCD":expected_decisions,
        "exception_after_reaccepted_D_restores_scalars_owners_history":True,
        "before_exception_state_sha256":digest(before_long),
        "after_exception_state_sha256":digest(a.snapshot(longer)),
        "successful_removal_would_differ":a.snapshot(expected) != before_long}


def main():
    exact = run("exact_relu")
    numeric = run("f32_libm_gelu")
    # Exact branch values are checked directly, separately from the driver.
    assert exact["old_ABC"][-1]["proposed"] == "1"
    assert exact["delete_B_fresh"][-1]["proposed"] == "3/2"
    assert exact["delete_B_fresh"][-1]["residual"] == "1/2"
    assert exact["old_C_stale_residual"] == "1"
    assert exact["delete_B_fresh_ABCD"][-1]["proposed"] == "1"
    result = {"schema":"hepta.wsp.synthetic-middle-removal-oracle.v1",
        "scope":"New synthetic scalar research only; no Runtime, HIA, full-ABI, model-quality, or financial evidence.",
        "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "fixed_requests":[asdict(r) for r in REQUESTS],
        "readout_guard":{"bound":"3/2", "maximum_residual":"1/4"},
        "exact_relu":exact, "numerical_gelu":numeric,
        "exact_gelu_proof_bounds":{"h1":"0 < GELU(1) < 1", "h2":"7/4 < GELU(2) < 2",
            "old_C_real_optimum":"1 < v < 8/7 < 3/2",
            "fresh_C_minimum_residual":"2 - (3/2)*GELU(1) > 1/2 > 1/4",
            "qualification":"Normal-CDF inequalities prove the real model. The libm calculation separately checks this platform, not an error theorem for every libm implementation."},
        "all_passed":True}
    out = Path(__file__).with_suffix(".json")
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"all_passed":True,"output_sha256":hashlib.sha256(out.read_bytes()).hexdigest(),
                      "numeric_old_C":numeric["old_ABC"][-1]["proposed"],
                      "numeric_fresh_C_residual":numeric["delete_B_fresh"][-1]["residual"]}))


if __name__ == "__main__": main()
