"""Review fixed content-readout artifacts by exact counting; no solving, grading or model calls."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
import importlib.util
import json
import lzma
import sys

A = "ABCD"
MODES = ("whole", "factorized", "shared")
PINS = {
    "dataset.json": "f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1",
    "semantic_circuit/slots.py": "53295b1c5c9d7b64e35b02f43106a77f603bb5d34372cea674369acdd6dd3591",
    "matched_head/content.py": "30722278ef59485f3b02a32fd6ed63fee38841c8c007c4834f9595f415b1b5a2",
    "matched_head/CONTENT_RESULT.json.xz": "2b37c3698e45c2944b94100570b05f5416083fd6308c563a26324d3175c2cfb7",
    "observed_action_stream/ID_JOIN_RESULT.json.xz": "d700443862d06e3f3de537806b428239450bf0f7588b62a5bc71ba0657e9d68e",
    "observed_action_stream/LAST_RESULT.json.xz": "7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5",
}


def need(ok, name):
    if not ok:
        raise ValueError(name)


def seal(x):
    return sha256(json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                             allow_nan=False).encode()).hexdigest()


def load(root, data):
    inputs = {}
    for name, pin in PINS.items():
        path = data if name == "dataset.json" else root / name
        b = path.read_bytes()
        need(sha256(b).hexdigest() == pin, name)
        if name.endswith(".xz"):
            inputs[name] = json.loads(lzma.decompress(b))
        elif name.endswith(".json"):
            inputs[name] = json.loads(b)
    src = root / "semantic_circuit/slots.py"
    spec = importlib.util.spec_from_file_location("pinned_slots", src)
    slots = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(slots)
    splits = inputs["dataset.json"]["splits"]
    dataset = splits["router_fit"] + splits["router_select"]
    ids = [r["episode"]["episode_id"] for r in dataset]
    obs = [r["original_encoding_cost"]["observation"] for r in dataset]
    need(len(ids) == len(set(ids)) == 16 and len(splits["router_fit"]) == 8, "unique cuts")
    need(all(seal(o) == r["observation_digest"] for r, o in zip(dataset, obs, strict=True)), "states")
    old = inputs["observed_action_stream/ID_JOIN_RESULT.json.xz"]["arms"]["proposal"]["training_rows"]
    ex = inputs["observed_action_stream/LAST_RESULT.json.xz"]["extended"]
    need([r["task"] for r in old] == ids[:8] == [r["task"] for r in ex], "join labels")
    for i, (p, z) in enumerate(zip(old, ex, strict=True)):
        need(p["state"] == seal(obs[i]) and p["admitted"] == p["teacher_proposal"], "proposal")
        need(z["probes"][-1] and all(z["probes"][-1]), "positive")
        need(z["steps"][2 * (len(z["probes"]) - 1)] == z["observed_positive"], "positive action")
    labels = {"proposal": [r["admitted"] for r in old],
              "observed_positive": [r["observed_positive"] for r in ex]}
    result = inputs["matched_head/CONTENT_RESULT.json.xz"]
    need(seal(result["predictions"]) == result["sealed"], "frozen results")
    return slots, ids, obs, labels, result["predictions"]


def design(slots, obs, mode):
    grammar = slots.Circuit(mode)
    vocab = {}
    occurrences = Counter()
    rows = []
    for i, item in enumerate(obs):
        contract = item["contract"]
        pairs = [grammar.entries(contract, item["actions"][a]["replacement"]) for a in A]
        roles = [j for j, _ in pairs[0]]
        need(all([j for j, _ in r] == roles for r in pairs), "role alignment")
        values = [[z for _, z in r] for r in pairs]
        levels = [set(col) for col in zip(*values, strict=True)]
        need(Counter(map(tuple, values)) == Counter(product(*levels)), "Cartesian product")
        for j, zs in zip(roles, levels, strict=True):
            need(len(zs) in (2, 4), "category size")
            if i < 8:
                occurrences[j] += 1
                vocab.setdefault(j, zs)
            if j in vocab:
                need(vocab[j] == zs, "stable key vocabulary")
        rows.append([Counter(r) for r in pairs])
    keys = sorted([(j, z) for j, zs in vocab.items() for z in zs], key=repr)
    need(len(keys) == (24, 22, 20)[MODES.index(mode)], "fit vocab")
    return keys, vocab, occurrences, rows


def audit_moments(keys, vocab, count, rows, labels, stored):
    # 4 times unregularized Gram, by all six within-example contrasts.
    terms = []
    for phi in rows[:8]:
        differences = [[phi[a][t] - phi[b][t] for t in keys]
                       for a, b in combinations(range(4), 2)]
        terms.append([[sum(d[i] * d[h] for d in differences) for h in range(len(keys))]
                      for i in range(len(keys))])
    gram = [[sum(s[i][h] for s in terms) for h in range(len(keys))] for i in range(len(keys))]
    for i, (j, z) in enumerate(keys):
        c = len(vocab[j])
        for h, (l, v) in enumerate(keys):
            expect = 16 * count[j] * (F(int(z == v), c) - F(1, c*c)) if j == l else 0
            need(gram[i][h] == expect, "all centered Gram blocks")
    weights, rhs = {}, {}
    for name, actions in labels.items():
        hits = Counter()
        right = [0] * len(keys)
        for phi, action in zip(rows[:8], actions, strict=True):
            chosen = A.index(action)
            hits.update(phi[chosen])
            for a, b in combinations(range(4), 2):
                t = int(a == chosen) - int(b == chosen)
                for i, key in enumerate(keys):
                    right[i] += t * (phi[a][key] - phi[b][key])
        w = [F(value) for _, value in stored[name]["coefficients"]]
        need([r[0] for r in stored[name]["coefficients"]] == list(map(repr, keys)), "ordered keys")
        need(len(w) == stored[name]["basis"] == len(keys), "basis")
        for i, (j, z) in enumerate(keys):
            c = len(vocab[j])
            need(right[i] == 4 * (hits[(j, z)] - F(count[j], c)), "RHS by counts")
            need(4 * (2 + F(4 * count[j], c)) * w[i] == right[i], "closed form")
            need(8*w[i] + sum(a*b for a,b in zip(gram[i], w, strict=True)) == right[i],
                 "pairwise exact normal equations")
        weights[name], rhs[name] = dict(zip(keys, w, strict=True)), right
    # Aggregate changed labels as whole four-way decisions. No independent slot edits.
    dr = [0] * len(keys)
    for phi, old, new in zip(rows[:8], labels["proposal"], labels["observed_positive"], strict=True):
        for i, key in enumerate(keys):
            dr[i] += 4 * (phi[A.index(new)][key] - phi[A.index(old)][key])
    need(all(a + d == b for a, d, b in zip(rhs["proposal"], dr, rhs["observed_positive"],
                                           strict=True)), "label-only RHS change")
    return weights, {"ordered_keys": list(map(repr, keys)), "occurrences_by_key": [count[j] for j,_ in keys],
                     "gram4_sha256": seal(gram), "row_gram4_sha256": list(map(seal, terms)),
                     "rhs4": rhs, "change4": dr, "rhs_changed_coordinates": sum(v != 0 for v in dr),
                     "verified_gram_entries": len(keys)**2, "verified_coefficient_entries": 2*len(keys)}


def argmax(v):
    best = [j for j, x in enumerate(v) if x == max(v)]
    return A[best[0]] if len(best) == 1 else None


def sensitivity(ids, rows, vocab, count, w, labels, recorded):
    edits = []
    for i, (phi, old) in enumerate(zip(rows[:8], labels, strict=True)):
        for a in A:
            if a == old:
                continue
            delta = {(j,z): F(phi[A.index(a)][j,z] - phi[A.index(old)][j,z]) /
                     (2 + F(4 * count[j], len(vocab[j]))) for j,z in w}
            edits.append((i, a, delta))
    need(len(edits) == 24, "single replacements")
    def dot(v, wt):
        return sum((n * wt.get(key, F()) for key, n in v.items()), F())
    details = []
    for idx, (phi, orig, s) in enumerate(zip(rows[8:], recorded["picks"], recorded["scores"], strict=True)):
        # Verify signed gaps against recorded scores and use these as anchors.
        scores = list(map(F, s))
        need([dot(fr, w) for fr in phi] == scores and argmax(scores) == orig, "recorded anchors")
        moves = []
        for i, a, delta in edits:
            offsets = [dot(fr, delta) for fr in phi]
            moves.append((i, a, offsets, argmax([p+d for p,d in zip(scores, offsets, strict=True)])))
        histogram = Counter(v or "-" for _,_,_,v in moves)
        out = {"task": ids[8+idx], "original": orig, "single_hist": dict(histogram),
               "single_unchanged": histogram[orig or "-"],
               "single_choices": "".join(v or "-" for _,_,_,v in moves)}
        if orig is not None:
            o = A.index(orig)
            rivals = []
            for h, rival in enumerate(A):
                if o == h:
                    continue
                gap = scores[o] - scores[h]
                damages = []
                for i in range(8):
                    val, a = max((d[h]-d[o], a) for j,a,d,_ in moves if j == i)
                    if val > 0:
                        damages.append((val, i, a))
                damages.sort(reverse=True)
                cert = [gap]
                for val, i, a in damages:
                    cert.append(cert[-1] - val)
                cert += [cert[-1]] * (9 - len(cert))
                first = next((j for j,x in enumerate(cert) if x <= 0), None)
                witness = [] if first is None else [[ids[i], a, str(val)] for val,i,a in damages[:first]]
                rivals.append({"rival":rival, "worst_gaps_up_to_0_to_8": list(map(str, cert)),
                               "first_nonpositive": first, "witness": witness})
            cut = min((r["first_nonpositive"] for r in rivals if r["first_nonpositive"] is not None),
                      default=None)
            need((cut == 1) == (out["single_unchanged"] < 24), "single sensitivity check")
            out.update({"earliest_loss_of_unique_winner":cut, "rivals":rivals})
        details.append(out)
    changed = [[int(v != row["original"]) for v in (None if c == "-" else c for c in row["single_choices"])]
               for row in details]
    return {"tasks":details, "single_id_order":[[ids[i], a] for i,a,_ in edits],
            "changes_among_8_per_edit":[sum(x) for x in zip(*changed, strict=True)],
            "stable_over_all_single_edits":sum(r["single_unchanged"] == 24 for r in details),
            "original_strict":sum(r["original"] is not None for r in details),
            "strict_stable_over_all_single_edits":sum(r["original"] is not None and r["single_unchanged"] == 24
                                                       for r in details)}


def main(root, data):
    slots, ids, obs, labels, saved = load(root, data)
    reviews = {}
    for mode in MODES:
        keys, vocab, count, rows = design(slots, obs, mode)
        records = {name:saved[name+"_"+mode] for name in labels}
        weights, cert = audit_moments(keys, vocab, count, rows, labels, records)
        cert["arms"] = {name:sensitivity(ids, rows, vocab, count, weights[name], acts, records[name])
                        for name,acts in labels.items()}
        reviews[mode] = cert
    return {"schema":"hepta.content-counter-proof.v1", "pins":PINS, "actions":A, "lambda":2,
            "source_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
            "ids":ids, "labels":labels,
            "changed_fit_ids":[rid for rid,a,b in zip(ids[:8], *labels.values(), strict=True) if a != b],
            "review":reviews, "historical_tasks":16, "new_labels":0, "new_tasks":0, "solver_calls":0,
            "grade_calls":0, "native_calls":0, "encoder_calls":0, "single_switch_cases_per_arm":24,
            "counterfactual_score_offsets":6*24*8*4, "saved_scores_exactly_verified":6*8*4}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False, sort_keys=True, indent=2))
