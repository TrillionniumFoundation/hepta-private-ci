"""No training. Exhaustive prefix, sensitivity, intervention and retrospective replay checks."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path

import numpy as np

import mode4 as m
import trace804 as bench
from hia_theta import Q, _native_lerp

PROTOCOL = "aadc0efc4302162a9c34ff4e41d4c89a63360626193e39d834e70d0dd66bbb3b"
require = bench.require


def exact(bits):
    # Independent rational conditional probabilities, no matrix multiplication.
    weights, success = [], []
    for prior, low, high, equil in m.MODES:
        p = Fraction(equil,1000)
        mass = Fraction(prior,1000)
        for s in bits:
            calm = (1-p)*Fraction(1000-low if s else low,1000)
            burst = p*Fraction(1000-high if s else high,1000)
            mass *= calm + burst
            p = Fraction(equil,4000) + 3*burst/(4*(calm+burst))
        weights.append(mass)
        success.append(mass * (1 - (low+(high-low)*p)/1000))
    return float(sum(success) / sum(weights))


def legacy_quantized(words):
    # The old profile rounds the posterior, equilibrium pull and transition separately.
    # Lerp(2, observation, 3Q/4) = floor((2+3*observation)/4).
    lerp = _native_lerp()
    rounded = lambda p: math.floor(Q*p+.5)
    out, calls = [], 0
    for bits in words:
        weights = [p/1000 for p, _, _, _ in m.MODES]
        hidden = [rounded(3/8+x/16000) for _, _, _, x in m.MODES]
        for s in bits:
            rates = []
            for j, (_, low, high, equilibrium) in enumerate(m.MODES):
                p = 16*hidden[j]/Q-6
                lo, hi = low/1000, high/1000
                joint = p*(1-hi if s else hi)
                prob = joint + (1-p)*(1-lo if s else lo)
                weights[j] *= prob
                posterior = rounded(3/8+(joint/prob)/16)
                increment = lerp(2, posterior, 3*Q//4)
                calls += 1
                require(increment == (3*posterior + 2)//4, "HIA Q24 mismatch")
                hidden[j] = rounded((3/8+equilibrium/16000)/4) + increment
                p_next = 16*hidden[j]/Q-6
                require(0 <= p_next <= 1, "Q24 feature range")
                rates.append(lo+(hi-lo)*p_next)
            total = sum(weights)
            weights = [w/total for w in weights]
        out.append(1 - sum(a*b for a,b in zip(weights,rates)))
    return np.asarray(out, dtype="<f4"), calls


def flags(pred, c):
    return np.array([bench.alarm(float(p), c) for p in pred.flatten()]).reshape(pred.shape)


def roots(net):
    # Evidence coordinate t=0 for failure, t=1 for success. Only the last input is soft.
    result = {}
    for cost, threshold in ((1, .5), (5, 5/6)):
        crossings = []
        for word, state in enumerate(net.tree(7)):
            left, right = net.transition @ state
            n0, n1 = [(net.success - threshold) @ h for h in (left,right)]
            if n0*n1 >= 0:
                continue
            t = n0/(n0-n1)
            eps = min(t,1-t,1.e-3)/4
            score = lambda v: float(net.success @ m.simplex((1-v)*left+v*right))
            require(0 < t < 1 and abs(score(t)-threshold)<1e-12, "critical point")
            require(bench.alarm(score(t-eps),cost)!=bench.alarm(score(t+eps),cost), "root sides")
            crossings.append((f"{word:07b}",float(t),score(t-eps),score(t+eps)))
        result[cost] = dict(crossings=len(crossings), first=crossings[:1])
    return result


def interventions(old, net, words):
    require(np.array_equal(old.initial,net.initial) and np.array_equal(old.success,net.success),
            "the readout and initial state must stay fixed")
    changed = int(np.count_nonzero(old.transition != net.transition))
    require(changed == 32, "unexpected weight changes")
    rows = net.tree(8)
    p = rows @ net.success
    rational = np.array([exact(x) for x in words])
    exact_error = np.max(abs(p-rational))
    require(exact_error < 1e-12, "rational law mismatch")
    permutation = np.array([7,4,1,5,2,0,6,3])
    perm = m.Projective(net.initial[permutation],
                        net.transition[:,permutation,:][:,:,permutation], net.success[permutation])
    perm_error = np.max(abs(p-perm.tree(8)@perm.success))
    require(perm_error < 1e-12, "coordinate permutation")
    try:
        m.Projective(net.initial, np.zeros_like(net.transition), net.success).forward([0])
    except ValueError as exc:
        require(str(exc) == "undefined posterior mass", "unexpected rejection")
    else:
        raise AssertionError("erased state must not issue forecasts")
    variants = {"reset_hidden":old,"edited":net,"no_recovery":m.compile_law(1.)}
    for j in range(4):
        trans = net.transition.copy()
        trans[:,2*j:2*j+2,:] = 0
        variants["mask_"+str(j)] = m.Projective(net.initial, trans, net.success)
    columns = {k:h.tree(8) @ h.success for k,h in variants.items()}
    require(np.max(abs(p-np.array([net.forward(bits) for bits in words])))<1e-12,"stream mismatch")
    deltas = {k: {"max_abs":float(np.max(abs(y-p))),
                  "changed_prefixes_gt_1e_12":int(np.count_nonzero(abs(y-p)>1e-12)),
                  "decision_changes":[int(np.count_nonzero(flags(p,c)!=flags(y,c))) for c in (1,5)]}
              for k,y in columns.items() if k != "edited"}
    return columns, dict(changed_hidden_entries=changed, changed_readout_entries=0,
                         simplex_max_abs=float(abs(rows.sum(axis=1)-1).max()),
                         rational_max_abs=float(exact_error), whole_layer_erasure_rejected=True,
                         permutation_max_abs=float(perm_error), arms=deltas)


def perturbed(pred):
    stats = []
    for lag in range(8):
        before = pred
        after = pred[np.arange(256) ^ (1<<lag)]
        stats.append(dict(lag=lag,mean_abs=float(abs(before-after).mean()),
                          max_abs=float(abs(before-after).max()),
                          flipped=[int(np.count_nonzero(flags(before,c)!=flags(after,c))) for c in (1,5)]))
    return stats


def longer(net):
    # Each column shares the same 8-bit suffix. Compare all 256 possible earlier histories.
    p = (net.tree(16)@net.success).reshape(256,256)
    gap = np.ptp(p,axis=0)
    j = int(np.argmax(gap))
    row_min, row_max = int(p[:,j].argmin()), int(p[:,j].argmax())
    return dict(count=p.size, max_span=float(gap[j]), common_suffix=f"{j:08b}",
                low=[f"{row_min:08b}",float(p[row_min,j])],
                high=[f"{row_max:08b}",float(p[row_max,j])],
                conflict_suffixes=[int(np.count_nonzero(flags(p,c).any(axis=0)
                                                       != flags(p,c).all(axis=0))) for c in (1,5)])


def history(panel, net, columns):
    repos = []
    for row in panel:
        if not row["targets"]:
            continue
        records = row["history"] + row["targets"]
        state = net.initial
        events = []
        pending = {}
        timeline = [(rec["updated_at"],1,rec["id"],rec) for rec in records]
        timeline.extend((rec["created_at"],0,rec["id"],rec) for rec in row["targets"])
        for _, kind, idx, rec in sorted(timeline):
            if kind:
                bits = bench.label(rec)
                state = m.simplex(net.transition[bits] @ state)
                events.append(bits)
            else:
                require(len(events) >= 8, "history support")
                prefix = sum(s<<j for j,s in enumerate(reversed(events[-8:])))
                scores = {k:float(v[prefix]) for k,v in columns.items()}
                scores["continuous"] = float(net.success @ state)
                require(abs(scores["edited"]-net.forward(events[-8:])) < 1e-12, "replay mismatch")
                pending[idx] = scores
        repos.append([(pending[t["id"]],bench.label(t)) for t in row["targets"]])
    flat = [r for repo in repos for r in repo]
    require(len(repos)==37 and len(flat)==804, "panel coverage")
    macro = {k:[bench.avg((pred[k]-y)**2 for pred,y in repo) for repo in repos] for k in flat[0][0]}
    metrics = {}
    for k, losses in macro.items():
        delta = np.subtract(losses,macro["lookup"])
        leave = (delta.sum()-delta)/(len(delta)-1)
        metrics[k] = dict(brier_macro=bench.avg(losses),
                          nll_micro=bench.avg(bench.nll(pred[k],y) for pred,y in flat),
                          vs_lookup_leave_one_range=[float(leave.min()),float(leave.max())],
                          repos_better_vs_lookup=int((delta < 0).sum()))
        for c in (1,5):
            metrics[k]["cost"+str(c)] = {
                "FP":sum(y and bench.alarm(p[k],c) for p,y in flat),
                "FN":sum(not y and not bench.alarm(p[k],c) for p,y in flat),
                "new_FN_vs_lookup":sum(not y and not bench.alarm(p[k],c) and bench.alarm(p["lookup"],c)
                                       for p,y in flat)}
    return metrics


def run(root):
    bench.pinned(m.HERE/"MODE4_PROTOCOL_ZH.md", PROTOCOL)
    old, net = m.load_weights()
    words = [[int(x) for x in f"{i:08b}"] for i in range(256)]
    scores, evidence = interventions(old,net,words)
    quantized, calls = legacy_quantized(words)
    # Reference files enter after the complete recurrent prefix predictions.
    reference = np.asarray(bench.controls(root)["four"],dtype="<f4")
    require(quantized.tobytes() == reference.tobytes(), "archived probability mismatch")
    scores.update(lookup=reference, q24_hia=quantized)
    metrics = history(json.loads(bench.pinned(root/"INPUT.json",bench.PANEL)),net,scores)
    require(abs(metrics["lookup"]["brier_macro"]-.0363524)<5.1e-8, "baseline mismatch")
    return dict(scope="retrospective only", cost_order=[1,5], protocol=PROTOCOL,
                sources={p.name:bench.digest(p.read_bytes()) for p in
                         (Path(__file__),Path(m.__file__),Path(bench.__file__),m.WEIGHTS,m.HERE/"hia_theta.py")},
                input_sha256=bench.PANEL, grid_sha256=bench.GRID,
                interventions=evidence, soft_last_event_roots=roots(net),
                directed_flips=perturbed(scores["edited"]), length_16=longer(net),
                hia_calls=calls, q24_hia_bitwise_matching_fp32=256,
                f64_lookup_error=float(abs(scores["edited"]-reference).max()),
                f64_lookup_decision_differences=[int(np.count_nonzero(flags(scores["edited"],c)
                                                                     !=flags(reference,c))) for c in (1,5)],
                metrics=metrics)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(run(parser.parse_args().root), indent=2, sort_keys=True, allow_nan=False))
