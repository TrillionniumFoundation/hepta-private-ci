"""Paired confirmation on new legal E6 worlds. See PROTOCOL.md."""
import hashlib
import json
import multiprocessing as mp
import sys
import time
from collections import Counter
from pathlib import Path

from storage import KEYS, np, store, weights, forward, replace
import inverse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "circuit_e6"))
import study as s
import quantized

SEED, STRIDE = 571783623, 27191
PROFILES = [("f32", "f32"), ("f16", "f32"), ("bf16", "f32"),
            ("f16", "f16"), ("bf16", "bf16")]
METHODS = ("keep", "legacy", "tangent", "adam", "word")
ARM = dict(w1="single", b1="single", w2="single", b2="single",
           clean="clean", double="double")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def doubles(p):
    return {k: v.astype(np.float64) for k, v in p.items()}


def equal(a, b):
    return all(np.array_equal(a[k], b[k]) for k in KEYS)


def adam(q, x, kind, obs, goal):
    """Quantized forward. Full-batch straight-through Adam on response MSE."""
    master = doubles(q)
    m = {k: np.zeros_like(w) for k, w in master.items()}
    v = {k: np.zeros_like(w) for k, w in master.items()}
    x64 = x.astype(np.float64)
    best, error = q, np.inf
    for step in range(65):
        current = weights(master, kind)
        raw, h, _ = forward(current, x, kind)
        e = store(raw, obs).astype(np.float64) - goal
        loss = np.mean(e**2)
        if loss < error:
            best, error = current, loss
        if step == 64 or loss == 0:
            break
        h = h.astype(np.float64)
        dy = (2 / e.size) * e
        dh = (dy @ current["w2"].astype(np.float64)) * (1 - h*h)
        grad = dict(w1=dh.T @ x64, b1=dh.sum(0), w2=dy.T @ h, b2=dy.sum(0))
        for k, g in grad.items():
            m[k] = 0.9*m[k] + 0.1*g
            v[k] = 0.999*v[k] + 0.001*g*g
            mean = m[k] / (1 - 0.9**(step+1))
            var = v[k] / (1 - 0.999**(step+1))
            master[k] -= 0.001 * mean / (np.sqrt(var)+1.e-8)
    return best


def ref64(p, q, x):
    target = s.net(p, x)
    ans = {}
    for label, dtype in [("f32", np.float32), ("f16", np.float16)]:
        prop, n = quantized.solve(q, x[:32], target[:32].astype(dtype))
        t, key = s.apply(q, prop)
        wrong = max(abs(t[k]-p[k]).max() for k in KEYS) > 1.e-9
        approve = key is not None and np.array_equal(
            s.net(t, x[32:96]).astype(dtype), target[32:96].astype(dtype))
        ans[label] = dict(proposed=int(key is not None), accepted=int(approve),
                          wrong_proposal=int(key is not None and wrong),
                          wrong_accepted=int(approve and wrong),
                          ambiguous=int(n > 1), empty=int(n == 0))
    return ans


def case_input(seed, kind):
    rng = np.random.default_rng(seed)
    p = s.permuted(rng)
    q, loc = s.inject(rng, p, kind)
    doses = {k: np.rint((q[k]-p[k])*inverse.S).astype(np.int64) for k in KEYS}
    tr, roots, later, _ = s.data(seed+53)
    pack = lambda i: np.concatenate((tr[i], roots[i][:32], later[i][:32],
                                     roots[i][32:], later[i][32:]))
    x, mask = pack(0), pack(1)
    assert x.shape == (224, 85) and np.isfinite(x).all()
    return p, q, loc, doses, x, mask


def probe(q, y, train_x, kind, obs):
    q64 = doubles(q)
    xo = train_x.astype(np.float64)
    t = time.process_time_ns()
    proposed, n = quantized.solve(q64, xo, y.astype("e" if obs == "f16" else "f"))
    legacy = replace(q, proposed, kind)
    elapsed = lambda: (time.process_time_ns()-t) / 1e6
    timings = {"keep": 0., "legacy": elapsed()}
    t = time.process_time_ns()
    tangent = replace(q, s.tangent(q64, xo, y.astype(float)), kind)
    timings["tangent"] = elapsed()
    t = time.process_time_ns()
    grad = adam(q, train_x, kind, obs, y)
    timings["adam"] = elapsed()
    t = time.process_time_ns()
    status, choices = inverse.solve(q, train_x, y, kind, obs)
    word = (replace(q, choices[0][0], kind) if status == "unique" else q)
    timings["word"] = elapsed()
    if status == "ambiguous":
        assert choices[0][0] != choices[1][0]
    return dict(keep=q, legacy=legacy, tangent=tangent, adam=grad, word=word), (
        timings, n, status, choices)


def one_profile(data, kind, obs):
    p, _, loc, doses, x, mask = data
    clean = weights(p, kind)
    q = {k: inverse.corrupt(clean[k], doses[k], kind) for k in KEYS}
    assert sum(np.count_nonzero(clean[k] != q[k]) for k in KEYS) == len(loc)
    x = store(x, kind)
    truth, h, a = forward(clean, x, kind)
    goal = store(truth, obs)
    phases = (slice(0, 32), slice(32, 96), slice(96, None))
    cal, val, test = phases
    clean_action = s.action(truth[test].astype(float), mask[test])
    raw64 = s.net(doubles(clean), x[cal].astype(float))
    raw_legacy = raw64.astype("e" if obs == "f16" else "f").astype(float)
    true_diff = {k: (q[k].astype(float)-clean[k].astype(float))*inverse.S for k in KEYS}
    offgrid = any(a != round(a) or not inverse.A <= abs(a) <= inverse.B
                  for k, ix in loc for a in [true_diff[k][ix]])
    drift = abs(raw64 - truth[cal])
    native = forward(clean, x[cal], kind, native=True)[0]
    rev = forward(clean, x[cal], kind, reverse=True)[0]
    alternatives, info = probe(q, goal[cal], x[cal], kind, obs)
    timings, n, status, choices = info
    assert equal(clean, weights(p, kind))
    assert all(np.array_equal(q[k], inverse.corrupt(clean[k], doses[k], kind)) for k in KEYS)
    if len(loc) == 1:
        assert status not in ("empty", "inconsistent")
        assert status != "unique" or equal(clean, alternatives["word"])
    if not loc:
        assert status == "silent"
    diag = dict(offgrid=int(offgrid), over_pad=int(np.count_nonzero(drift > 1e-12)),
                legacy_teacher_diff=int(np.count_nonzero(raw_legacy != goal[cal])),
                native_tanh_diff=int(np.count_nonzero(store(native, obs) != goal[cal])),
                reversed_diff=int(np.count_nonzero(store(rev, obs) != goal[cal])),
                legacy_zero=int(n == 0), legacy_many=int(n > 1),
                legacy_one=int(n == 1), silent=int(status == "silent"),
                empty=int(status == "empty"), ambiguous=int(status == "ambiguous"),
                unique=int(status == "unique"), inconsistent=int(status == "inconsistent"),
                witnesses_diff_sites=0, witnesses_diff_val=0, witnesses_diff_test=0)
    if status == "ambiguous":
        replay_a, replay_b = [store(forward(replace(q, prop, kind), x, kind)[0], obs)
                              for prop, _ in choices]
        assert np.array_equal(replay_a[cal], goal[cal]) and np.array_equal(replay_b[cal], goal[cal])
        diag.update(witnesses_diff_sites=int(choices[0][0][:2] != choices[1][0][:2]),
                    witnesses_diff_val=int(not np.array_equal(replay_a[val], replay_b[val])),
                    witnesses_diff_test=int(not np.array_equal(replay_a[test], replay_b[test])))
    measures = {}
    for method, t in alternatives.items():
        proposed = not equal(t, q)
        wrong = not equal(t, clean)
        true = forward(t, x, kind)[0]
        replay = store(true[:96], obs)
        fit = bool(np.array_equal(goal[cal], replay[cal]))
        checked = bool(np.array_equal(goal[val], replay[val]))
        passed = proposed and fit and checked
        if method in ("word", "legacy") and proposed and not passed:
            true = forward(q, x, kind)[0]
            t = q
        final = not equal(q, t)
        exact = equal(clean, t)
        diff = true[test].astype(float)-truth[test]
        mismatch = s.action(true[test].astype(float), mask[test]) != clean_action
        measures[method] = dict(proposed=int(proposed), bad_proposal=int(proposed and wrong),
            calibration_fit=int(fit), gate_pass=int(passed), gate_false=int(passed and wrong),
            edits=int(final), false_edits=int(final and not exact), restored=int(exact),
            root_miss=int(mismatch[:96].sum()), later_miss=int(mismatch[96:].sum()),
            raw_mse=float(np.mean(diff**2)), cpu_ms=float(timings[method]))
    return dict(diag=diag, methods=measures)


def task(arg):
    seed, kind = arg
    data = case_input(seed, kind)
    ref = ref64(data[0], data[1], data[4])
    modes = {f"{k}_{o}": one_profile(data, k, o) for k, o in PROFILES}
    return dict(seed=seed, kind=kind, reference=ref, modes=modes,
                feature_sha256=hashlib.sha256(data[4].astype("<f8").tobytes()).hexdigest())


def add(rows):
    total = Counter()
    for row in rows:
        total.update(row)
    return dict(total)


def aggregate(rows):
    out = {}
    for group in ["single", "clean", "double"]:
        selected = [row for row in rows if ARM[row["kind"]] == group]
        g = out[group] = dict(n=len(selected), reference={}, modes={})
        for prec in ("f32", "f16"):
            g["reference"][prec] = add(r["reference"][prec] for r in selected)
        for mode in selected[0]["modes"]:
            arms = [row["modes"][mode] for row in selected]
            block = g["modes"][mode] = dict(diag=add(r["diag"] for r in arms), methods={})
            if group == "single":
                block["word_restored_by_site"] = {
                    k: sum(row["modes"][mode]["methods"]["word"]["restored"]
                           for row in selected if row["kind"] == k) for k in KEYS}
            for method in METHODS:
                m = block["methods"][method] = add(r["methods"][method] for r in arms)
                for key in ["raw_mse", "cpu_ms"]:
                    m[key] /= len(arms)
                m["cpu_ms"] = round(m["cpu_ms"], 4)
                m["increased_mse"] = sum(r["methods"][method]["raw_mse"] >
                                          r["methods"]["keep"]["raw_mse"] for r in arms)
    return out


def main():
    files = ["PROTOCOL.md", "storage.py", "inverse.py", "stress.py",
             "../circuit_e6/study.py", "../circuit_e6/quantized.py",
             "../neuron_evidence/guard.py", "../neuron_evidence/experiment.py",
             "../neuron_evidence/pinned.sha256"]
    pins = {k: digest(HERE / k) for k in files}
    assert pins["PROTOCOL.md"] == "f78e75fa08b87557aeedec0d477e50fcd6710e229feff9a20eb2bcb0783b1638"
    runs = [(SEED+STRIDE*(i+1), s.CLASSES[i % 6]) for i in range(96)]
    with mp.get_context("fork").Pool(3) as workers:
        rows = list(workers.imap(task, runs))
    # Store deterministic per-case statuses and digest all metrics except time.
    compact = {}
    for mode in rows[0]["modes"]:
        arm = [r["modes"][mode] for r in rows]
        compact[mode] = dict(word="".join(next(k[0] for k in
            ("silent","empty","ambiguous","unique","inconsistent") if r["diag"][k]) for r in arm),
            edits={m: "".join("F" if r["methods"][m]["false_edits"] else
                             "T" if r["methods"][m]["edits"] else "." for r in arm) for m in METHODS})
    result = aggregate(rows)
    for r in rows:
        for mode in r["modes"].values():
            for m in mode["methods"].values():
                m.pop("cpu_ms")
    print(json.dumps(dict(seed=SEED, stride=STRIDE, cases=len(rows), numpy=np.__version__,
        python=sys.version.split()[0], pins=pins, compact=compact,
        metrics_sha256=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
        results=result), indent=1, allow_nan=False))


if __name__ == "__main__":
    main()
