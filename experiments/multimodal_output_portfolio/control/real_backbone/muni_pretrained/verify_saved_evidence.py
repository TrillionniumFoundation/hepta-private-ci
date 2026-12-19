#!/usr/bin/env python3
"""Read-only independent audit of saved MUNI arrays, identities and NFE ledgers."""
import argparse
import hashlib
import json
import math
import time
import traceback
from pathlib import Path
import numpy as np

WEIGHT = "067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
OUTPUT_MANIFEST = "feafceeec591917f6d7389ca8ad51a2dd29239daf3449b614c516000f4ae9447"
INVENTORY_MANIFEST = "61d829d87ba0e693b268ad60600b6d3ed06326358531d565aef06f2327c90bee"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_manifest(folder, expected):
    raw = (folder / "artifact-manifest.json").read_bytes()
    assert sha(raw) == expected
    manifest = json.loads(raw)
    assert manifest["complete"] and not manifest["weights_bundled"]
    for row in manifest["files"]:
        rel = Path(row["path"])
        assert not rel.is_absolute() and ".." not in rel.parts
        data = (folder / rel).read_bytes()
        assert len(data) == row["bytes"] and sha(data) == row["sha256"], rel
    return manifest

def tensor_digest(value):
    value = np.ascontiguousarray(value)
    assert value.dtype == np.float32
    return sha(json.dumps(["torch.float32", list(value.shape)]).encode() + value.tobytes())

def same_bytes(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()

def main(args):
    started = time.perf_counter()
    report = {
        "schema": "muni-saved-evidence-independent-audit-v1",
        "complete": False, "failures": [],
        "analyzer_sha256": sha(Path(__file__).read_bytes()),
        "scope": [
            "Original file identities, saved arrays and ledgers only.",
            "No checkpoint loading, neural forward, optimizer or native HIA execution.",
            "Inventory tensor identities are cross-checked against saved bindings, not rehashed from model weights.",
            "Saved seeded inputs are checked for geometry and finiteness; Torch RNG generation is not repeated.",
            "Finite saved-case conformance is not natural-media quality or general control optimality."
        ],
        "new_model_forwards": 0, "new_training_steps": 0, "new_native_calls": 0
    }
    try:
        folder, inventory_dir = Path(args.results), Path(args.inventory)
        om = read_manifest(folder, OUTPUT_MANIFEST)
        im = read_manifest(inventory_dir, INVENTORY_MANIFEST)
        a = json.loads((folder / "analysis.json").read_bytes())
        s = json.loads((folder / "summary.json").read_bytes())
        inv = json.loads((inventory_dir / "tensor_inventory.json").read_bytes())
        mapping = json.loads(Path(args.key_map).read_bytes())
        assert mapping["inventory_manifest_sha256"] == INVENTORY_MANIFEST
        assert a["complete"] and not a["failures"] and a["weights_unchanged"]
        assert a["device"] == "cpu" and a["dtype"] == "float32"
        assert a["checkpoint_sha256"] == WEIGHT and a["training_steps"] == 0
        assert a["synthetic_feature_inputs"] and not a["natural_media_evaluated"]
        for key, value in s.items():
            if key != "cases":
                assert a[key] == value, key
        inventory_rows = {r["key"]: r for r in inv["tensors"]}
        counts, parameters, static_linear = 0, 0, {}
        for bound in a["weight_bindings"]:
            model = bound["model"]
            spec = mapping["models"][model]
            assert bound["state_tensors"] == spec["tensors"] == len(bound["tensor_bindings"])
            assert bound["parameters"] == spec["parameters"]
            elements, linear_weights = 0, []
            for row in bound["tensor_bindings"]:
                source = inventory_rows[row["inventory_key"]]
                assert source["all_finite"]
                assert source["shape"] == row["shape"] and source["logical_bytes_sha256"] == row["sha256"]
                assert row["inventory_key"] == ".".join(spec["container"] + [spec["prefix"] + row["parameter"]])
                elements += math.prod(row["shape"])
                if row["parameter"].endswith(".weight") and len(row["shape"]) == 2 and "embedding_table" not in row["parameter"]:
                    linear_weights.append(row)
            assert elements == bound["parameters"]
            counter = a["executed_component_ledger"][model]
            # Pinned MLPFlowDenoiser.forward skips context_proj for CFG's
            # unconditional call. Every image step pairs one conditional and
            # one unconditional evaluation; the prior has no context_proj.
            mlp_source = Path(args.key_map).parent / "upstream" / "mlp.py"
            mlp_bytes = mlp_source.read_bytes()
            assert hashlib.sha1(b"blob " + str(len(mlp_bytes)).encode() + b"\0" + mlp_bytes).hexdigest() == "78250faa1392b28dc4f49c034592a083459ddccb"
            multiplicities = []
            for weight in linear_weights:
                calls = counter["batch_calls"]
                if model == "image_decoder_net" and weight["parameter"].startswith("context_proj."):
                    assert calls % 2 == 0
                    calls //= 2
                multiplicities.append(calls)
            assert counter["linear_calls"] == sum(multiplicities)
            expected_macs = 2 * sum(calls * math.prod(weight["shape"]) for calls, weight in zip(multiplicities, linear_weights))
            assert counter["linear_macs"] == expected_macs
            static_linear[model] = {
                "rank_two_linear_weights": len(linear_weights),
                "batch_calls": counter["batch_calls"],
                "linear_calls": counter["linear_calls"],
                "linear_macs": expected_macs,
                "per_weight_calls": {r["parameter"]: n for r, n in zip(linear_weights, multiplicities)}
            }
            counts += len(bound["tensor_bindings"])
            parameters += elements
        assert counts == a["selected_state_tensors"] == 251
        assert parameters == a["selected_parameters"] == 243085824
        with np.load(folder / "arrays.npz", allow_pickle=False) as packed:
            arrays = {name: packed[name] for name in packed.files}
        expected_names = {"initial_noise", "prior_input", "prior_time", "prior_velocity", "audio_from_image_mean"}
        expected_names.update(m + "__" + field for m in ("text", "image", "audio") for field in ("input", "mean", "logvar"))
        assert len(arrays) == 42
        for name, value in arrays.items():
            assert value.dtype == np.float32 and np.isfinite(value).all(), name
        assert arrays["initial_noise"].shape == (2, 1, 768)
        assert arrays["prior_input"].shape == arrays["prior_velocity"].shape == (2, 1, 768)
        assert same_bytes(arrays["prior_time"], np.array([.25, .75], dtype=np.float32))
        assert arrays["audio_from_image_mean"].shape == (2, 768)
        for modality in ("text", "image", "audio"):
            assert arrays[modality + "__input"].shape == (2, 768)
            assert arrays[modality + "__mean"].shape == arrays[modality + "__logvar"].shape == (2, 1, 768)
            assert (arrays[modality + "__logvar"] >= -15).all() and (arrays[modality + "__logvar"] <= 5).all()
        expected_cases = [("text", "euler", 25), ("image", "euler", 25), ("audio", "euler", 25), ("image", "heun", 7)]
        assert len(a["cases"]) == len(s["cases"]) == 4
        all_decisions, case_rows, total_steps, total_nfe, restores = [], [], 0, 0, 0
        for case_id, (context, method, steps) in enumerate(expected_cases):
            case = a["cases"][case_id]
            assert (case["id"], case["context"], case["method"], case["steps"]) == (case_id, context, method, steps)
            for key, value in s["cases"][case_id].items():
                assert case[key] == value
            prefix = "case" + str(case_id) + "__"
            ref, cur, trajectory = (arrays[prefix + name] for name in ("reference", "cursor", "trajectory"))
            expected_names.update(prefix + name for name in ("reference", "cursor", "trajectory"))
            assert ref.shape == cur.shape == (2, 1, 768)
            assert trajectory.shape == (steps + 1, 2, 1, 768)
            assert same_bytes(ref, cur) and same_bytes(cur, trajectory[-1])
            assert same_bytes(trajectory[0], arrays["initial_noise"])
            assert case["exact_equal"] and case["max_abs_error"] == 0
            assert tensor_digest(ref) == case["final_sha256"]
            expected_nfe = 2 * (steps if method == "euler" else 2 * steps - 1)
            assert case["reference_nfe"] == case["cursor_nfe"] == case["expected_nfe"] == expected_nfe
            snap_indices = (1, 12 if steps == 25 else 3)
            assert len(case["snapshots"]) == 2
            for snap, index in zip(case["snapshots"], snap_indices):
                name = prefix + "snapshot" + str(index) + "__"
                grid = arrays[name + "grid"]
                latent = arrays[name + "latent"]
                expected_names.update((name + "grid", name + "latent"))
                assert snap["index"] == index and len(snap["ledger"]) == index
                assert same_bytes(latent, trajectory[index])
                assert grid.shape == (steps + 1,) and grid[0] == 0 and grid[-1] == 1
                assert np.all(np.diff(grid) > 0)
                assert np.max(np.abs(grid.astype(np.float64) - np.arange(steps + 1) / steps)) < 1e-7
                assert snap["ledger"] == case["ledger"][:index]
                assert not snap["failed"] and not snap["stopped"] and snap["terminal_euler"]
                identity = snap["identity"]
                assert identity["model_id"] == WEIGHT + ":image_decoder_net"
                assert identity["context_id"] == "synthetic_" + context + "_posterior_mean_seed982001"
                assert identity["context_sha256"] == tensor_digest(arrays[context + "__mean"])
                assert identity["initial_latent_sha256"] == tensor_digest(arrays["initial_noise"])
                assert identity["dtype"] == "torch.float32" and identity["device"] == "cpu"
                assert snap["nfe"] == sum(r["actual_nfe"] for r in snap["ledger"])
                assert snap["sample_nfe"] == 2 * snap["nfe"]
                restores += 1
            assert len(case["ledger"]) == steps
            spent = 0
            for index, row in enumerate(case["ledger"]):
                active_method = "euler" if method == "euler" or index == steps - 1 else "heun"
                cost = 2 if active_method == "euler" else 4
                assert row == dict(index=index, method=active_method, u=float(grid[index]), u_next=float(grid[index + 1]),
                                   reserved_nfe=cost, actual_nfe=cost, status="completed")
                all_decisions.extend([
                    dict(index=index, spent_nfe=spent, total_nfe_budget=spent + cost - 1,
                         remaining_nfe=cost - 1, next_step_nfe=cost, admitted=0),
                    dict(index=index, spent_nfe=spent, total_nfe_budget=expected_nfe,
                         remaining_nfe=expected_nfe - spent, next_step_nfe=cost, admitted=1)
                ])
                spent += cost
            assert spent == expected_nfe
            total_nfe += spent
            total_steps += steps
            case_rows.append(dict(id=case_id, steps=steps, nfe=spent, byte_equal=True, final_sha256=tensor_digest(ref)))
        assert set(arrays) == expected_names
        assert a["hia_decisions"] == all_decisions
        assert total_steps == 82 and total_nfe == a["reference_nfe"] == a["cursor_nfe"] == 176
        assert a["combined_batch_nfe"] == 352 and a["combined_sample_nfe"] == 704
        assert a["snapshot_restores"] == restores == 8 and a["native_calls"] == len(all_decisions) == 164
        assert a["executed_component_ledger"]["image_decoder_net"]["batch_calls"] == 352
        assert all(a["executed_component_ledger"][m]["batch_calls"] == 1 for m in mapping["models"] if m != "image_decoder_net")
        report.update(complete=True, manifest_members=len(om["files"]), inventory_members=len(im["files"]),
            source_result_manifest_sha256=OUTPUT_MANIFEST, inventory_manifest_sha256=INVENTORY_MANIFEST,
            arrays=42, saved_array_scalars=sum(v.size for v in arrays.values()), cases=case_rows,
            tensor_binding_rows=counts, bound_parameter_elements=parameters, saved_snapshot_checks=restores,
            trajectory_steps=total_steps, reference_nfe=176, cursor_nfe=176,
            native_decision_rows=164, native_admits=82, native_rejects=82,
            independently_derived_linear_ledger=static_linear)
    except Exception:
        report["failures"].append(traceback.format_exc())
    report["seconds"] = time.perf_counter() - started
    Path(args.output).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2), flush=True)
    return 0 if report["complete"] else 4

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("results", "inventory", "key-map", "output"):
        parser.add_argument("--" + name, required=True)
    raise SystemExit(main(parser.parse_args()))
