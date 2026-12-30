"""Supplementary empirical oracle bounds. No per-example data or calls to the model."""
from hashlib import sha256
from pathlib import Path
import json
import numpy as np

HERE = Path(__file__).resolve().parent


def capacities(visual, audio):
    v, a = (np.array(w, dtype=np.int64) for w in (visual, audio))
    if (v.ndim != 2 or a.ndim != 2 or v.shape[0] != a.shape[0]
            or min(v.min(), a.min()) < 0):
        raise ValueError("classes or counts")
    # For observation i,j, H[t] counts true (t,t) and C counts any true conflict.
    g = v[:, :, None]*a[:, None, :]
    h = g.sum(0)
    c = v.sum(0)[:,None]*a.sum(0)[None,:] - h
    return h, c, g.max(0)


def knapsack(c, m, limits):
    """Each observation is either always accepted or always rejected. No randomization."""
    dp = np.zeros(max(limits)+1, dtype="i8")
    for cost, reward in zip(c.ravel(), m.ravel(), strict=True):
        if reward <= 0 or cost >= len(dp):
            continue
        if cost == 0:
            dp += reward
        else:
            dp[cost:] = np.maximum(dp[cost:], dp[:-cost]+reward)
    return [int(dp[b]) for b in limits]


def bound(visual, audio):
    h, c, m = capacities(visual, audio)
    n = int(c.sum())
    limits = sorted(set([0,1,10,100,1000,n//1000,n//100,n//20,n//10]))
    useful = m > 0
    return dict(same=int(h.sum()), conflict=n, active_states=int(((h+c)>0).sum()),
                states_with_some_correct=int(useful.sum()),
                states_with_some_correct_and_no_conflict=int((useful & (c == 0)).sum()),
                zero_conflict_and_zero_wrong_max_correct=int(m[(c == 0) & (m == h)].sum()),
                smallest_conflict_cost_for_positive_correct=int(c[useful].min()) if useful.any() else None,
                unconstrained_max_correct=int(m.sum()),
                budget_and_max_correct=list(zip(limits,knapsack(c,m,limits),strict=True)))


def evaluate():
    vraw = (HERE/"morph_usps_results.json").read_bytes()
    araw = (HERE/"duet_results.json").read_bytes()
    vs = json.loads(vraw)
    au = json.loads(araw)
    if vs["seal"] != au["image_seal"] or not au["synthetic_pairing"]:
        raise ValueError("different pairing")
    cases = {}
    for key, image, sound in [
        ("both","scan_theta.full","edited"),
        ("cautious","cautious","edited"),
        ("extra","cautious","consistent"),
        ("static","static.full","plain_dp_static")]:
        v = vs["arms"][image]["true_by_pred_then_reject"]
        a = au["audio"][sound]["true_by_pred_then_reject"]
        h,c,_ = capacities(v,a)
        route = au["routes"][key]
        if (h[:10,:10].trace() != route["same"]["released"]
                or c[:10,:10].trace() != route["conflict"]["false_release"]):
            raise ArithmeticError("observed agreement counts")
        cases[key] = bound(v,a)
    return dict(vision_sha256=sha256(vraw).hexdigest(),duet_sha256=sha256(araw).hexdigest(), cases=cases)


if __name__ == "__main__":
    print(json.dumps(evaluate(), sort_keys=True, indent=2, allow_nan=False))
