"""Independent file reader: original traces/arrays, integer MAC and shared-path ledger."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def main(args):
    p = read(args.protocol)
    if np.__version__ != p["runtime"]["packages"]["numpy"] or "torch" in sys.modules:
        raise ValueError("The independent reader requires pinned NumPy and no Torch")
    audit = {"schema": "muni-continuation-independent-ledger-v1", "complete": False,
             "fatal": None, "checks": [], "model_calls": 0, "input_files": {}}
    log = (args.output / "AUDIT_CASES.jsonl").open("x")
    def check(name, passed, evidence):
        row = {"name": name, "passed": bool(passed), "evidence": evidence}
        audit["checks"].append(row)
        log.write(json.dumps(row, allow_nan=False) + "\n")
        log.flush()
        os.fsync(log.fileno())
    try:
        for name, digest in p["audit_reference_files"].items():
            path = args.prefix_root / name
            if sha(path) != digest:
                raise AssertionError("Frozen old reference differs: " + name)
        result, ledger = read(args.output / "RESULT.json"), read(args.output / "EXECUTED_LEDGER.json")
        old_result = read(args.prefix_root / "results/RESULT.json")
        old = old_result["cases"][0]
        if old["key"] != p["cohort_key"]:
            raise AssertionError("Original first cohort differs")
        check("complete_source_result", result["complete"] and not result["failures"]
              and result["source_git_blobs"] == p["source_git_blobs"], result["failures"])
        initial, final = result["initial_owner"], result["final_owner"]
        check("one_owner_starts_from_unspent_noise",
              all(initial[k] == v for k, v in {"path_id": p["path_id"], "cap": 16,
                  "terminal_reserve": 2, "revision": 0, "status": "open",
                  "inherited_calls": 0, "entered": 0, "completed": 0}.items()), initial)
        stage_files = ["STAGE_continue_1.json", "STAGE_continue_7.json", "STAGE_finish.json"]
        check("separate_stage_records", len(result["stages"]) == 3
              and [read(args.output / name) for name in stage_files] == result["stages"], stage_files)
        old_checkpoints = {row["step"]: row for row in old["checkpoints"]}
        with np.load(args.output / "OUTPUTS.npz", allow_pickle=False) as archive:
            outputs = {key: archive[key].copy() for key in archive.files}
        for index, step in enumerate((1, 7)):
            saved = result["checkpoints"][index]
            file = args.output / saved["file"]
            if sha(file) != saved["sha256"]:
                raise AssertionError("New saved cursor bytes changed")
            with np.load(file, allow_pickle=False) as archive:
                state, metadata = archive["state"].copy(), json.loads(archive["metadata"].item())
            with np.load(args.prefix_root / "results" / old_checkpoints[step]["file"], allow_pickle=False) as archive:
                old_state, old_metadata = archive["state"].copy(), json.loads(archive["metadata"].item())
            token = read(args.output / ("OWNER_CHECKPOINT_STEP" + str(step) + ".json"))
            binding = hashlib.sha256(json.dumps(metadata["binding"], sort_keys=True, allow_nan=False).encode()).hexdigest()
            identity = {"state_array_sha256": array_sha(state), "step": step, "clock": metadata["u"],
                        "cursor_total_budget": metadata["total_nfe_budget"], "binding_sha256": binding}
            state_identity = hashlib.sha256(json.dumps(identity, sort_keys=True, allow_nan=False).encode()).hexdigest()
            origin = {**identity, "state_array_sha256": old["initial_noise_sha256"], "step": 0, "clock": 0.0}
            origin_identity = hashlib.sha256(json.dumps(origin, sort_keys=True, allow_nan=False).encode()).hexdigest()
            stage = result["stages"][index]
            before, after = stage["owner_before"], stage["owner_after"]
            expected_before, expected_after = ((0, 2) if step == 1 else (2, 14))
            check("accepted_prefix_and_shared_revision_" + str(step),
                  state.dtype == np.float32 and state.shape == (8, 1, 768)
                  and outputs["prefix" + str(step)].dtype == state.dtype
                  and outputs["prefix" + str(step)].shape == state.shape
                  and state.tobytes() == old_state.tobytes() == outputs["prefix" + str(step)].tobytes()
                  and metadata == old_metadata == saved["metadata"]
                  and token == stage["checkpoint_after"]
                  and token == {"path_id": p["path_id"], "revision": 2 * (index + 1),
                                "binding_sha256": binding, "state_sha256": state_identity}
                  and before["entered"] == expected_before and after["entered"] == expected_after
                  and after["state_sha256"] == state_identity and after["binding_sha256"] == binding
                  and initial["state_sha256"] == origin_identity and initial["binding_sha256"] == binding
                  and after["completed"] == expected_after and after["status"] == "open"
                  and after["remaining_unentered_calls"] >= 2
                  and before["remaining_unentered_calls"] >= stage["allowance"] + 2,
                  {"token": token, "entered": after["entered"],
                   "remaining": after["remaining_unentered_calls"], "clock": metadata["u"]})
        operations = final["operations"]
        check("exact_nonrefundable_operation_sequence", len(operations) == 3
              and all(row["kind"] == kind and row["allowance"] == n
                  and row["entered"] == row["completed"] == n and row["complete"]
                  and row["failure"] is None and row["revision_started"] == 2 * i + 1
                  and row["revision_closed"] == 2 * i + 2
                  for i, (row, kind, n) in enumerate(zip(
                      operations, ("continue", "continue", "terminal"), (2, 12, 2), strict=True)))
              and all(final[k] == v for k, v in {"status": "closed", "revision": 6,
                  "inherited_calls": 0, "entered": 16, "completed": 16,
                  "remaining_unentered_calls": 0, "new_entered_calls": 16,
                  "new_completed_calls": 16, "path_id": p["path_id"]}.items()), operations)
        routes = result["routes"]
        check("independent_entry_and_completion", len(routes) == 3
              and all((row["allowance"], row["entered"], row["completed"],
                       row["owner_entered"], row["owner_completed"]) == (n,) * 5
                  and row["trace_start"] == begin and row["trace_end"] == end
                  and row["ledgers_equal"]
                  for row, n, begin, end in zip(routes, (2, 12, 2), (0, 2, 14), (2, 14, 16), strict=True))
              and ledger["completed_calls"] == 16, routes)
        flow = ledger["image_flow"]
        dims = {"input_proj": (768, 768), "t_embedder.mlp.0": (256, 768),
                "t_embedder.mlp.2": (768, 768), "context_proj.0": (768, 768),
                "context_proj.2": (768, 768), "final_layer.adaLN_modulation.1": (768, 1536),
                "final_layer.linear": (768, 768)}
        for i in range(10):
            for name, size in (("adaLN_modulation.1", (768, 2304)),
                               ("mlp.fc1", (768, 3072)), ("mlp.fc2", (3072, 768))):
                dims["blocks." + str(i) + "." + name] = size
        predicted = {name: {"calls": 8 if name.startswith("context_proj") else 16,
                           "in_features": size[0], "out_features": size[1],
                           "mac": (8 if name.startswith("context_proj") else 16) * 8 * size[0] * size[1]}
                     for name, size in dims.items()}
        check("independent_integer_linear_cost", flow["layers"] == predicted
              and (flow["batch_calls"], flow["linear_calls"], flow["linear_mac"]) == (16, 576, 8782872576)
              and flow["contexts"] == {
                  "conditional": {"batch_calls": 8, "sample_calls": 64, "linear_calls": 296, "mac": 4429185024},
                  "unconditional_context_none": {"batch_calls": 8, "sample_calls": 64, "linear_calls": 280, "mac": 4353687552}}
              and sum(row["mac"] for row in predicted.values()) == 8782872576
              and result["actual_new_work"] == {"entered_batch_nfe": 16, "completed_batch_nfe": 16,
                                               "sample_nfe": 128, "linear_mac": 8782872576}, predicted)
        old_trace = read(args.prefix_root / "results/EXECUTED_LEDGER.json")["image_flow"]["trace"][:16]
        check("full_original_decoder_trace", len(flow["trace"]) == len(old_trace) == 16
              and all(row["call"] == i + 1
                      and all(row[field] == old_trace[i][field] for field in p["trace_fields"])
                      for i, row in enumerate(flow["trace"])), {"events": len(flow["trace"])})
        terminal = outputs["terminal"]
        check("old_k7_finish_endpoint_bytes", set(outputs) == {"prefix1", "prefix7", "terminal"}
              and terminal.shape == (8, 768) and terminal.dtype == np.float32
              and array_sha(terminal) == p["terminal_sha256"]
              and result["stages"][2]["legacy_terminal"]["terminal_u"] == 1
              and final["state_sha256"] == p["terminal_sha256"], {"array_sha256": array_sha(terminal)})
        checks = result["boundary_checks"]
        check("zero_work_rejections", [row["case"] for row in checks] == p["boundary_checks"]
              and all(row["new_calls"] == 0 for row in checks), checks)
        binding = read(args.output / "MODEL_BINDING.json")
        old_binding = read(args.prefix_root / "results/MODEL_BINDING.json")
        check("original_weights_and_forward", len(binding["before"]) == 75
              and binding["before"] == binding["after"] == old_binding["before"] == old_binding["after"]
              and result["weights_unchanged"] and result["rng_unchanged"]
              and result["original_forward_restored"] and not result["quality_evaluated"],
              {"weights": len(binding["before"]), "generation_rng_unchanged": result["rng_unchanged"]})
        if len(audit["checks"]) != 12:
            raise AssertionError("Registered independent audit groups changed")
        audit["complete"] = all(row["passed"] for row in audit["checks"])
    except BaseException:
        audit["fatal"] = traceback.format_exc()
    finally:
        log.close()
        audit["input_files"] = {name: sha(args.output / name) for name in p["science_outputs"]
                                if (args.output / name).is_file()}
        with (args.output / "AUDIT.json").open("x") as stream:
            json.dump(audit, stream, indent=2, allow_nan=False)
            stream.write("\n")
    print(json.dumps({"complete": audit["complete"], "groups": len(audit["checks"]),
                      "passed": sum(row["passed"] for row in audit["checks"]), "fatal": audit["fatal"]}), flush=True)
    return 0 if audit["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("output", "prefix-root", "protocol"):
        parser.add_argument("--" + name, type=Path, required=True)
    raise SystemExit(main(parser.parse_args()))
