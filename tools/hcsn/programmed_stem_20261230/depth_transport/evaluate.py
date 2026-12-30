"""Frozen-field validation. Shared dense, overlay, pure NumPy and original controls."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import batch as api
from physical import COMMIT, ROOT, HERE, build, forward, source, require, digest, old
from tier_check.audit import read_validation, drive, MODEL, by_length
from tier_check.zero_gate import protect


def fingerprint():
    return {f:digest((HERE/f).read_bytes()) for f in (
        "batch.py", "physical.py", "evaluate.py", "BATCH.json", "PROTOCOL_ZH.md", "PARAMETERS.json")}


def dense_test(repo, preset, raw):
    x, ids = old.reference.pack(raw)
    with TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        prog, store = source.sources(repo, folder)
        path = folder/preset
        cfg, task, basis, model = build(prog, store, preset, path)
        results, inspect = forward(store, cfg, path, x, ids, task, basis)
        # Independent check on four sentences. Only the unmodified, shared weights are read.
        group = [0, 127, 358, 699]
        xx, ii = old.reference.pack([raw[i] for i in group])
        checked, _ = old.reference.forward(store, cfg, path, xx, ii)
        pooled = old.reference.scores(checked, ii)
        difference = float(abs(pooled-old.reference.scores(results[0], ids)[group]).max())
        require(difference < 1.e-4, "independent readback")
    return results, ids, model, inspect, difference


def packed_index(ids, inverse):
    # Input projection computations sort by decreasing length. Physical rows are
    # in original sample order within each frame. Build the exact inverse.
    output, start = [], 0
    for active in ids:
        output.append(start+inverse[active])
        start += len(active)
    idx = np.concatenate(output)
    require(np.array_equal(np.sort(idx), np.arange(start)), "packing")
    return idx


def report(pred, labels, old_choice, pivot):
    o = {}
    for h, name in enumerate(("parent","both")):
        row, baseline = pred[h], old_choice[h]
        entered = (row==labels) & (baseline!=labels)
        lost = (row!=labels) & (baseline==labels)
        o[name] = dict(correct=int(sum(row==labels)), new_correct=int(entered.sum()),
                       regressed=int(lost.sum()), abstain=int(sum(row==-1)),
                       unchanged_vs_old=int((row==baseline).sum()),
                       same_as_smoke_prefix=digest(row.tobytes())==pivot[name]["predictions"],
                       digest=digest(row.tobytes()),
                       by_class=np.bincount(labels[row==labels], minlength=7).tolist())
    return o


def compare(repo, folder, tier):
    source_ids = fingerprint()
    rows = read_validation(folder)
    raw = [drive(text, MODEL) for text, _ in rows]
    labels = np.asarray([label for _, label in rows])
    check_api = json.loads((HERE/"BATCH.json").read_bytes())["development"][tier]
    old_result = json.loads((ROOT/"tier_circuit"/(tier.upper()+".json")).read_bytes())
    pivot = json.loads((ROOT/"tier_circuit/SMOKE.json").read_bytes())["grades"]["compact_same"]
    dense, ids, meta, trace, rerun = dense_test(repo, tier, raw)
    q, counts, inverse = api._pack(raw)
    restore = packed_index(ids, inverse)
    values = {"shared": dense[0], "task_only": dense[1]}
    scores, hia, profile = {}, {}, {}
    for arm in values:
        scores[arm], hia[arm] = by_length(values[arm], ids)
    for arm in api.P["controls"]:
        log = []
        projected = api._project(q, counts, tier, arm, log)
        values[arm] = projected[restore]
        scores[arm] = api._pool(projected, counts)[inverse]
        profile[arm] = log
        hia[arm] = 0
    require(digest(scores["prefix"].astype("<f8").tobytes())==check_api["api_sha256"], "projected API identity")
    candidates, raw_choices = {}, {}
    for k, array in scores.items():
        raw_choices[k] = old.reference.classify(array, raw)
        candidates[k] = protect(tier, raw, raw_choices[k])
    reference = candidates["original"]
    for j, name in enumerate(("parent","both")):
        require(digest(reference[j].tobytes())==old_result["grades"]["compact_same"][name]["predictions"],
                "original projection differs")
    results = {}
    for arm, p in candidates.items():
        data = report(p, labels, reference, pivot)
        data.update(pool_delta_vs_prefix=float(abs(scores[arm]-scores["prefix"]).max()),
                    token_delta_vs_prefix=float(abs(values[arm]-values["prefix"]).max()),
                    token_delta_vs_original=float(abs(values[arm]-values["original"]).max()),
                    pool_delta_vs_original=float(abs(scores[arm]-scores["original"]).max()),
                    hia_calls=hia[arm], zero_gate_changes=int(np.sum(p!=raw_choices[arm])))
        # Recover individual winner margins only as aggregate statistics.
        stats = np.sort(scores[arm], axis=1)
        margin = stats[:, -1]-stats[:, -2]
        differing = p[0]!=reference[0]
        data["changed_parent_min_gap"] = float(margin[differing].min()) if differing.any() else None
        results[arm] = data
    def wins(a, b):
        return all(results[a][h]["correct"]>results[b][h]["correct"] for h in ("parent","both"))
    def recovered(a):
        return results[a]["parent"]["same_as_smoke_prefix"] and results[a]["both"]["correct"]>=pivot["both"]["correct"]
    tolerance = api.P["numeric"][tier+"_max_token_error"]
    guard = dict(tolerance=tolerance, numerical=results["task_only"]["token_delta_vs_prefix"]<tolerance,
                 projected_migration=recovered("prefix"), task_only_migration=recovered("task_only"),
                 shared_migration=recovered("shared"),
                 both_strict=all(wins("prefix", b) for b in api.P["controls"][1:]),
                 shared_beats_projection=wins("shared","prefix"), scale_benefit_proved=False)
    external = {arm: {h: old_result["grades"][arm][h]["correct"] for h in ("parent","both")}
                for arm in ("static","transformer")}
    return dict(tier=tier, commit=COMMIT, version=api.VERSION, source=source_ids,
                model=meta, forward=trace, auxiliary_batch_max_abs=rerun, grades=results,
                gate=guard, profiles_z_effect_drive=profile, archived_external=external,
                shared_vs_overlay_token=float(abs(values["shared"]-values["task_only"]).max()),
                shared_vs_overlay_pool=float(abs(scores["shared"]-scores["task_only"]).max()),
                labels_used_for_grading_only=True, authority="DENY_ALL", executed=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("tier", choices=tuple(api.P["presets"]))
    p.add_argument("--save", type=Path)
    a = p.parse_args()
    r = compare(a.repo, a.data, a.tier)
    s = json.dumps(r, sort_keys=True, allow_nan=False, indent=2)+"\n"
    if a.save:
        with a.save.open("x") as f:
            f.write(s)
    else:
        require((HERE/(a.tier.upper()+".json")).read_text()==s, "numerical replay")
    print(r["tier"], r["gate"])
