"""New one-shot storage repair, reusing the unchanged original paired-head code."""
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import traceback

sys.dont_write_bytecode = True
KEY = "wsp601614-b49-adam-f32box-repair-20261221-v1"
CPU0, WALL0 = time.process_time(), time.monotonic()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, message):
    if not value:
        raise ValueError(message)


def read_pin(root, item):
    path = (root / item["path"]).resolve()
    need(path.is_relative_to(root) and path.is_file() and not path.is_symlink()
         and path.stat().st_nlink == 1, "regular pinned task input")
    raw = path.read_bytes()
    need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "pin " + item["path"])
    return raw


def main():
    need(len(sys.argv) == 3, "new protocol path and SHA required")
    protocol_path = Path(sys.argv[1]).resolve()
    raw_protocol = protocol_path.read_bytes()
    need(sha(raw_protocol) == sys.argv[2], "frozen new protocol")
    p = json.loads(raw_protocol)
    root = protocol_path.parent.parent
    need(p["scientific_key"] == KEY and p["schema"] == "hepta.b49-f32box-storage-repair.v1", "new identity")
    need(p["automatic_retry"] is False and p["maximum_new_executions"] == 1, "one shot")
    need(p["maximum_new_gradients"] == 0 and p["maximum_new_training_updates"] == 0
         and p["maximum_new_candidates"] == 1 and p["cumulative_candidates"] == 2
         and p["maximum_new_actual_heads"] == 4576 and p["maximum_new_solvers"] == 0, "fixed new budget")
    need(p["eta"] == {"numerator": "1", "denominator": "2"}
         and p["radius_squared"] == {"numerator": "16", "denominator": "1"}, "unchanged domain")
    pins = {role: read_pin(root, item) for role, item in p["pins"].items()}
    need(pins["worker"] == Path(__file__).read_bytes(), "new worker identity")
    old = {"__name__": "_unchanged_adam_v2_functions", "__file__": str(root / p["pins"]["original_worker"]["path"])}
    exec(compile(pins["original_worker"], "unchanged_train_b49_adam.py", "exec"), old)
    old["CPU0"], old["WALL0"] = CPU0, WALL0
    op = json.loads(pins["original_protocol"])
    input_root = (root / p["pins"]["original_protocol"]["path"]).parent
    names = {v["name"] for v in op["files"].values()} | {op[k]["name"] for k in ("worker", "source_bundle", "method")} | {"PROTOCOL_FROZEN.json"}
    need(len(names) == 16 and {x.name for x in input_root.iterdir()} == names, "unchanged sixteen original inputs")
    sources = old["load_sources"](old["pinned"](input_root, op["source_bundle"]), op)
    old["pinned"](input_root, op["method"])
    exact = old["load_namespace"](sources["exact_numeric.py"], "_unchanged_exact_numeric")
    for name in ("F", "clean", "tensors", "patch_b49"):
        old[name] = exact[name]
    runtime = old["load_namespace"](sources["runtime_guard.py"], "_unchanged_runtime_guard")
    old["RUNTIME"], old["EXACT"] = runtime, exact
    projection = old["load_namespace"](pins["projection_helper"], "_exact_f32_box_projection")
    out = Path.cwd().resolve()
    need(out.name == "scientific" and not any(out.iterdir()), "fresh output directory")
    counts = old["COUNTS"]
    repair_counts = {"theta_F64_words_decoded": 0, "coordinate_RN32_queries": 0,
                     "inward_lower_endpoints": 0, "inward_upper_endpoints": 0,
                     "coordinate_projections": 0, "nearest_neighbor_comparisons": 0,
                     "clipped_coordinates": 0, "new_checkpoint_candidates": 0}
    old["COST"]["storage_projection"] = {"cpu_seconds": 0.0, "wall_seconds": 0.0}
    old["save"](out / "INTENT.json", {"scientific_key": KEY, "protocol_sha256": sha(raw_protocol),
                  "second_candidate_after_rejected_original": True, "new_training_updates": 0,
                  "maximum_new_candidates": 1, "maximum_actual_heads": 4576, "automatic_retry": False})
    result = {"scientific_key": KEY, "scientific_completed": False,
              "original_key_failure_preserved": True, "original_actual_heads": 0}
    code, denials = 2, []
    try:
        limits_before = runtime["limits"]()
        guard, denials = runtime["runtime_denials_and_inventory"]()
        old["save"](out / "RUNTIME_GUARD.json", guard)
        started = old["tick"]()
        d = old["load_data"](input_root, op)
        validator = old["load_namespace"](sources["protected_input_validation.py"], "_unchanged_input_validation",
                    dict(exact, N=2288, P=2271, SAME50=tuple(op["same50_positions"]), budget=old["budget"]))
        head, ref, rows, selection = validator["validate"](d, op)
        need(len(rows) == 2271, "original target union"); del rows
        prior = json.loads(pins["prior_result"])
        prior_receipt = json.loads(pins["prior_receipt"])
        need(prior["scientific_completed"] is True and prior["training_completed"] is True
             and prior["input_source_pins_unchanged"] is True and prior_receipt["inputs_unchanged"] is True, "completed original training")
        need(prior["status"] == "FIXED_FINAL_ADAM_F32_CANDIDATE_REJECTED_BY_FROZEN_GEOMETRY_OR_ACTUAL_PROTECTION"
             and prior["paired_actual_quality"] is None, "original rejected with no heads")
        for k, v in {"adam_updates_completed": 1000, "analytic_gradient_evaluations": 1000,
                     "loss_evaluations": 1001, "candidate_checkpoints_created": 1,
                     "baseline_actual_heads_started": 0, "candidate_actual_heads_started": 0}.items():
            need(prior["counts"][k] == v, "original counters " + k)
        retained = {x["path"]: x for x in prior["retained_outputs"]}
        for role, name in (("theta64", "FINAL_UNROUNDED_B49.f64le"), ("prior_candidate", "B49_ADAM_FINAL.safetensors")):
            need(retained[name]["bytes"] == len(pins[role]) and retained[name]["sha256"] == sha(pins[role]), "original output pin " + name)
        need(json.loads(pins["prior_claim"])["scientific_key"] == prior["scientific_key"] == op["scientific_key"], "original execution key")
        old["add_cost"]("validation", started)
        old["budget"]()
        started = old["tick"]()
        F = exact["F"]
        theta = exact["f64_values"](pins["theta64"])
        need(len(theta) == 49, "all saved final theta words"); repair_counts["theta_F64_words_decoded"] = 49
        prior_head, prior_words = exact["tensors"](pins["prior_candidate"])
        unused, parent_words = exact["tensors"](d["BP4"])
        base_words = parent_words["network.w2"][576:768] + parent_words["network.b2"][12:16]
        old_words = prior_words["network.w2"][576:768] + prior_words["network.b2"][12:16]
        raw_theta_norm2 = sum(((a-b)**2 for rr, ss in zip(head[:3], ref[:3]) for a,b in zip(rr,ss)), F(0))
        raw_theta_norm2 += sum(((a-b)**2 for a,b in zip(theta,ref[3])), F(0))
        need(raw_theta_norm2 <= 16 and max(abs(a-b) for a,b in zip(theta,head[3])) <= F(1,2), "unchanged theta original domain")
        coordinate_records, words = [], []
        for i in range(49):
            old["budget"]()
            parent_word = int.from_bytes(base_words[4*i:4*i+4], "little")
            rec = projection["project_coordinate"](parent_word, F(1,2), theta[i])
            need(rec["parent"] == head[3][i], "parent exact decoder agreement")
            need(rec["rn32_word"].to_bytes(4,"little") == old_words[4*i:4*i+4], "ordinary RN32 equals rejected original word")
            need(exact["rn32"](theta[i])[0] == old_words[4*i:4*i+4], "independent direct-rational RN32 agreement")
            words.append(rec["stored_word"].to_bytes(4,"little"))
            rec["coordinate"] = i
            coordinate_records.append(rec)
            for k in ("coordinate_RN32_queries", "inward_lower_endpoints", "inward_upper_endpoints", "coordinate_projections"):
                repair_counts[k] += 1
            repair_counts["nearest_neighbor_comparisons"] += len(rec["nearest_neighbor_checks"])
            repair_counts["clipped_coordinates"] += int(rec["clipped"])
        candidate = bytearray(d["BP4"])
        candidate[17384:17576] = b"".join(words[:48]); candidate[17588:17592] = words[48]
        candidate = bytes(candidate)
        stored, unused = exact["tensors"](candidate)
        allowed = set(range(17384,17576)) | set(range(17588,17592))
        need(all(a == b for i,(a,b) in enumerate(zip(d["BP4"],candidate)) if i not in allowed), "all non-B bytes unchanged")
        need(stored[:3] == head[:3] and all(stored[3][i] == coordinate_records[i]["stored"] for i in range(49)), "stored coordinate reconstruction")
        norm2 = sum(((a-b)**2 for rr,ss in zip(stored,ref) for a,b in zip(rr,ss)), F(0))
        eta = max(abs(a-b) for a,b in zip(stored[3],head[3]))
        old_norm2 = sum(((a-b)**2 for rr,ss in zip(prior_head,ref) for a,b in zip(rr,ss)), F(0))
        old_eta = max(abs(a-b) for a,b in zip(prior_head[3],head[3]))
        need(old_norm2 == exact["rat"](prior["final_geometry"]["full196_original_R_norm2"])
             and old_eta == exact["rat"](prior["final_geometry"]["stored_delta_Linf"])
             and old_eta > F(1,2), "original precise failure preserved")
        counts["exact_geometry_checks"] += 3
        candidate_pin = old["blob"](out / "B49_ADAM_F32BOX_REPAIRED.safetensors", candidate)
        counts["candidate_checkpoints_created"] += 1; repair_counts["new_checkpoint_candidates"] += 1
        old["jsonl"](out / "F32_BOX_COORDINATE_CERTIFICATES.jsonl", coordinate_records)
        geometry = {"candidate": candidate_pin, "original_RN32_candidate_sha256": sha(pins["prior_candidate"]),
                    "second_candidate": True, "stored_delta_Linf": eta, "full196_original_R_norm2": norm2,
                    "eta_half_pass": eta <= F(1,2), "R4_pass": norm2 <= 16,
                    "non_B_bytes_unchanged": True, "old_eta": old_eta, "old_R_norm2": old_norm2,
                    "new_candidate_changes_relative_to_old_RN32": repair_counts["clipped_coordinates"],
                    "box_nearest_lattice_point_proved": True, "ball_intersection_nearest_point_claimed": False,
                    "ordinary_RN32_words_verified": 49, "independent_RN32_oracle_calls": 49}
        geometry["stored_geometry_pass"] = geometry["eta_half_pass"] and geometry["R4_pass"]
        old["save"](out / "FINAL_EXACT_GEOMETRY.json", geometry)
        old["add_cost"]("storage_projection", started)
        actual, profile_unchanged = None, None
        if geometry["stored_geometry_pass"]:
            need("numpy" not in sys.modules, "no earlier numerical import")
            import numpy as np
            need([sys.version_info.major,sys.version_info.minor,sys.version_info.micro,np.__version__]
                 in op["historically_observed_dependency_versions"], "original dependency versions")
            profile = old["load_namespace"](sources["head_numeric_profile.py"], "_unchanged_head_profile")
            rounding = profile["RoundingGuard"]()
            before = profile["observe"](np,rounding); old["save"](out / "PROFILE_BEFORE.json", before)
            actual = old["paired_heads"](np,d,candidate,selection,out,rounding,runtime["layout"])
            after = profile["observe"](np,rounding); old["save"](out / "PROFILE_AFTER.json", after)
            need(before == after, "unchanged paired numerical profile"); profile_unchanged = True
        for role,item in p["pins"].items():
            need(read_pin(root,item) == pins[role], "new source/input unchanged " + role)
        old["load_data"](input_root,op)
        need(protocol_path.read_bytes() == raw_protocol and runtime["limits"]() == limits_before, "protocol/resources unchanged")
        need(all(counts[k] == 0 for k in ("adam_updates_completed", "analytic_gradient_evaluations", "loss_evaluations",
             "solver_calls", "body_tanh_represent_DP_calls", "new_labels", "OOS_calls")), "no new training/search/model scope")
        need(counts["candidate_checkpoints_created"] == 1 and counts["baseline_actual_heads_started"] <= 2288
             and counts["candidate_actual_heads_started"] <= 2288, "one candidate and one paired head budget")
        old["budget"]()
        passed = bool(geometry["stored_geometry_pass"] and actual and actual["all2271_protected_actual_actions_pass"]
                      and actual["new_platform_fixed_Q03_byte_identity_pass"])
        result.update(scientific_completed=True, geometry=geometry, paired_actual_quality=actual,
                      numerical_profile_unchanged=profile_unchanged, input_source_pins_unchanged=True,
                      actual_paired_head_quality_qualified=passed,
                      status="SECOND_CANDIDATE_F32BOX_PAIRED_PROTECTION_PASSED" if passed else
                      "SECOND_CANDIDATE_F32BOX_REJECTED_BY_GEOMETRY_OR_PROTECTION")
        code = 0
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    result.update(schema="hepta.b49-f32box-storage-repair-result.v1", exit_code=code,
                  counts=counts, storage_counts=repair_counts, cost_by_stage=old["COST"],
                  CPU_seconds=time.process_time()-CPU0, wall_seconds=time.monotonic()-WALL0,
                  maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  Python_denial_attempts=denials, automatic_retry=False,
                  new_training_updates=0, new_solver_calls=0,
                  cumulative_training_updates=1000, cumulative_candidates=1+counts["candidate_checkpoints_created"],
                  maximum_cumulative_candidates=2,
                  all_states_historically_exposed=True, NDU_value_or_OOS_qualified=False, deployment_eligible=False)
    result["retained_outputs"] = [{"path": x.name, "bytes": x.stat().st_size, "sha256": sha(x.read_bytes())}
                                  for x in sorted(out.iterdir()) if x.is_file()]
    pin = old["save"](out / "RESULT.json", result)
    print(json.dumps({"scientific_key": KEY, "scientific_completed": result["scientific_completed"],
                      "status": result.get("status"), "counts": counts, "storage_counts": repair_counts,
                      "exit_code": code, "result": pin}, sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
