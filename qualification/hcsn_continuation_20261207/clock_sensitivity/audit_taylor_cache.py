"""Check every cached development feature and measure paired primary cost."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from positive_taylor import forward
from probe_mesh import promoted_model
from study_profiles import ARMS, HERE, KEYS, PRIOR, encode, one_thread, sha, write
from robust_head import CONDITIONS


def audit(source, previous, out, method="taylor"):
    integrate, profile = forward, "taylor64"
    if method == "paired":
        from positive_paired import forward as integrate
        profile = "paired64"
    elif method == "cubic":
        from positive_cubic import forward as integrate
        profile = "cubic64"
    one_thread()
    for root, seal_name in ((source, "SEAL.json"), (previous, "SEAL.json")):
        expected = json.loads((root / seal_name).read_text())
        expected = expected.get("sha256", expected)
        for name, digest in expected.items():
            if name == "protocol_sha256":
                continue
            if sha(root/name) != digest:
                raise ValueError("changed completed development artifact: " + name)
    old = np.load(source / "fit_arrays.npz", allow_pickle=False)
    reference = np.load(previous / "features.npz", allow_pickle=False)
    seed = json.loads((source / "FIT.json").read_text())["hidden_seed"]
    frozen = np.load(PRIOR / "robustness_results/candidates.npz", allow_pickle=False)
    params = {k: frozen[f"{seed}__hidden__{k}"].astype(float) for k in KEYS}
    tables = np.load(HERE.parent / "frozen_tables.npz", allow_pickle=False)
    manifest = json.loads((HERE.parent / "TABLES.json").read_text())
    out.mkdir(parents=True, exist_ok=False)
    write(out / "PROTOCOL.json", {"source_sha256": {p.name: sha(p) for p in (
        Path(__file__), HERE/"positive_taylor.py", HERE/"positive_cubic.py", HERE/"positive_paired.py")},
        "original_feature_seal": sha(previous/"SEAL.json"), "model_seed": seed,
        "feature_comparisons": 108, "paired_primary_repeats": 3,
        "candidate_fit_performed": False, "confirmation_accessed": False,
        "profile": profile, "purpose": "exact cached feature replay and balanced AB/BA cost",
        "source_change": "require bitwise equality to the declared completed candidate"})
    rows, costs = [], []
    for arm in ARMS:
        for split in ("train", "validation"):
            for ci, condition in enumerate(CONDITIONS):
                x = old[f"{split}__{condition}__x"].astype(float)
                dt = .0125 if condition == "half_step" else .00625 if condition == "quarter_step" else .025
                model = promoted_model(arm, dt, tables, manifest)
                start = time.perf_counter(); result = integrate(model, params, x); elapsed = time.perf_counter()-start
                exact = np.array_equal(result["features"], reference[f"{arm}__{split}"][ci])
                if not exact:
                    raise AssertionError("candidate feature bytes differ from the declared cache")
                rows.append({"arm": arm, "split": split, "condition": condition, "encoder_seconds": elapsed,
                             "bitwise_equal": exact, "feature_scalars": result["features"].size})
                if arm != "hcsn":
                    continue
                for repeat in range(3):
                    order = (profile, "legacy64_x2") if (ci+repeat+(split=="validation")) % 2 else ("legacy64_x2", profile)
                    for measured in order:
                        if measured == profile:
                            model = promoted_model(arm, dt, tables, manifest)
                            start = time.perf_counter(); value = integrate(model, params, x)["features"]; seconds = time.perf_counter()-start
                            target = reference[f"{arm}__{split}"][ci]
                        else:
                            value, record = encode(measured, arm, dt, params, x, tables, manifest)
                            seconds = record["encoder_seconds"]
                            target = old[f"{measured}__{arm}__{split}"][ci]
                        if not np.array_equal(value, target):
                            raise AssertionError("paired cost run did not repeat the same numerical work")
                        costs.append({"split": split, "condition": condition, "repeat": repeat,
                                      "order": order, "profile": measured, "seconds": seconds})
        print(f"verified cached {profile} features for {arm}", flush=True)
    times = {p: sum(r["seconds"] for r in costs if r["profile"] == p) for p in (profile, "legacy64_x2")}
    write(out / "AUDIT.json", {"rows": rows, "paired_costs": costs, "summed_seconds": times,
                                "paired_cost_ratio": times[profile]/times["legacy64_x2"],
                                "feature_scalars_compared": sum(r["feature_scalars"] for r in rows),
                                "all_features_bitwise_equal": True, "new_fits": 0})
    write(out / "MANIFEST.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--method", choices=("taylor", "cubic", "paired"), default="taylor")
    args = parser.parse_args()
    audit(args.source, args.previous, args.output, args.method)
