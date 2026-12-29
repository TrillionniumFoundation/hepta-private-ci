"""Independent prequential replay, repository-balanced scores and HIA row checks."""
import argparse
from collections import Counter
import datetime as dt
from hashlib import sha256
import json
import math
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from tools.hcsn.renewal_evidence_20261228.native_dense import NativeAffine

REPOS = ("numpy/numpy", "scipy/scipy", "pandas-dev/pandas", "matplotlib/matplotlib",
         "python/cpython", "scikit-learn/scikit-learn", "rust-lang/rust", "golang/go",
         "microsoft/TypeScript", "nodejs/node", "django/django", "pallets/flask")
REQUIRED = ("no_stem", "compact_mix", "ema", "constant", "unmodified")
BASE = ("constant", "markov", "ema", "rare", "frequent", "repeat")
METHODS = BASE + ("half", "mean_unseen", "compact", "no_stem", "compact_mix",
                  "unmodified", "outside", "inside")
WIDTH = {"0.1B": 1024, "0.5B": 2048, "1B": 2560}
Q = 1 << 24


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def equal(a, b, tolerance, name):
    x, y = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    ensure(x.shape == y.shape and x.size > 0, "shape: " + name)
    err = float(np.max(abs(x-y)))
    ensure(err <= tolerance, f"{name} absolute error {err:g} > {tolerance:g}")
    return err


def stamp(text):
    if type(text) is int:
        return text
    t = dt.datetime.fromisoformat(text)
    ensure(t.tzinfo is not None and t.utcoffset() == dt.timedelta(0), "expected UTC")
    return t


def validate(panel):
    ensure(isinstance(panel, list) and panel, "empty panel")
    seen = set()
    workflows = set()
    counts = Counter()
    for s in panel:
        n = len(s["y"])
        k = (s["repo"], s["workflow"])
        counts[k[0]] += 1
        ensure(k[0] in REPOS and k not in workflows and 0 < counts[k[0]] <= 2,
               "duplicate or unexpected workflow")
        workflows.add(k)
        ensure(48 <= n <= 128 and len(s["run_ids"]) == len(s["t"]) == n and
               all(type(y) is int and y in (0, 1) for y in s["y"]), "invalid outcome stream")
        for rid in s["run_ids"]:
            ensure((k[0], rid) not in seen, "reused run")
            seen.add((k[0], rid))
        times = list(map(stamp, s["t"]))
        ensure(all(a < b for a, b in zip(times, times[1:])), "non-increasing update time")


def selection(raw, panel):
    ensure(set(raw) == set(REPOS), "repository list")
    chosen = []
    summary = {}
    for repo in REPOS:
        pages = raw[repo]
        ensure(len(pages) <= 8 and all(len(page) <= 100 for page in pages), "page extent")
        # Reverse iteration with assignment retains the first occurrence in API order.
        records = [record for page in pages for record in page]
        first = {row[0]: row for row in reversed(records)}
        eligible = [(int(wid), stamp(t), rid, t, result == "success")
                    for rid, wid, t, result in first.values() if result in ("success", "failure")]
        multiplicity = Counter((wid, when) for wid, when, *_ in eligible)
        by_id = {}
        for wid, when, rid, t, success in sorted(eligible):
            if multiplicity[wid, when] == 1:
                by_id.setdefault(wid, []).append((rid, t, int(success)))
        ids = [wid for wid in by_id if len(by_id[wid]) >= 48]
        ids.sort(key=lambda wid: (-len(by_id[wid]), wid))
        for wid in ids[:2]:
            selected = by_id[wid][-128:]
            chosen.append(dict(repo=repo, workflow=wid, run_ids=[v[0] for v in selected],
                               t=[v[1] for v in selected], y=[v[2] for v in selected]))
        summary[repo] = dict(pages=len(pages), runs=len(records), duplicate_ids=len(records)-len(first),
                             eligible=len(eligible), excluded_tied=sum(c for c in multiplicity.values()
                                                                       if c > 1),
                             qualifying_workflows=len(ids), retained=min(len(ids), 2))
    ensure(chosen == panel, "panel differs from independent selection")
    return summary


def constant_change_evidence(logs, successes, h):
    """Append p(y[:n]) by summing over the start of the terminal segment."""
    n = len(successes)-1
    vectors, predictions = [], []
    for j in range(n):
        length, ones = n-j, successes[-1]-successes[j]
        # Integrated Bernoulli likelihood with a Jeffreys prior on this segment.
        log_part = (math.lgamma(ones+.5) + math.lgamma(length-ones+.5)
                    - math.lgamma(length+1) - math.log(math.pi))
        weight = logs[j] + (math.log(h) if j else 0.) + (length-1)*math.log1p(-h)
        vectors.append(math.exp(weight + log_part))
        predictions.append((ones+.5)/(length+1))
    evidence = math.fsum(vectors)
    logs.append(math.log(evidence))
    return h*.5 + (1-h)*math.fsum(w*p for w, p in zip(vectors, predictions))/evidence


def physical(drive, duration):
    # The two permitted amplitudes always fall below the .825 boundary.
    y = .825-drive
    z = math.exp(-y)
    call = (1-z)**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*z**4-(1-z))
    put = (1+3*y)*math.exp(-3*y)
    hit = (.625+.5*y)*z*z
    lam = .5+hit
    steady = .5/lam
    target = (3*min(1., max(0., call))+9*put+4*steady*hit)/16
    db, da = math.exp(-.75*duration), math.exp(-lam*duration)
    coupling = .1875*hit*(db-da)/(lam-.75)
    return db, da, coupling, target, steady


CHANNELS = {(sign, duration): physical(.4*sign, duration)
            for sign in (-1, 1) for duration in (.91, .135)}


def mixture(previous, probabilities, actual, step):
    if previous is None:
        return [1/len(probabilities)]*len(probabilities)
    weights, forecasts = previous
    likelihood = [max(.001, min(.999, p if actual else 1-p)) for p in forecasts]
    post = [a*p for a, p in zip(weights, likelihood)]
    switch = 1/(step+8)
    evidence = math.fsum(post)
    return [(1-switch)*m/evidence + switch/len(weights) for m in post]


def online(obs, fast_slow):
    """One observation at a time. No outcome after the current prefix is supplied."""
    successes = [0]
    counts = [[0, 0], [0, 0]]
    last = None
    evidence = [[0.], [0.]]
    history = [None]*3
    state = {(clock, polarity): (.5, .5) for clock in (.91, .135) for polarity in (-1, 1)}
    average = .5
    for step, (actual, trace) in enumerate(zip(obs, fast_slow, strict=True)):
        successes.append(successes[-1]+actual)
        if last is not None:
            counts[last][actual] += 1
        last = actual
        average = .8*average + .2*actual
        values = [(successes[-1]+.5)/(step+2),
                  (counts[actual][1]+.5)/(sum(counts[actual])+1), average,
                  constant_change_evidence(evidence[0], successes, 1/128),
                  constant_change_evidence(evidence[1], successes, 1/16), .99 if actual else .01]
        p = dict(zip(BASE, values))
        small = []
        for clock in (.91, .135):
            for polarity in (1, -1):
                key = clock, polarity
                b, a = state[key]
                db, da, coupling, target, steady = CHANNELS[(2*actual-1)*polarity, clock]
                state[key] = (target + db*(b-target) + coupling*(a-steady), steady+da*(a-steady))
            small.append(.5 + 1.5*(state[clock, 1][0]-state[clock, -1][0])/.7285917876150405)
        p["compact"], p["half"] = sum(small)/2, .5
        for j, (name, entries) in enumerate((("no_stem", values), ("compact_mix", values+small),
                                             ("outside", values+list(map(float, trace))))):
            posterior = mixture(history[j], entries, actual, step)
            p[name] = math.fsum(w*x for w, x in zip(posterior, entries))
            history[j] = posterior, entries
        offset = math.fsum([w*x for w, x in zip(posterior, values)] + [.5*sum(posterior[-2:])])
        yield p, posterior[-2:], offset


def analytic_heads(d):
    # Rebuild the three readout directions directly from their DCT coordinates.
    j = np.arange(d, dtype=np.int64)[None, :]
    modes = np.arange(32, 40, dtype=np.int64)[:, None]
    basis = np.cos((math.pi/d)*(j+.5)*modes)*math.sqrt(2/d)
    basis[((2*j+1)*modes) % (2*d) == d] = 0.
    quick, slow = np.split(basis/(math.sqrt(d)/8), 2)
    return tuple(a.astype("<f4") for a in (slow, quick-slow, .25*(quick+slow)))


def score(panel, forecasts, focal):
    repositories = sorted({s["repo"] for s in panel})
    by_repo = {name: {} for name in repositories}
    losses = []
    sums = Counter()
    offset = 0
    for stream in panel:
        target = stream["y"][8:]
        n = len(target)
        row = {}
        for key, predictions in forecasts.items():
            block = predictions[offset:offset+n]
            ensure(len(block) == n, "missing prediction")
            total = math.fsum((float(x)-y)**2 for x, y in zip(block, target))
            sums[key] += total
            row[key] = total/n
            by_repo[stream["repo"]].setdefault(key, []).append(row[key])
        offset += n
        losses.append(row)
    ensure(all(len(x) == offset for x in forecasts.values()), "unused forecast")
    for repo, methods in by_repo.items():
        by_repo[repo] = {key: math.fsum(v)/len(v) for key, v in methods.items()}
    summary = {}
    checks = {}
    for key in forecasts:
        values = [by_repo[repo][key] for repo in repositories]
        delta = [by_repo[repo][focal]-by_repo[repo][key] for repo in repositories]
        omitted = [math.fsum(delta[:i]+delta[i+1:])/(len(delta)-1) for i in range(len(delta))
                   if len(delta) > 1]
        wins = sum(d < -1.e-10 for d in delta)
        summary[key] = dict(pooled=sums[key]/offset,
                            stream_mean=math.fsum(row[key] for row in losses)/len(losses),
                            repository_mean=math.fsum(values)/len(values),
                            inside_minus=math.fsum(delta)/len(delta), inside_wins=wins,
                            inside_losses=sum(d > 1.e-10 for d in delta), leave_one_out=omitted)
        if key in REQUIRED:
            checks[key] = dict(lower=math.fsum(delta) < 0, majority=2*wins > len(delta),
                               negative_loo=bool(omitted) and max(omitted) < 0)
    gate = len(repositories) >= 6 and all(all(group.values()) for group in checks.values())
    return dict(n=offset, workflow_losses=losses, repository_losses=by_repo,
                methods=summary, checks=checks, meets_numeric_gate=gate)


def check_scores(actual, expected, panel, stem):
    ensure(actual["n"] == expected["n"] and len(expected["streams"]) == len(panel)
           and expected["repos"] == sorted(actual["repository_losses"]), "panel dimensions")
    errors = []
    for i, ref in enumerate(expected["streams"]):
        ensure((ref["repo"], ref["workflow"], ref["n"]) ==
               (panel[i]["repo"], panel[i]["workflow"], len(panel[i]["y"])-8),
               "workflow score order")
        errors.append(equal(ref["stem_mass"], stem[i], 1.e-10, "stem mixture mass"))
        for name in METHODS:
            errors.append(equal(actual["workflow_losses"][i][name], ref["loss"][name],
                                1.e-10, "workflow Brier " + name))
    for name in METHODS:
        for key, value in actual["methods"][name].items():
            if key == "leave_one_out" and not value:
                ensure(not expected["methods"][name][key], "unexpected omissions")
            else:
                errors.append(equal(value, expected["methods"][name][key], 1.e-10,
                                    "summary " + name + "/" + key))
    return max(errors)


def native_rows(native, hidden, weights, bias):
    result, bound, errors = [], [], []
    start = perf_counter()
    for x, w, b in zip(hidden, weights, bias, strict=True):
        # Every affine row differs. Run each once and verify Q48 in NativeAffine.
        value = float(native.linear(x[None, None], w[None], np.array([b], "<f4"))[0, 0, 0])
        xf, wf = x.astype(float), w.astype(float)
        ideal = float(xf @ wf) + float(b)
        # Half a Q24 unit per operand, a cross term, and the F32 output conversion.
        q = .5/Q
        limit = q*(float(abs(xf).sum()+abs(wf).sum())+1) + len(x)*q*q
        limit += float(abs(np.spacing(np.float32(value))))/2 + 1.e-12
        ensure(abs(value-ideal) <= limit, "Q24 readout exceeds rounding bound")
        result.append(value)
        errors.append(abs(value-ideal))
        bound.append(limit)
    return np.array(result), max(errors), max(bound), perf_counter()-start


def input_prefix_test(panel):
    # Exercise the original input construction with every future suffix flipped.
    from tools.hcsn.online_cell_20261228.replay import inputs
    original = inputs(panel)
    cases = 0
    for t in range(max(len(s["y"]) for s in panel)-1):
        changed = [dict(s, y=s["y"][:t+1]+[1-y for y in s["y"][t+1:]]) for s in panel]
        other = inputs(changed)
        ensure(np.array_equal(original[:, :t+1], other[:, :t+1]), "encoder future access")
        cases += sum(t+1 < len(s["y"]) for s in panel)
    return cases


def writer_prefix_test(obs, hidden, mem, learn):
    # This is a separate black-box perturbation test, never the reference calculation.
    from tools.hcsn.online_cell_20261228.controller import propose
    prior = propose(obs, hidden, mem, learn)
    count = 0
    for cut in range(1, len(obs)):
        y, h = obs.copy(), hidden.copy()
        y[cut:] = 1-y[cut:]
        h[cut:] = -h[cut:]
        modified = propose(y, h, mem, learn)
        for a, b in zip(prior[1:], modified[1:]):
            ensure(np.array_equal(a[:cut], b[:cut]), "writer inspected later outcomes")
        for name in prior[0]:
            ensure(np.array_equal(prior[0][name][:cut], modified[0][name][:cut]),
                   "earlier prediction changed with suffix")
        count += 1
    return count


def run(panel, path, size, panel_hash, body, native):
    meta = json.loads((path/(size+".json")).read_bytes())
    d = WIDTH[size]
    total = sum(len(s["y"])-1 for s in panel)
    ensure(meta["panel"] == panel_hash and meta["parent"] == body["parent"] and
           meta["pin"] == body["manifest"] and meta["size"] == size and
           meta["parameters_per_edit"] == d+1 and meta["proposals"] == total and
           meta["positions"] == len(panel)*128, "replay identity")
    with np.load(path/(size+".npz"), allow_pickle=False) as archive:
        saved = {k: archive[k] for k in archive.files}
    ensure(set(saved) == set(METHODS) | {"weight", "bias", "mass", "h", "base", "mem", "learn"}
           and set(saved) == set(meta["outputs"]), "replay payload")
    for name, data in saved.items():
        ensure(np.isfinite(data).all() and sha256(data.tobytes()).hexdigest() == meta["outputs"][name],
               "saved array fingerprint: " + name)
    ensure(saved["h"].shape == (len(panel), 128, d) and saved["weight"].shape == (total, d)
           and saved["mass"].shape == (total, 2) and saved["bias"].shape == (total,)
           and all(saved[k].dtype == np.float32 for k in ("weight", "bias", "h", "base")),
           "saved array layout")
    mem, learn, pred = analytic_heads(d)
    ensure(np.array_equal(mem, saved["mem"]) and np.array_equal(learn, saved["learn"]),
           "analytic directions differ")
    parent = saved["h"].reshape(-1, d) @ pred.T + np.float32(.5)
    pred_err = equal(parent.reshape(len(panel), 128, 4), saved["base"], 1.e-5, "parent PRED")
    forecasts = {key: [] for key in METHODS}
    native.reset()
    counter = Counter()
    errors = Counter()
    stem, hia = [], []
    seen = {}
    offset = cuts = duplicate = divergent = 0
    duration = 0.
    for i, stream in enumerate(panel):
        lane = i % 4
        obs = np.array(stream["y"][:-1], dtype=np.int64)
        n = len(obs)
        h = saved["h"][i, :n]
        # Equal prefix histories in the same input lane should give equal hidden vectors,
        # even where the next outcomes differ. No hidden vectors are recomputed here.
        for t in range(n):
            key = (lane, tuple(stream["y"][:t+1]))
            nxt = stream["y"][t+1]
            if key in seen:
                prev, future = seen[key]
                duplicate += 1
                divergent += int(future != nxt)
                val = equal(prev, h[t], 1.e-5, "shared-prefix hidden")
                errors["shared_prefix_h"] = max(errors["shared_prefix_h"], val)
            else:
                seen[key] = h[t], nxt
        cuts += writer_prefix_test(np.array(stream["y"], dtype=np.int64),
                                   saved["h"][i, :n+1], mem[lane], learn[lane])
        basis = np.array([(mem[lane]+learn[lane])/2, mem[lane]/2], "<f4")
        traces = h @ basis.T + np.float32(.5)
        sequence = list(online(obs.tolist(), traces))
        mass = np.asarray([x[1] for x in sequence])
        weight = (mass @ basis).astype("<f4")
        bias = np.array([x[2] for x in sequence], "<f4")
        sl = slice(offset, offset+n)
        for key, ref in (("mass", mass), ("weight", weight), ("bias", bias)):
            tol = 1.e-10 if key == "mass" else 1.e-7
            err = equal(ref, saved[key][sl], tol, "replacement " + key)
            errors[key] = max(errors[key], err)
            counter[key+"_nonidentical"] += int(np.count_nonzero(ref != saved[key][sl]))
        stem.append(float(np.sum(mass[7:], axis=1).mean()))
        inside = np.sum(saved["weight"][sl]*h, axis=1) + saved["bias"][sl]
        outside = np.array([x[0]["outside"] for x in sequence])
        raw = equal(inside, outside, 1.e-5, "unclipped outside mix")
        errors["inside_vs_outside_raw"] = max(errors["inside_vs_outside_raw"], raw)
        binary, err, limit, elapsed = native_rows(native, h, saved["weight"][sl], saved["bias"][sl])
        duration += elapsed
        errors["native_vs_f64"] = max(errors["native_vs_f64"], err)
        errors["native_rounding_bound"] = max(errors["native_rounding_bound"], limit)
        errors["native_vs_f32_raw"] = max(errors["native_vs_f32_raw"],
                                          float(abs(binary-inside).max()))
        hia.extend(np.clip(binary[7:], 0, 1).tolist())
        for t in range(7, n):
            row = dict(sequence[t][0], inside=float(inside[t]),
                       unmodified=float(saved["base"][i, t, lane]),
                       mean_unseen=sum(stream["y"][:8])/8)
            ensure(set(row) == set(METHODS), "forecast columns")
            for key, value in row.items():
                forecasts[key].append(max(0., min(1., value)))
        offset += n
    ensure(native.calls == native.rows == offset == total and native.macs == d*total,
           "HIA proposal coverage")
    for key in METHODS:
        err = equal(forecasts[key], saved[key], 1.e-10, "forecast " + key)
        errors["forecasts"] = max(errors["forecasts"], err)
    equal(meta["paired_max"], max(abs(np.asarray(forecasts["inside"])-forecasts["outside"])),
          1.e-10, "clipped inside/outside control")
    scores = score(panel, forecasts, "inside")
    errors["score_checks"] = check_scores(scores, meta, panel, stem)
    del scores["workflow_losses"]
    native_scores = score(panel, dict(forecasts, inside=hia), "inside")
    ensure(cuts == total, "incomplete suffix test")
    return dict(size=size, clipped_outside_max=meta["paired_max"], parent=meta["parent"], pin=meta["pin"], verified_arrays=len(saved),
                replacement_rows=total, coefficients_per_row=d+1, native_verified_q48_rows=native.rows,
                native_products=native.macs, native_seconds_with_oracle=duration,
                writer_suffix_perturbations=cuts, equal_lane_prefixes=duplicate,
                equal_prefix_different_next=divergent, max_abs_errors=dict(errors),
                reconstruction=dict(counter), scores=scores,
                native_inside=dict(loss=native_scores["methods"]["inside"]["repository_mean"],
                                   pooled=native_scores["methods"]["inside"]["pooled"],
                                   wins={k: native_scores["methods"][k]["inside_wins"]
                                         for k in REQUIRED},
                                   checks=native_scores["checks"],
                                   meets_numeric_gate=native_scores["meets_numeric_gate"]))


def verify_gate(gate, result, panel, panel_hash):
    size = result["size"]
    scores = result["scores"]
    n = len(scores["repository_losses"])
    card = gate["replicates"][size]
    passed = scores["meets_numeric_gate"]
    ensure(gate["panel"] == panel_hash and gate["primary_size"] == "0.1B" and
           gate["deployed"] is False and card["size"] == size and
           card["eligible_research_candidate"] is passed and card["n_repos"] == n
           and card["events"] == scores["n"] and card["streams"] == len(panel)
           and set(card["evaluation"]) == set(REQUIRED), "gate metadata")
    if size == gate["primary_size"]:
        ensure(gate["decision"] is passed, "primary decision")
    equal(card["outside_max"], result["clipped_outside_max"], 1.e-10, "gate outside")
    for name, stats in scores["methods"].items():
        equal(card["primary"][name], stats["repository_mean"], 1.e-10, "primary loss")
        equal(card["pooled"][name], stats["pooled"], 1.e-10, "pooled loss")
        if name in REQUIRED:
            logged = card["evaluation"][name]
            equal(logged["mean_difference"], stats["inside_minus"], 1.e-10, "gate difference")
            equal(logged["largest_omission"], max(stats["leave_one_out"]), 1.e-10,
                  "leave-one-repository-out")
            ok = n >= 6 and all(scores["checks"][name].values())
            ensure(logged["accepted"] is ok and logged["wins"] == stats["inside_wins"]
                   and logged["losses"] == stats["inside_losses"], "gate check")
    result["verified_gate"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("panel", "replays", "pins"):
        parser.add_argument(name, type=Path)
    parser.add_argument("sizes", nargs="+", choices=tuple(WIDTH))
    parser.add_argument("--runs", type=Path, help="reselect from local minimized page records")
    a = parser.parse_args()
    panel_bytes = a.panel.read_bytes()
    panel = json.loads(panel_bytes)
    validate(panel)
    pins = {r["size"]: r for r in map(json.loads, a.pins.read_text().splitlines())}
    gate = json.loads(a.panel.with_name("gate.json").read_bytes())
    freeze = "983373ab0a9351fc70d33f41c4e973d5110bbfdb"
    ensure(gate["freeze"] == freeze, "gate freeze")
    manifest = dict(freeze=freeze, panel_sha256=sha256(panel_bytes).hexdigest(), workflows=len(panel),
                    events=sum(len(s["y"]) for s in panel), encoder_cuts=input_prefix_test(panel),
                    scope="Independent online rows on saved hidden states. No stem forward rerun.")
    if a.runs:
        raw_bytes = a.runs.read_bytes()
        raw = json.loads(raw_bytes)
        manifest["selection"] = selection(raw, panel)
        manifest["runs_sha256"] = sha256(raw_bytes).hexdigest()
        collection = json.loads(a.panel.with_name("collection.json").read_bytes())
        ensure(collection["freeze"] == freeze and set(collection["pages"]) == set(REPOS),
               "collection identity")
        for repo in REPOS:
            lengths = [len(page) for page in raw[repo]]
            expected = [dict(page=i+1, received=x) for i, x in enumerate(lengths)]
            ensure(collection["pages"][repo] == expected and all(x == 100 for x in lengths[:-1])
                   and (len(lengths) == 8 or not lengths or lengths[-1] < 100), "page counts")
    with tempfile.TemporaryDirectory(prefix="hia-online-") as tmp:
        native = NativeAffine(tmp)
        manifest["hia"] = native.report
        print(json.dumps(manifest, allow_nan=False), flush=True)
        for size in a.sizes:
            result = run(panel, a.replays, size, manifest["panel_sha256"], pins[size], native)
            verify_gate(gate, result, panel, manifest["panel_sha256"])
            print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
