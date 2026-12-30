"""Usage: python3 -B audit.py UPSTREAM_DIRECTORY  > report.json"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
import numpy as np

from single import REF, ROLES, Decode, check, encode, profile, source_files, verify
from proof import certify


def hash_array(x):
    return sha256(np.asarray(x, dtype="<i8").tobytes()).hexdigest()


def generated(weights):
    history = np.random.default_rng(381805)
    fresh = random.Random(int(REF["commit"], 16))
    for role, vec in weights.items():
        caps = np.asarray(profile(role), dtype=np.int64)
        w = np.asarray(vec, dtype=np.int64)
        draws = history.integers(0, caps+1, size=(4096, len(caps)))
        old = np.vstack([draws, caps, caps*0, caps*(w < 0), caps*(w > 0)])
        seen = set(map(tuple, old.tolist()))
        unique = len(seen)
        new, retries = [], 0
        while len(new) < 8192:
            row = tuple(fresh.randrange(m+1) for m in profile(role))
            if row in seen:
                retries += 1
                continue
            new.append(row)
            seen.add(row)
        check(len(seen)-unique == 8192, "independent panel")
        yield role, old, np.asarray(new, dtype=np.int64), unique, retries


def preimages(weights):
    """Integer convolution, independent of any nonlinear evaluation."""
    totals = {}
    for role, w in weights.items():
        counts = Counter({0: 1})
        for c, m in zip(w, profile(role)):
            nxt = Counter()
            for key, count in counts.items():
                for k in range(m+1):
                    nxt[key + k*c] += count
            counts = nxt
        totals[role] = dict(distinct_integers=len(counts), events=sum(counts.values()),
                            largest_bucket=max(counts.values()))
    return totals


def rejected(fn):
    try:
        fn()
    except ValueError:
        return 1
    raise RuntimeError("accepted an invalid test")


def negatives(files, model, reader):
    tests = Counter()
    for name, payload in files.items():
        bad = dict(files)
        bad[name] = payload + b" "
        tests["identity"] += rejected(lambda: verify(bad))
    for bad in ("Point", "missing", "", None, 42, True):
        tests["unknown_role"] += rejected(lambda: reader.predict(model, bad, [[0]*18]))
    for role in ROLES:
        caps = profile(role)
        zero = [0]*len(caps)
        for batch in (None, [], [None], [zero[:-1]], [zero+[0]], [zero, zero[:-1]]):
            tests["shape"] += rejected(lambda: reader.predict(model, role, batch))
        for j, cap in enumerate(caps):
            for x in (-1, cap+1, 0.0, False, True, float("nan"), float("inf"), "0", None, np.int64(0)):
                trial = zero.copy()
                trial[j] = x
                tests["range" if type(x) is int else "type"] += rejected(
                    lambda: reader.predict(model, role, [zero, trial]))
    for key, signal in (
        ("nonfinite", np.array([np.nan, np.inf, -np.inf])),
        ("all_midpoints", reader.half),
        ("outside", np.array([reader.table[0]-reader.step, reader.table[-1]+reader.step])),
    ):
        _, _, ok = reader.invert(signal)
        check(not ok.any(), "unexpected numeric acceptance")
        tests[key] += len(signal)
    return dict(tests)


def controls(f, k, x):
    role = (k+1) % len(ROLES)
    def rot(v):
        return np.roll(v, 1, axis=0)
    def col(v):
        return np.roll(v, 1, axis=1)
    def half(v):
        return v.astype(np.float16).astype(np.float64)
    yield "bound", f, k, x
    yield "row_reversal", f, k, x[::-1]
    by_role = f._replace(h=rot(f.h), b=rot(f.b), g=rot(f.g))
    yield "joint_role", by_role, role, x
    by_axis = f._replace(gram=col(rot(f.gram)), h=col(f.h))
    yield "joint_axis", by_axis, k, col(x)
    yield "wrong_role", f, role, x
    yield "wrong_axis", f._replace(h=col(f.h)), k, x
    yield "input_f16", f, k, half(x)
    yield "driver_f16", f._replace(h=half(f.h)), k, x


def validate(src):
    files = source_files(src)
    weights, fields, old_reference = verify(files)
    proof = certify(weights, fields)
    decoder = Decode()
    pre = preimages(weights)
    check(all(pre[r]["events"] == proof["domain"][r]["count"] for r in ROLES), "domain")
    checks = negatives(files, fields["0.1B"], decoder)
    old_report, independent, per_arm, cases = {}, {}, {}, {}
    payloads = json.loads(files["action_fields.json"])["fields"]
    for scale in fields:
        old_report[scale], per_arm[scale], cases[scale] = {}, {}, {}
    for k, (role, old, new, nuniq, retries) in enumerate(generated(weights)):
        ref_old, expected = old @ weights[role], new @ weights[role]
        o, x = encode(role, old.tolist()), encode(role, new.tolist())
        independent[role] = dict(old_unique=nuniq, old_inputs_sha256=hash_array(old),
                                 new_n=len(new), new_discarded=retries,
                                 new_inputs_sha256=hash_array(new), new_expected_sha256=hash_array(expected))
        for scale, field in fields.items():
            rlimit = proof["ieee"]["by_scale"][scale][role]["residual_upper"]
            score, err, ok, _, _ = decoder.measure(field, k, o)
            original = old_reference[scale][role]
            mismatch = int(np.sum(score != ref_old))
            report = dict(n=len(o), mismatch=mismatch, rejected=int((~ok).sum()),
                          digest=hash_array(score), worst=float(err.max()),
                          original_worst=original["worst"], absolute_delta=abs(float(err.max())-original["worst"]))
            report["same_integer_stream"] = all(report[j] == original[j] for j in ("n","digest","mismatch"))
            check(ok.all() and mismatch == 0 and report["same_integer_stream"], "historical stream")
            check(report["worst"] < rlimit, "observed residual outside proof")
            old_report[scale][role] = report
            baseline_y = None
            for name, model, slot, z in controls(field, k, x):
                out, dist, accept, domain, y = decoder.measure(model, slot, z)
                if name == "row_reversal":
                    out, dist, accept, domain, y = (a[::-1] for a in (out, dist, accept, domain, y))
                if name == "bound":
                    baseline_y = y
                wrong = accept & (out != expected)
                correct = accept & (out == expected)
                if name in ("bound", "row_reversal", "joint_role", "joint_axis"):
                    check(correct.all() and dist.max() < rlimit, "equivariant transformation")
                summary = per_arm[scale].setdefault(name, dict(n=0, correct=0, wrong_accept=0,
                                  refused=0, beyond_drive_domain=0, peak_accepted_residual=0.0,
                                  peak_latent_change_in_domain=0.0))
                summary["n"] += len(x)
                summary["correct"] += int(correct.sum())
                summary["wrong_accept"] += int(wrong.sum())
                summary["refused"] += int((~accept).sum())
                summary["beyond_drive_domain"] += int((~domain).sum())
                summary["peak_accepted_residual"] = max(summary["peak_accepted_residual"],
                                                        float(dist[accept].max(initial=0)))
                summary["peak_latent_change_in_domain"] = max(summary["peak_latent_change_in_domain"],
                                            float(np.abs(y[domain]-baseline_y[domain]).max(initial=0)))
                if wrong.any() and name not in cases[scale]:
                    j = int(np.flatnonzero(wrong)[0])
                    cases[scale][name] = dict(role=role, index=j, features=new[j].tolist(),
                           reference=int(expected[j]), received=int(out[j]), residual=float(dist[j]))
            check(hash_array(decoder.predict(field, role, new.tolist())) == hash_array(expected),
                  "public interface scores")
    reproducibility = {name: sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                       for name in ("single.py", "proof.py", "source_bound.py", "audit.py", "REFERENCE.json", "PLAN_ZH.md")}
    return dict(commit=REF["commit"], local_sha256=reproducibility, numpy=np.__version__,
                python=sys.version.split()[0], fields={s: v["sha256"] for s,v in payloads.items()},
                observed_book_step=decoder.step, observed_threshold=decoder.tolerance,
                certificate=proof, score_preimages=pre, rejected_tests=checks, old=old_report,
                panels=independent, new=per_arm, first_wrong_accept=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="pinned checkout or tools/hcsn/grounded_stem_20261230 subtree")
    args = parser.parse_args()
    print(json.dumps(validate(args.source), indent=2, allow_nan=False))
