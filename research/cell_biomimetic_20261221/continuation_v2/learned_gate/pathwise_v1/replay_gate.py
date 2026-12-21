"""Read frozen learned-gate artifacts; no producer imports or new fits."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import time

import numpy as np

POLICIES = ("learned_float", "learned_q24", "learned_margin_hold_q24",
            "fixed_centroid", "always_hold", "history2_no_gate", "oracle_gate")
FAMILIES = ("hold_suffix_iid", "hold_suffix_shared", "mixed_iid",
            "mixed_shared", "noise_shift_iid", "noise_shift_shared")
VAR_CODE = 2048*2049/3


def require(ok, message):
    if not bool(ok):
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stored(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def summarize(actions, provenance, n):
    a = actions[:, :n]
    ids = provenance[:, n-1]
    initial = a[:, 0] == 1
    first_survives = np.all(a[:, 1:] != 2, axis=1)
    latest_survives = np.all(a[:, 1:] == 0, axis=1)
    correct = ids == 0
    require(np.array_equal(correct[:, 0], initial & first_survives), "first survival identity")
    require(np.array_equal(correct[:, 1], initial & latest_survives), "latest survival identity")
    require(np.all(~correct[:, 1] | correct[:, 0]), "cue event inclusion")
    empty = ids < 0
    require(np.array_equal(empty[:, 0], empty[:, 1]), "paired empty status")
    first_trace = provenance[:, :n, 0]
    accepted = np.count_nonzero((a == 1) & (first_trace == np.arange(n)[None, :]), axis=1)
    writes = np.count_nonzero(a == 1, axis=1)
    resets = np.count_nonzero(a == 2, axis=1)
    return {"initial": initial, "survival": np.stack([first_survives, latest_survives], axis=1),
            "correct": correct, "empty": empty[:, 0], "accepted": accepted,
            "writes": writes, "resets": resets,
            "microcommands": accepted+2*writes+2*resets+2}


def replay_pair(data, seed, family, n):
    base = data["actions"][:, :, 1]
    masked = data["actions"][:, :, 2]
    require(np.all((masked == base) | (masked == 0)), "mask only changes action to HOLD")
    bs = summarize(base, data["pred_provenance"][:, :, 1], n)
    ms = summarize(masked, data["pred_provenance"][:, :, 2], n)
    require(np.all(~ms["initial"] | bs["initial"]), "initial acquisition subset")
    require(np.all(~bs["survival"] | ms["survival"]), "masked survival superset")
    for key in ("accepted", "writes", "resets", "microcommands"):
        require(np.all(ms[key] <= bs[key]), "per-episode cost monotonicity: "+key)
    row = {"seed_index": seed, "family": family, "horizon_events": n,
           "episodes": len(base), "base_initial_write_count": int(bs["initial"].sum()),
           "masked_initial_write_count": int(ms["initial"].sum()),
           "base_projected_native_microcommands": int(bs["microcommands"].sum()),
           "masked_projected_native_microcommands": int(ms["microcommands"].sum()),
           "actual_native_calls": 0,
           "base_empty_count": int(bs["empty"].sum()),
           "masked_empty_count": int(ms["empty"].sum())}
    for slot, label in enumerate(("first", "latest")):
        saved = ms["initial"] & ms["survival"][:, slot] & ~bs["survival"][:, slot]
        lost = bs["initial"] & ~ms["initial"] & bs["survival"][:, slot]
        diff = ms["correct"][:, slot].astype(np.int8)-bs["correct"][:, slot].astype(np.int8)
        require(np.array_equal(diff, saved.astype(np.int8)-lost.astype(np.int8)), "exact saved-minus-lost identity")
        row[label+"_base_initial_cue_retained"] = int(bs["correct"][:, slot].sum())
        row[label+"_masked_initial_cue_retained"] = int(ms["correct"][:, slot].sum())
        row[label+"_saved_by_later_abstention"] = int(saved.sum())
        row[label+"_lost_by_initial_abstention"] = int(lost.sum())
        if family.startswith("hold_suffix"):
            row[label+"_conditional_payload_expected_nmse_difference"] = float(
                (-2*diff.astype(np.int64)-ms["empty"].astype(np.int64)
                 +bs["empty"].astype(np.int64)).mean())
            payload = data["payload_code"].astype(np.int64)
            values = []
            for policy in (1, 2):
                ids = data["pred_provenance"][:, n-1, policy, slot].astype(np.int64)
                value = np.where(ids >= 0, payload[np.arange(len(base)), np.maximum(ids, 0)], 0)
                values.append(value)
            y = payload[:, 0]
            row[label+"_realized_nmse_difference"] = float(
                (((values[1]-y)**2-(values[0]-y)**2)/VAR_CODE).mean())
        else:
            row[label+"_conditional_payload_expected_nmse_difference"] = None
            row[label+"_realized_nmse_difference"] = None
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--verification", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    require(not args.out.exists(), "new replay output required")
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    ev = args.evidence
    require(sha(ev/"MANIFEST.json") == args.expected_manifest_sha256, "expected original manifest")
    verification = json.loads(args.verification.read_text())
    require(verification["status"] == "PASS_SAVED_DATA_VERIFICATION", "original saved verifier passed")
    require(verification["source_freeze_sha256"] ==
            "3ac75e5a5e873aa8111add481b5109f971f120fdaf1a88d20b48e4e4c66b7c5e",
            "original learned-gate source freeze")
    require(verification["evidence_manifest_sha256"] == args.expected_manifest_sha256, "verification bound to original manifest")
    manifest = json.loads((ev/"MANIFEST.json").read_text())
    pins = {r["path"]: r for r in manifest["files"]}
    require(len(pins) == len(manifest["files"]), "unique evidence names")
    for name, entry in pins.items():
        p = ev/name
        require(Path(name).name == name and p.is_file() and not p.is_symlink(), "regular safe evidence file")
        require(p.stat().st_size == entry["bytes"] and sha(p) == entry["sha256"], "original evidence pin")
    require("RAW_INDEX.json" in pins, "manifested raw index")
    index = json.loads((ev/"RAW_INDEX.json").read_text())
    require(tuple(index["policy_axis"]) == POLICIES and len(index["shards"]) == 384, "frozen raw axes")
    rows = []
    for seed in range(8):
        for family in FAMILIES:
            chunks = sorted([r for r in index["shards"] if r["seed_index"] == seed and r["family"] == family],
                            key=lambda r: r["episode_start"])
            require([r["episode_start"] for r in chunks] == list(range(0, 64, 8)), "complete raw episodes")
            for r in chunks:
                require(r["path"] in pins and r["sha256"] == pins[r["path"]]["sha256"], "raw index pin")
            parts = [stored(ev/r["path"]) for r in chunks]
            data = {key: np.concatenate([p[key] for p in parts], axis=0)
                    for key in ("actions", "pred_provenance", "payload_code")}
            require(data["actions"].shape == (64, 512, 7) and
                    data["pred_provenance"].shape == (64, 512, 7, 2), "original dimensions")
            for n in (32, 128, 512):
                rows.append(replay_pair(data, seed, family, n))
    require(len(rows) == 144, "complete fixed diagnostic grid")
    args.out.mkdir(parents=True)
    with (args.out/"PATHWISE_METRICS.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report = {"status": "PASS_ORIGINAL_PATHWISE_REPLAY", "rows": len(rows),
              "unique_observations": 8*6*64*512, "nested_horizons": [32, 128, 512],
              "evidence_manifest_sha256": args.expected_manifest_sha256,
              "original_verification_sha256": sha(args.verification),
              "new_fits": 0, "new_random_data": False, "native_calls": 0,
              "primary_comparison_changed": False,
              "wall_ns": time.perf_counter_ns()-wall, "process_cpu_ns": time.process_time_ns()-cpu,
              "limits": ["projected microcommands exclude margin/scoring/owner cost",
                         "conditional payload expectation is not the realized sample MSE",
                         "no hypothesis selection or inference from these nested diagnostic rows"]}
    (args.out/"RESULT.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
