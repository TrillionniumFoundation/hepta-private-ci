"""Validate C recurrence, online projection and guarded decisions using pinned validation only."""
import argparse
import ctypes as ct
from hashlib import sha256
import itertools
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np

from fast import (BASE, HERE, MODEL, S, FastStream, ExactStream,
                  NearBoundary, classify, drive, kernel, route, select, sensitive, static_scores)
from online import IntentStream
from verify import read_validation, check, same, digest, synthetic
from benchmark import static_batch

PINS = {
    "verify.py": "fd75e032a3e9a4cb373764f73c8be13be7fb0c9de32ff5f7de326aaf0ec9ada2",
    "benchmark.py": "e1272ebcb290f3d46a2e59bd62a5ecb4bdaa26008a4112b2a8a4cb9f3ecc3429",
    "RESULTS.json": "8ee74ca5fcd5baed5379d1fcf9a4c679ca29984d9cda603397c7f29b021a140c",
}


def validation(root):
    for name, key in PINS.items():
        check(digest((BASE/name).read_bytes()) == key, "stream source pin")
    check(kernel().identity == json.loads((BASE/"RESULTS.json").read_bytes())["state_profile"],
          "online profile")
    return read_validation(root)


def sources(*files):
    return {name: digest((HERE/name).read_bytes()) for name in ("fast.py", "stream.c", *files)}


def check_lerp():
    k = kernel()
    q = 1 << 24
    edge = (0, 1, q-1, q, q+1, S//2-1, S//2, S//2+1, S-q, S-1, S)
    rng = np.random.default_rng(20261230)
    values = np.vstack((np.array(list(itertools.product(edge, repeat=3)), dtype=np.int64),
                        rng.integers(S+1, size=(20000, 3), dtype=np.int64)))
    out = np.zeros(len(values), dtype=np.int64)
    ret = k.lerp(k.high, values.ctypes.data, len(values), out.ctypes.data)
    check(ret == 0, "limb test invocation")
    ties = up = downhill = 0
    for (a, b, t), got in zip(values.tolist(), out.tolist()):
        whole, rem = divmod((S-t)*a+t*b, S)
        bump = 2*rem > S or (2*rem == S and whole%2)
        check(whole + int(bump) == got, "Q48 integer interpolation differs")
        ties += int(2*rem == S)
        up += int(2*rem == S and bump)
        downhill += int(b < a)
    check(0 < up < ties, "tie coverage")
    # Inspect a separate synthetic execution. The observer forwards each call
    # to the checked native function and does no interpolation on its own.
    count = 0

    @ct.CFUNCTYPE(ct.c_uint64, ct.c_uint64, ct.c_uint64, ct.c_uint64)
    def observed(a, b, t):
        nonlocal count
        count += 1
        return k.theta._fn(a, b, t)

    x = np.arange(35, dtype=float).reshape(5, 7) % 17
    obj = FastStream()
    trace = np.empty((len(x), 406))
    for buf in (None, trace.ctypes.data):
        ret = k.apply(obj._state, k.plan, ct.cast(observed, ct.c_void_p),
                      x.ctypes.data, len(x), None, obj._out.ctypes.data, buf)
        check(ret == 0 and count == obj.calls == obj.n*378, "HIA call observer")
    return {"tested": len(values), "halfway": ties, "halfway_up": up,
            "descending": downhill, "observed_native_calls": count}


def gap(y):
    ordered = np.sort(y)
    return float(ordered[-1]-ordered[-2])


class Error:
    def __init__(self):
        self.rows = self.different = self.decisions = self.guarded = 0
        self.max_error = self.max_gap_error = 0.
        self.min_gap = self.threshold_distance = None
        self.exact = sha256()

    def add(self, y, c, exact, n):
        same(y, exact, "NumPy-order projection mismatch")
        self.exact.update(np.asarray(exact, dtype="<f8").tobytes())
        self.rows += 1
        self.different += int(np.count_nonzero(c != y))
        self.max_error = max(self.max_error, float(np.max(np.abs(c-y))))
        d = gap(y)
        self.max_gap_error = max(self.max_gap_error, abs(d-gap(c)))
        ix = select(y)
        if ix >= 0:
            self.min_gap = d if self.min_gap is None else min(self.min_gap, d)
        dist = min(abs(float(y.max())-1.e-10), abs(d-1.e-10))
        self.threshold_distance = dist if self.threshold_distance is None else min(self.threshold_distance, dist)
        self.decisions += int(ix != select(c))
        self.guarded += int(sensitive(c, n))

    def report(self):
        return {"rows": self.rows, "coordinates": 7*self.rows, "c_different": self.different,
                "c_max_error": self.max_error, "c_max_top_two_gap_error": self.max_gap_error,
                "min_reference_gap_when_decided": self.min_gap,
                "min_distance_to_reference_threshold": self.threshold_distance,
                "c_decision_differences": self.decisions, "sensitive": self.guarded,
                "exact_sha256": self.exact.hexdigest()}


def states(ref, obj):
    st = obj._state
    for key, a in (("b", ref.b), ("a", ref.a), ("theta", ref.theta._state),
                   ("error", ref.theta.mode_error)):
        check(bytes(getattr(st, key)) == a.tobytes(), "state mismatch "+key)
    check(obj.n == ref.n and obj.calls == ref.theta.native_calls == obj.n*378, "stream clock")
    if isinstance(obj, ExactStream):
        check(bytes(st.peak) == ref.peak.tobytes() and bytes(st.sum) == ref.total.tobytes(),
              "strict state mismatch")


def trace(x, prefix, final):
    ref, c, exact = IntentStream(), FastStream(), ExactStream()
    for row in x:
        ref.feed_score(row)
        c.feed_score(row)
        exact.feed_score(row)
        states(ref, c)
        states(ref, exact)
        prefix.add(ref.scores(), c.scores(), exact.scores(), ref.n)
    block, strict = FastStream().feed_scores(x), ExactStream().feed_scores(x)
    states(ref, block)
    states(ref, strict)
    check(bytes(c._state) == bytes(block._state), "C block mismatch")
    check(bytes(exact._state) == bytes(strict._state), "strict block mismatch")
    final.add(ref.scores(), block.scores(), strict.scores(), ref.n)
    same(static_scores(x), static_batch(x), "C vs NumPy static")
    return ref


def replay(root):
    rows = validation(root)
    prefix, final = Error(), Error()
    expected = json.loads((BASE/"RESULTS.json").read_bytes())["validation"]
    labels = []
    calls = correct = 0
    for text, label in rows:
        x = drive(text, MODEL)
        ref = trace(x, prefix, final)
        result = route(text)
        check(result["intent"] == ref.result()["intent"] and not result["executed"] and
              result["authority"] == "DENY_ALL", "route or privilege")
        same(result["scores"], FastStream().feed_scores(x).scores(), "text vs numeric")
        calls += result["hia_theta_calls"]
        idx = select(np.asarray(result["scores"]))
        labels.append(idx)
        correct += int(label == idx)
    predicted = digest(np.asarray(labels, dtype="i1").tobytes())
    check(predicted == expected["predictions"]["hia48"] and correct == expected["correct"],
          "validation predictions")
    check(calls == expected["hia_calls_per_complete_evaluation"], "guarded call count")
    check(prefix.exact.hexdigest() == expected["prefix_f64_sha256"] and
          final.exact.hexdigest() == expected["scores_f64_sha256"], "frozen score IDs")
    check(not prefix.decisions and not prefix.guarded and prefix.max_error < 1.e-12,
          "unexpected validation shift")
    return {"prefix": prefix.report(), "final": final.report(), "route_calls": calls,
            "correct": correct, "prediction_sha256": predicted, "abstain": labels.count(-1)}


def sensitivity():
    out = []
    for value, baseline in [("0x1.800000039ac76p+1", 3), ("0x1.00000000d4c38p+3", 8),
                            ("0x1.20000000d336ap+3", 9)]:
        x = np.array([[float.fromhex(value), baseline, 0., 0., 0., 0., 0.]])
        ref = IntentStream().feed_scores(x)
        c = FastStream().feed_scores(x)
        y = ref.scores()
        candidate = c.scores()
        result = classify(x)
        same(result["scores"], y, "sensitive replay")
        check(result["intent"] == ref.result()["intent"] and result["hia_theta_calls"] == 756,
              "replay call ledger")
        try:
            c.result()
        except NearBoundary:
            pass
        else:
            raise ValueError("unprotected threshold")
        out.append({"first_hex": value, "second": baseline, "reference_gap": gap(y),
                    "raw_c_gap": gap(candidate), "reference_choice": select(y),
                    "raw_c_choice": select(candidate), "guarded_choice": select(np.asarray(result["scores"])),
                    "guarded_calls": result["hia_theta_calls"]})
    return out


def artificial():
    prefix, final = Error(), Error()
    rng = np.random.default_rng(20261230)
    cases = [np.zeros((1, 7)), np.full((2, 7), 16.), synthetic(31),
             rng.integers(17, size=(17, 7)).astype(float)[:, ::-1],
             rng.integers(17, size=(512, 7)).astype(float), rng.random((512, 7))*16]
    for x in cases:
        trace(x, prefix, final)
    check(not prefix.decisions and prefix.max_error < 1.e-10, "artificial shift")
    invalid = [np.ones((513, 7)), np.ones((1, 8)), np.empty((0, 7)), np.full((3, 7), -1),
               np.full((1, 7), 17), np.full((1, 7), np.inf), np.full((1, 7), np.nan),
               np.zeros((1, 7), dtype=bool), np.zeros((1, 7), dtype=object)]
    for x in invalid:
        for fn in [FastStream().feed_scores, ExactStream().feed_scores, static_scores]:
            try:
                fn(x)
            except ValueError:
                continue
            raise ValueError("invalid evidence accepted")
    return {"lengths": list(map(len, cases)), "prefix": prefix.report(), "final": final.report(),
            "invalid_rejected": 3*len(invalid)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    report = {"source": sources("check.py"), "stream_profile": kernel().identity,
              "plan": kernel().plan_sha, "interpolation": check_lerp(),
              "threshold_cases": sensitivity(), "artificial": artificial(),
              "validation": replay(args.data)}
    text = json.dumps(report, allow_nan=False, sort_keys=True, indent=2)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(text)
    else:
        check((HERE/"RESULTS.json").read_text() == text, "saved replay")
    print("Verified native HIA, threshold safeguards, state identity, frozen prefixes and decisions.")


if __name__ == "__main__":
    main()
