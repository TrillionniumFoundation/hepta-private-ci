"""One policy-fixed generator child; full baseline/law/gates and owned lifecycle."""
import time
START = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import types

TOTAL, PARENT_RESERVE = 96 << 20, 512 << 10
CHILD_END, END = START+576, START+600
ADMISSION_SHA = "8601146ee176d9e10f1d0ea5ab32ba539a1c34241ca2c68382a66b37efa73b1d"
PHASE_SHA = "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71"
MANIFEST_SHA = "1907eca5b838d780bd7ea3cc48952e41b68c4a26a7c764673200ba942a748e5b"
ARMS = ("generator_joint_gated",)
ROUNDS = 1
POLICY_INPUTS = {
    "manifest": {
        "bytes": 8831,
        "sha256": "b4e1b3cd0f485cf50fa85259691f9535ee62ecb48bb889f0775e0cba58c35117"
    },
    "result": {
        "bytes": 10785,
        "sha256": "bcb37d6f4c028c3f292bdad704e19670253a0c840dcdbb43ec204f7d64d121c3"
    },
    "selection": {
        "bytes": 22933,
        "sha256": "9a11814583fd32104bdec5cdb1fbbae3f4491455eb62542fbe3eb06ae028eece"
    },
    "word_diff": {
        "bytes": 15606,
        "sha256": "3a158a53e1afe0d90a0c730da61564c91a30dc9aaa472043c02e961e2f10c7a5"
    },
    "layout": {
        "bytes": 1234,
        "sha256": "1c6a70dfd8cc897f2f231437ff1942665a9fe0fd1cf69388f627dbcdea033714"
    },
    "selected_checkpoint": {
        "bytes": 3308492,
        "sha256": "ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"
    },
    "selected_policy": {
        "bytes": 460,
        "sha256": "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
    },
    "baseline_policy": {
        "bytes": 460,
        "sha256": "faf1524721baf4c90176c2d73e33eb7e989152b1410dc7b7bef8c55845e49b07"
    },
    "baseline_checkpoint": {
        "bytes": 3308492,
        "sha256": "dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e"
    }
}
LIMITS = {"whole_seconds": 600, "child_absolute_offset_seconds": 576, "cleanup_seconds": 2,
          "cpu_soft_seconds": 480, "cpu_hard_seconds": 481, "memory_bytes": 1 << 30,
          "cpus": 1, "output_bytes": TOTAL, "parent_reserve_bytes": PARENT_RESERVE,
          "log_bytes_per_stream": 32768, "online_included": False}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded regular parent input")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(len(raw) == before.st_size <= cap and fields(before) == fields(after), "stable parent input")
    return raw


def encoded(value, cap=65536):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    need(len(raw) <= cap, "bounded parent record")
    return raw


def put(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def alarm(_signal, _frame):
    raise TimeoutError("absolute parent deadline")


def resource_state():
    groups = [x[3:] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::/")]
    need(len(groups) == 1 and ".." not in Path(groups[0]).parts, "cgroup v2 identity")
    cg = Path("/sys/fs/cgroup")/groups[0].lstrip("/")
    memory, cpu = (cg/"memory.max").read_text().strip(), (cg/"cpu.max").read_text().split()
    need(memory.isdecimal() and 0 < int(memory) <= 1 << 30, "finite cgroup MemoryMax <=1 GiB")
    need(len(cpu) == 2 and all(x.isdecimal() for x in cpu) and 0 < int(cpu[0]) <= int(cpu[1]), "one CPU quota")
    need(os.nice(0) <= 15, "nice cannot be raised")
    os.nice(15-os.nice(0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (480, 481))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    return {"memory_max_bytes": int(memory), "cpu_max": cpu, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)), "file_limit_bytes": 4 << 20}


def load_module(name, path, expected):
    raw = read(path, 65536)
    need(ident(raw)["sha256"] == expected, "fixed helper byte identity")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module, raw



def admit_continuation(A, spec, task):
    need(type(spec) is dict and set(spec) == {"schema", "originals"}
         and spec["schema"] == "accepted-policy855-continuation.v1"
         and type(spec["originals"]) is dict and set(spec["originals"]) == set(POLICY_INPUTS),
         "exact nine actual continuation originals")
    snapshot, total = {}, 0
    for role, item in spec["originals"].items():
        need(type(item) is dict and set(item) == {"path", "identity"}
             and item["identity"] == POLICY_INPUTS[role], "fixed actual continuation identity")
        path = Path(item["path"])
        need(type(item["path"]) is str and 0 < len(item["path"]) <= 1024
             and path.is_absolute() and path.resolve() == path
             and not path.is_relative_to(task) and str(path) not in snapshot,
             "distinct canonical read-only originals outside new task")
        body = A.read(path, POLICY_INPUTS[role]["bytes"])
        A.pin(body, item["identity"])
        snapshot[str(path)] = ident(body)
        total += len(body)
    need(len(snapshot) == 9 and total == 6677293 and total+65536 <= 8 << 20,
         "bounded full selected checkpoint, prior checkpoint, and original metadata")
    return snapshot, {"schema": "accepted-policy855-input-admission.v1",
                      "original_count": len(snapshot), "complete_input_bytes": total,
                      "originals": spec["originals"], "all_sixty_policy_files_revalidated_here": False,
                      "source_job_authenticated_here": False, "execution_authorization_is_external": True}

def output_schedule():
    caps = {"initialization.json": 65536, "checkpoints/initial.f32le": 3308492,
            "checkpoints/initial.layout.json": 16384, "verification.json": 262144,
            "ARTIFACT_MANIFEST.json": 262144}
    for arm in ARMS:
        batches = [arm+"/train_initial", arm+"/eval_initial", arm+"/eval_final"]
        for number in range(1, ROUNDS+1):
            prefix = f"{arm}/round_{number:02d}"
            caps[prefix+"/proposal.json"], caps[prefix+"/decision.json"] = 32768, 16384
            name = f"checkpoints/{arm}_proposal_{number:02d}"
            caps[name+".f32le"], caps[name+".layout.json"] = 3308492, 16384
            batches.append(prefix+"/actual")
        for prefix in batches:
            for i in range(8):
                caps[f"{prefix}/tree_{i:02d}.json"] = 131072
                caps[f"{prefix}/tree_{i:02d}.payloads.bin"] = 76*32768
            caps[prefix+"/interval_input.json"], caps[prefix+"/interval.json"] = 196608, 65536
        caps[arm+"/fixed_generator_oracle.json"], caps[arm+"/representatives.json"] = 262144, 65536
        for i in range(8):
            for name in ("text.txt", "image.png", "audio.wav", "video.avi"):
                caps[f"{arm}/representatives/packet_{i:02d}/{name}"] = 32768
    need(len(caps) == 115 and sum(caps.values()) == 93599640
         and sum(caps.values())+PARENT_RESERVE <= TOTAL, "one complete generator output schedule")
    return caps


def inspect_root_repairs(A, raw_files, verification):
    ids = ["P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105"]
    lengths = (10, 14, 13, 9, 24, 21, 13, 11)
    fields = (("root_initial_calls", "proposal_root_initial_calls"),
              ("root_head_calls", "proposal_text_head_calls"),
              ("root_byte_decodes", "proposal_text_byte_decodes"),
              ("lstsq_calls", "proposal_lstsq_calls"),
              ("private_feature_views_constructed", "proposal_private_feature_views"),
              ("sweeps_completed", "proposal_solver_sweeps"),
              ("groups_visited", "proposal_solver_groups"),
              ("constraints_scanned", "proposal_solver_constraint_scans"),
              ("dual_block_visits", "proposal_solver_blocks"),
              ("dual_block_changes", "proposal_solver_block_changes"),
              ("paired_block_solves", "proposal_solver_paired_blocks"),
              ("single_block_solves", "proposal_solver_single_blocks"),
              ("degenerate_pair_fallbacks", "proposal_solver_degenerate_pairs"),
              ("box_projection_calls", "proposal_solver_box_projections"),
              ("nnqp_candidates_compared", "proposal_solver_nnqp_candidates"),
              ("reconstruction_groups_completed", "proposal_solver_reconstruction_groups"),
              ("reconstruction_support_entries", "proposal_solver_reconstruction_support"),
              ("slot_batch_calls", "proposal_solver_slot_batch_calls"),
              ("slot_batches_scored", "proposal_solver_slot_batches_scored"),
              ("batched_score_words", "proposal_solver_full_score_words"),
              ("geometry_dot_calls", "proposal_solver_geometry_dots"))
    counts = {name: 0 for name, _ in fields}
    complete_stops = ("completed_fixed_sweeps", "stationary_complete_sweep")
    stops = {k: 0 for k in complete_stops+("solver_cpu_budget", "solver_wall_budget",
                                         "nonfinite_generation", "dual_reconstruction_drift")}
    reasons = tuple(stops)[2:]+("F32 parameter box; no post-certificate clamp",
              "combined exact F32 head edit exceeds radius",
              "actual F32 legal margin or decoded target mismatch")
    batch_positions = [list(range(length+1)) for length in lengths for _ in (0, -1, 1)]
    batch_sizes = [len(row) for row in batch_positions]
    applied = 0
    def hx(value, size):
        return type(value) is str and len(value) == size and all(c in "0123456789abcdef" for c in value)
    for arm in ARMS:
        for number in range(1, ROUNDS+1):
            prefix = f"{arm}/round_{number:02d}/"
            proposal = A.parse(raw_files[prefix+"proposal.json"])
            decision = A.parse(raw_files[prefix+"decision.json"])
            row = proposal["root_text_repair"]
            gradients = [["adapter_w",49152],["adapter_b",64],["flow1_w",5632],["flow1_b",128],["flow2_w",2048],["flow2_b",64],["head0_w",1052672],["head0_b",65792],["head1_w",196608],["head1_b",12288],["head2_w",1024000],["head2_b",64000],["head3_w",786432],["head3_b",49152]]
            need(proposal["generator_step_schema"] == "fixed-policy-generator-soft-step.v1"
                 and proposal["objective"] == "continuous-soft-policy-joint"
                 and proposal["generator_parameters"] == 827008 and proposal["frozen_policy_parameters"] == 115
                 and proposal["gradient_block_count"] == 14 and proposal["policy_bytes_unchanged"] is True
                 and proposal["frozen_policy_sha256"] == POLICY_INPUTS["selected_policy"]["sha256"]
                 and proposal["policy_probabilities_and_count_law_frozen"] is False
                 and [[b["name"], b["gradient_bytes"]] for b in proposal["gradient_blocks"]] == gradients
                 and all(hx(b["gradient_sha256"], 64) for b in proposal["gradient_blocks"]),
                 "all fourteen generator gradients; no policy updates or detached-h claim")
            need(proposal["old_checkpoint_sha256"] == decision["old_checkpoint_sha256"]
                 and proposal["candidate_checkpoint_sha256"] == decision["proposed_checkpoint_sha256"]
                 and proposal["soft_step_metadata_scope"] == "pre-repair candidate only"
                 and proposal["total_proposal_norm_certified"] is False, "bound sparse-repair proposal")
            need(row["schema"] == "post-soft-three-root-hildreth-slot-batch-v2"
                 and row["method"] == "persistent-nnqp2-slot-batch-v2"
                 and row["dtype"] == "torch.float64"
                 and (row["gamma"], row["generation_margin"], row["combined_edit_radius"])
                     == ("1/256", "1/128", "8")
                 and row["generation_ball_projection"] is False and row["ball_projection_calls"] == 0
                 and row["persistent_shared_multipliers"] is True and row["persistent_box_residual"] is True
                 and row["normalized_gram_determinant_floor"] == "1/1099511627776"
                 and row["dual_reconstruction_relative_tolerance"] == "1/4294967296"
                 and (row["active_multiplier_cap"], row["dual_reconstruction_group_cap"],
                      row["dual_reconstruction_support_cap"]) == (47232, 369, 47232)
                 and (row["anchors"], row["legal_competitors_per_probe"], row["slots"]) == (369, 66027, 25)
                 and (row["sweep_cap"], row["group_cap"], row["constraint_scan_cap"]) == (64, 23616, 4225728)
                 and (row["slot_batch_cap"], row["full_score_word_cap"], row["batch_size_cap"],
                      row["dense_multiplier_cells"], row["geometry_dot_cap"]) == (1536, 6069312, 25, 94833, 300)
                 and row["solver_order"] == "view wavefront; ascending position; same per-slot view order"
                 and row["per_slot_order_unchanged"] is True
                 and row["cross_slot_F64_bitidentical_claimed"] is False
                 and (row["solver_cpu_cap_seconds"], row["solver_wall_cap_seconds"]) == (4, 8)
                 and row["view_order"] == [0, -1, 1]
                 and row["solver_caps_are_cooperative_and_share_outer_deadline"] is True
                 and row["actual_tree_evaluations_added"] == 0 and row["evaluation_targets_used"] is False,
                 "fixed solver, finite work and training-only scope")
            need(all(row[k] is False for k in ("full_inequality_qp_minimum_claimed", "infeasibility_claimed",
                 "f32_edit_minimum_claimed", "soft_checkpoint_saved",
                 "external_radius_replay_from_final_checkpoint_alone", "external_full_margin_replay_from_hashes_alone"))
                 and row["probe_whole_finite_head_required"] is True
                 and row["multiplier_values_saved"] is False and row["dual_lower_bound_certified"] is False
                 and row["exact_floating_dual_invariant_claimed"] is False, "limited certificate scope")
            need(len(row["roots"]) == 8 and len(row["views"]) == 24
                 and row["private_feature_views_constructed"] == 24, "complete frozen root views")
            for i, root in enumerate(row["roots"]):
                need(len(root) == 4 and root[0] == ids[i] and root[3] == lengths[i]
                     and hx(root[1], 64) and hx(root[2], 64), "fixed root metadata")
                for j, sigma in enumerate((0, -1, 1)):
                    view = row["views"][3*i+j]
                    need(len(view) == 3 and view[:2] == [i, sigma] and hx(view[2], 64)
                         and (sigma != 0 or view[2] == root[1]), "fixed private-feature view metadata")
            need(row["root_columns"] == ["video_id", "base_h_f32_sha256", "target_sha256", "target_bytes"]
                 and row["view_columns"] == ["packet_index", "innovation", "private_feature_f32_sha256"]
                 and row["probe_columns"] == ["view_index", "head_f32_sha256", "payload_hex", "payload_sha256",
                     "minimum_margin_integer_units_2pow_minus149", "target_equal"]
                 and row["solver_slot_columns"] == ["position", "active_views", "groups_visited",
                     "dual_block_changes", "maximum_observed_deficit_f64_bits"], "compact table layouts")
            need(len(row["before"]) == 24 and len(row["after"]) in (0, 24)
                 and row["root_head_calls"] == row["root_byte_decodes"] == 24+len(row["after"])
                 and row["root_initial_calls"] == 8+(8 if row["after"] else 0)
                 and row["lstsq_calls"] == 0, "returned probe and initial counts")
            for label in ("before", "after"):
                certified = True
                for i, probe in enumerate(row[label]):
                    need(len(probe) == 6 and probe[0] == i and hx(probe[1], 64)
                         and type(probe[2]) is str and len(probe[2]) <= 126
                         and type(probe[4]) is str and len(probe[4]) <= 90
                         and str(int(probe[4])) == probe[4] and type(probe[5]) is bool,
                         "bounded actual probe report")
                    body = bytes.fromhex(probe[2])
                    body.decode("utf-8", errors="strict")
                    root = row["roots"][i//3]
                    matched = ident(body)["sha256"] == root[2] and len(body) == root[3]
                    need(0 < len(body) <= 63 and body.hex() == probe[2]
                         and ident(body)["sha256"] == probe[3] and probe[5] == matched,
                         "reported actual payload bytes and target identity")
                    certified = certified and int(probe[4]) >= (1 << 141) and matched
                if row[label]:
                    need(row[label+"_certified"] is certified, "reported exact integer margin conjunction")
            need(row["solver_stop"] in stops and len(row["solver_slots"]) == 25
                 and all(type(row[k]) is int for k, _ in fields)
                 and all(type(row[k]) is int for k in ("active_multiplier_peak", "active_multipliers")),
                 "complete finite-work diagnostic types")
            n, sweeps = row["groups_visited"], row["sweeps_completed"]
            scored, calls = row["slot_batches_scored"], row["slot_batch_calls"]
            whole, tail = divmod(scored, 24)
            call_whole, call_tail = divmod(calls, 24)
            expected_groups = whole*369+sum(batch_sizes[:tail])
            expected_words = 257*(call_whole*369+sum(batch_sizes[:call_tail]))
            largest = max(batch_sizes[:min(calls, 24)], default=0)
            need(0 <= scored <= calls <= 1536 and calls <= scored+1
                 and 0 <= n == expected_groups <= 23616
                 and 0 <= sweeps <= 64 and sweeps <= whole <= sweeps+1
                 and row["constraints_scanned"] == n*179-scored
                 and row["batched_score_words"] == expected_words <= 6069312
                 and type(row["max_batch_size"]) is int and row["max_batch_size"] == largest <= 25
                 and 24 <= row["geometry_dot_calls"] <= 300
                 and 0 <= row["dual_block_changes"] <= row["dual_block_visits"] <= n
                 and row["paired_block_solves"]+row["single_block_solves"] == row["dual_block_visits"]
                 and 0 <= row["degenerate_pair_fallbacks"] <= row["single_block_solves"]
                 and row["box_projection_calls"] == 2*row["dual_block_changes"]
                 and row["paired_block_solves"] <= row["nnqp_candidates_compared"] <= 5*row["paired_block_solves"]
                 and 0 <= row["active_multipliers"] <= row["active_multiplier_peak"]
                     <= min(66027, 2*row["dual_block_changes"])
                 and 0 <= row["reconstruction_groups_completed"] <= 369
                 and 0 <= row["reconstruction_support_entries"] <= row["active_multipliers"]
                 and type(row["dual_reconstruction_completed"]) is bool,
                 "bounded scored wavefront prefix, not the old position-major prefix")
            stage = row["solver_stage"]
            need(stage in ("setup", "sweeps", "reconstruction", "completed_reconstruction"),
                 "finite solver stage")
            if stage == "setup":
                need(calls == scored == n == sweeps == 0
                     and row["setup_cpu_seconds_f64_bits"] is None
                     and row["setup_wall_seconds_f64_bits"] is None,
                     "setup may stop before the first wavefront")
            else:
                need(row["geometry_dot_calls"] == 300
                     and hx(row["setup_cpu_seconds_f64_bits"], 16)
                     and hx(row["setup_wall_seconds_f64_bits"], 16),
                     "all setup and geometry included in the same solver clock")
            if stage in ("setup", "sweeps"):
                need(row["reconstruction_groups_completed"] == row["reconstruction_support_entries"] == 0
                     and row["dual_reconstruction_completed"] is False,
                     "no reconstruction before the sweep loop finishes")
            need(row["dual_reconstruction_completed"] is (stage == "completed_reconstruction"),
                 "stage and reconstruction observation agree")
            updates = 0
            for position, slot in enumerate(row["solver_slots"]):
                active = 3*sum(position <= length for length in lengths)
                visited = whole*active+sum(position in positions for positions in batch_positions[:tail])
                need(len(slot) == 5 and slot[:3] == [position, active, visited]
                     and type(slot[3]) is int and 0 <= slot[3] <= visited and hx(slot[4], 16),
                     "every slot has the exact scored view prefix")
                updates += slot[3]
            need(updates == row["dual_block_changes"]
                 and all(hx(row[k], 16) for k in ("solver_cpu_seconds_f64_bits", "solver_wall_seconds_f64_bits",
                     "total_repair_cpu_seconds_f64_bits", "total_repair_wall_seconds_f64_bits"))
                 and row["repair_cost_included_in_worker_total"] is True
                 and type(row["applied"]) is bool, "nonadditive repair cost observation")
            if row["solver_stop"] == "completed_fixed_sweeps":
                need(sweeps == 64 and n == 23616 and row["constraints_scanned"] == 4225728,
                     "all declared fixed sweeps completed")
            if row["solver_stop"] in complete_stops:
                need(1 <= sweeps <= 64 and n == 369*sweeps
                     and row["dual_reconstruction_completed"] is True
                     and row["reconstruction_groups_completed"] == 369
                     and row["reconstruction_support_entries"] == row["active_multipliers"]
                     and hx(row["multiplier_support_sha256"], 64)
                     and all(hx(row[k], 16) for k in ("generation_edit_norm_f64_bits",
                         "dual_reconstruction_max_abs_f64_bits", "dual_reconstruction_tolerance_f64_bits",
                         "boxed_dual_f64_point_bits")), "complete point reconstruction, not a dual certificate")
            stops[row["solver_stop"]] += 1
            if row["applied"]:
                need(row["solver_stop"] in complete_stops
                     and row["all_parameters_in_box"] is True and row["radius_passed_exact_f32"] is True
                     and 0 <= int(row["edit_squared_integer_units_2pow_minus298"]) <= (64 << 298)
                     and int(row["radius_squared_integer_bound"]) == (64 << 298)
                     and row["edited_words_compared"] == 109225 and row["unchanged_tail_exact"] is True
                     and row["nontext_parameters_unchanged"] is True and row["after_certified"] is True
                     and row["certified_retained_text_paths_per_context"] == 57
                     and row["root_certificate_is_not_full_tree_acceptance"] is True
                     and len(row["after"]) == 24 and row["fallback"] is None,
                     "reported combined bounded F32 three-view certificate")
                applied += 1
            else:
                need(row["rejection"] in reasons and row["fallback"] == "unchanged soft candidate"
                     and (row["solver_stop"] in complete_stops
                          or row["rejection"] == row["solver_stop"]),
                     "finite noncertificate keeps soft proposal; no infeasibility conclusion")
            for name in counts:
                counts[name] += row[name]
    for name, field in fields:
        need(verification[field] == counts[name], "verification / one proposal counts")
    need(verification["proposal_solver_stops"] == stops
         and verification["proposal_repairs_applied"] == applied
         and verification["proposal_repairs_rejected"] == 1-applied, "all sparse repair outcomes")
    return {"counts": counts, "solver_stops": stops, "applied": applied, "rejected": 1-applied,
            "soft_checkpoint_absent_external_norm_replay_not_claimed": True,
            "full_logits_and_private_features_absent_external_margin_replay_not_claimed": True,
            "repair_cpu_is_subset_of_worker_cpu": True}


def inspect_child(A, calculation, bank_sha, continuation_spec):
    caps = output_schedule()
    raw_files = A.inventory(calculation, 115, TOTAL-PARENT_RESERVE, 4 << 20)
    need(set(raw_files) == set(caps) and all(len(raw_files[n]) <= caps[n] for n in caps), "exact complete output namespace")
    v, manifest = A.parse(raw_files["verification.json"]), A.parse(raw_files["ARTIFACT_MANIFEST.json"])
    expected = {n: {"name": n, **ident(b)} for n, b in raw_files.items() if n != "ARTIFACT_MANIFEST.json"}
    listed = {item["name"]: item for item in manifest["files"]}
    need(len(listed) == len(manifest["files"]) and listed == expected
         and manifest["schema"] == "neural-media-artifact-manifest-policy-fixed-generator-v1"
         and manifest["verification_sha256"] == ident(raw_files["verification.json"])["sha256"]
         and manifest["total_before_manifest"] == sum(x["bytes"] for x in listed.values())
         and manifest["output_cap"] == TOTAL, "complete original child artifact manifest")
    need(v["schema"] == "natural-neural-media-policy-fixed-generator-v1" and v["completed"] is True
         and v["input_and_source_postcheck_passed"] is True and v["all_proposals_saved"] is True
         and v["model_parameters"] == 827123 and v["trainable_parameters"] == 827008
         and v["frozen_policy_parameters"] == 115 and v["source_manifest_sha256"] == MANIFEST_SHA
         and v["input_bank"]["manifest_sha256"] == bank_sha and v["torch_version"] == "2.14.1+cpu"
         and v["torch_threads"] == 1
         and v["initial_fusion"] == "typed-text-image-audio-video-4x768-to-4x4-v2"
         and v["proposal_count_completed"] == 1 and v["actual_tree_count"] == 32
         and v["strict_batch_count"] == 4 and v["oracle_count"] == 1 and v["full_checkpoint_count"] == 2
         and v["full_checkpoint_bytes"] == 6616984 and v["representative_payloads_saved"] == 32
         and v["canonical_tree_head_emissions"] == v["canonical_tree_byte_decodes"] == 2432
         and v["actual_head_emissions"] == 2432+v["proposal_text_head_calls"]
         and v["actual_byte_decodes"] == 2432+v["proposal_text_byte_decodes"]
         and v["proposal_lstsq_calls"] == 0 and v["proposal_private_feature_views"] == 24
         and 8 <= v["proposal_root_initial_calls"] <= 16
         and 24 <= v["proposal_text_head_calls"] == v["proposal_text_byte_decodes"] <= 48
         and v["actual_policy_calls"] == 288 and v["exact_leaf_scores"] == 2336
         and v["trajectory_sampling_rng_calls"] == v["large_encoder_new_forward_calls_in_worker"] == 0,
         "complete fixed training work")
    need(all(v[k] is False for k in ("foundation_encoder_trained", "pretrained_decoder_used",
         "natural_population_improvement_established", "full_neural_global_optimality_established",
         "deployment_accepted")), "preserved scientific scope")
    need([(r["arm"], r["round"]) for r in v["rounds"]] == [(a, i) for a in ARMS for i in range(1, ROUNDS+1)],
         "one original successor decision preserved")
    need(v["generation_contract"] == "target-free-UTF8-legal-menu-completion-v1"
         and v["utf8_language_is_not_semantic_quality"] is True
         and v["proxy_gradient_is_not_actual_byte_gradient"] is True
         and v["content_gate_scope"] == "single_joint_gated_generator_proposal"
         and v["strict_per_modality_content_gain_required"] is True
         and v["fixed_mu_contexts"] == 8 and v["fixed_mu_paths_per_context"] == 73
         and v["failure_net_reward"] == ["-1", "1"] and v["zero_mass_paths_preserved"] is True
         and v["content_summary_count"] == 4 and v["content_gate_count"] == 1
         and type(v["strict_positive_atoms"]) is int and 4 <= v["strict_positive_atoms"] <= 2336,
         "complete constrained-generation and fixed-mu work")
    load_report = A.parse(raw_files["initialization.json"])
    initial_name = "checkpoints/initial.f32le"
    proposal_name = "checkpoints/generator_joint_gated_proposal_01.f32le"
    initial, proposed = raw_files[initial_name], raw_files[proposal_name]
    need(load_report["originals"] == continuation_spec["originals"]
         and load_report["initializer_called"] is False and load_report["new_policy_search"] is False
         and load_report["original_layout_sha256_field"] == POLICY_INPUTS["baseline_checkpoint"]["sha256"]
         and load_report["derived_selected_layout_not_original"] is True
         and load_report["selected_checkpoint_sha256"] == POLICY_INPUTS["selected_checkpoint"]["sha256"]
         and load_report["selected_policy_sha256"] == POLICY_INPUTS["selected_policy"]["sha256"]
         and ident(initial) == POLICY_INPUTS["selected_checkpoint"]
         and len(proposed) == 3308492 and initial[57088:57548] == proposed[57088:57548]
         and ident(initial[57088:57548]) == POLICY_INPUTS["selected_policy"]
         and v["continuation"] == load_report and v["fresh_selected_baseline_verified"] is True
         and v["policy_parameters_unchanged"] is True and v["torch_cpu_rng_state_unchanged"] is True
         and v["parameter_initialization_rng_calls"] == 0
         and v["policy_probabilities_and_count_law_frozen"] is False,
         "full input checkpoint roundtrip and exact retained policy, not a frozen law")
    for name in (initial_name, proposal_name):
        layout = A.parse(raw_files[name.replace(".f32le", ".layout.json")])
        need(layout["sha256"] == ident(raw_files[name])["sha256"] and layout["static_output_feedback"] is False,
             "saved complete nonstatic checkpoint/layout")
    train_ids = ["P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105"]
    for row in v["rounds"]:
        decision = A.parse(raw_files[row["arm"]+"/round_%02d/decision.json" % row["round"]])
        content = row["content_gate"]
        need(decision == row and content["schema"] == "actual-completion-and-content-gate-v1"
             and content["mu_denominator"] == 584 and content["context_ids"] == train_ids
             and content["strict_per_modality_threshold"] == ["0", "1"]
             and content["selection_uses_evaluation_targets"] is False
             and row["selection_used_evaluation_targets"] is False,
             "original decision and fixed train-only content gate")
        flags = [row["gate"]["strictly_accepted"], content["content_gate_passed"],
                 content["all_candidate_paths_complete"], content["all_modalities_strictly_improved"],
                 row["ndu_and_content_passed"], row["committed"], row["ungated_control"]]
        need(all(type(x) is bool for x in flags)
             and flags[1] == (flags[2] and flags[3]) and flags[4] == (flags[0] and flags[1])
             and flags[6] is False and flags[5] == flags[4],
             "single gated intersection; no unconditional branch")
        need(row["retained_checkpoint_sha256"] == row[
             "proposed_checkpoint_sha256" if row["committed"] else "old_checkpoint_sha256"],
             "hold/commit checkpoint identity")
        need(row["old_checkpoint_sha256"] == ident(initial)["sha256"]
             and row["proposed_checkpoint_sha256"] == ident(proposed)["sha256"]
             and row["frozen_policy_sha256"] == POLICY_INPUTS["selected_policy"]["sha256"],
             "decision bound to both complete saved checkpoints")
        retained = proposal_name if row["committed"] else initial_name
        need(v["final_checkpoints"][row["arm"]] == {"name": retained, **ident(raw_files[retained])},
             "actual retained checkpoint bytes")
    bundle_count, payload_count, payload_bytes = 0, 0, 0
    tree_names = [n for n in raw_files if n.endswith(".json") and "/tree_" in n]
    need(len(tree_names) == 32, "all baseline/proposal/evaluation trees present")
    for name in tree_names:
        record = A.parse(raw_files[name])
        storage, payloads = record["payload_storage"], record["payloads"]
        bundle_name = name[:-5]+".payloads.bin"
        body = raw_files[bundle_name]
        need(record["schema"] == "neural-media-complete-tree-payload-v1"
             and record["source_record_schema"] == "neural-media-actual-tree-completion-v1"
             and record["payloads_fully_saved"] is True
             and storage["schema"] == "concatenated-codec-bytes.v1"
             and storage["bundle"] == {"name": bundle_name, **ident(body)}
             and storage["count"] == len(payloads) == len(storage["offsets"]) == 76
             and storage["deduplicated"] is False
             and all(sum(p["mode"] == mode for p in payloads) == 19
                     for mode in ("text", "image", "audio", "video")),
             "full ordered actual-media mapping, with no omitted counterfactual payload")
        cursor = 0
        for offset, payload in zip(storage["offsets"], payloads):
            size = payload["bytes"]
            need(type(offset) is int and type(size) is int and offset == cursor
                 and 0 <= size <= 32768 and cursor+size <= len(body)
                 and ident(body[cursor:cursor+size]) == {"bytes": size, "sha256": payload["sha256"]},
                 "complete mapped original codec bytes")
            cursor += size
        need(cursor == len(body), "no unclaimed payload bytes")
        bundle_count += 1
        payload_count += len(payloads)
        payload_bytes += cursor
    need(bundle_count == v["canonical_tree_payload_bundle_files"] == 32
         and payload_count == v["canonical_tree_payloads_saved"] == 2432
         and payload_bytes == v["canonical_tree_payload_bytes"] <= 2432*32768
         and v["all_canonical_tree_payloads_saved"] is True
         and v["proposal_repair_payloads_fully_saved"] is False,
         "exact complete-media output scope, not saved repair logits/outputs")
    repair = inspect_root_repairs(A, raw_files, v)
    return {"verification": ident(raw_files["verification.json"]), "child_files": len(raw_files),
            "child_output_bytes": sum(map(len, raw_files.values())), "round_decisions": 1,
            "root_text_repair": repair,
            "canonical_media": {"bundles": bundle_count, "payloads": payload_count,
                                "bytes": payload_bytes, "all_original_slices_hashed": True,
                                "media_decoding_or_rescoring_performed_by_parent": False},
            "scientific_positive_gain_required_for_execution_pass": False}


def inventory_output(out):
    found, issues, total = {}, [], 0
    for p in out.rglob("*"):
        if p.is_symlink() or (not p.is_dir() and not p.is_file()):
            issues.append(str(p.relative_to(out)))
            continue
        if p.is_dir():
            continue
        name = p.relative_to(out).as_posix()
        if len(found) >= 512:
            issues.append("file-count overflow; raw namespace retained")
            break
        size = p.stat().st_size
        total += size
        item = {"bytes": size, "sha256": None}
        try:
            item = ident(read(p, 4 << 20))
        except BaseException as exc:
            if isinstance(exc, TimeoutError):
                raise
            item["read_error"] = type(exc).__name__+": "+str(exc)[:256]
            issues.append(name)
        found[name] = item
    return found, issues, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--plan-sha256", required=True)
    ap.add_argument("--source-sha256", required=True)
    args = ap.parse_args()
    source_path = Path(__file__)
    need(source_path.is_absolute() and source_path.resolve() == source_path
         and source_path.name == "run_training_parent.py", "canonical staged parent")
    source_raw = read(source_path, 65536)
    need(ident(source_raw)["sha256"] == args.source_sha256, "externally bound parent source")
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3) and sys.flags.isolated
         and sys.dont_write_bytecode and not sys.flags.optimize
         and sys.orig_argv[1:5] == ["-I", "-B", "-u", str(source_path)], "fixed isolated file invocation")
    control, task = source_path.parent, source_path.parent.parent
    need(control.name == "control" and task.resolve() == task and Path(args.plan) == task/"RUN_BOUND.json",
         "fixed owned stage layout")
    out = task/"run_01"
    need(not out.exists() and not out.is_symlink(), "fresh single run, no retry")
    os.umask(0o077)
    out.mkdir(mode=0o700)
    report = {"schema": "hepta.neural-media.policy-fixed-generator.parent.v1", "passed": False,
              "deployment_accepted": False, "automatic_retries": 0, "child_started": False,
              "group_absent": None, "limits": LIMITS, "source_identity": ident(source_raw),
              "outer_terminal_exit_zero_required": True, "online_included": False}
    A, snapshot, phase_row = None, {}, None
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, CHILD_END-time.monotonic()))
    try:
        report["observed_resources"] = resource_state()
        A, admission_raw = load_module("typed_v2_input_admission", control/"admit_training_inputs.py", ADMISSION_SHA)
        phase, phase_raw = load_module("typed_v2_frozen_phase", control/"frozen_phase.py", PHASE_SHA)
        plan_raw = read(task/"RUN_BOUND.json", 65536)
        need(ident(plan_raw)["sha256"] == args.plan_sha256, "ROOT frozen exact input plan")
        plan = A.parse(plan_raw)
        need(set(plan) == {"schema", "task_root", "python", "runtime_lock", "bank_root", "bank_manifest",
                          "bank_result", "producer_source_manifest", "producer_sources", "origin_originals", "runtime_restoration", "limits", "policy_continuation"}
             and plan["schema"] == "hepta.neural-media.policy-fixed-generator.training-plan.v1"
             and plan["task_root"] == str(task) and plan["limits"] == LIMITS, "exact plan and unchanged limits")
        report["plan_identity"] = ident(plan_raw)
        manifest_raw = read(task/"sources/SOURCE_MANIFEST.json", 65536)
        need(ident(manifest_raw)["sha256"] == MANIFEST_SHA, "fixed policy-preserving generator source manifest")
        source_spec = A.parse(manifest_raw)["files"]
        original_bytes = {"control/run_training_parent.py": source_raw,
                          "control/admit_training_inputs.py": admission_raw, "control/frozen_phase.py": phase_raw,
                          "RUN_BOUND.json": plan_raw, "sources/SOURCE_MANIFEST.json": manifest_raw}
        for name, item in source_spec.items():
            body = A.read(A.child(task/"sources", name), 65536)
            need(A.identity(body) == {k: item[k] for k in ("bytes", "sha256", "git_blob")}, "frozen worker byte identity")
            original_bytes["sources/"+name] = body
        paths = tuple(p for p in task.rglob("*") if not p.is_relative_to(out))
        need(not any(p.is_symlink() for p in paths)
             and {p.relative_to(task).as_posix() for p in paths if p.is_file()} == set(original_bytes),
             "exact pre-materialized source/plan namespace")
        bank_root, snapshot, admission = A.admit(plan)
        need(not bank_root.is_relative_to(task) and not task.is_relative_to(bank_root)
             and all(not Path(p).is_relative_to(task) for p in snapshot), "read-only external originals")
        report["admission"] = admission
        continuation_snapshot, continuation_report = admit_continuation(A, plan["policy_continuation"], task)
        need(not set(snapshot).intersection(continuation_snapshot), "separate existing source roles")
        snapshot.update(continuation_snapshot)
        report["policy_continuation_admission"] = continuation_report
        snapshot.update({str(task/n): ident(b) for n, b in original_bytes.items()})
        remaining = CHILD_END-time.monotonic()
        need(0 < remaining <= 576, "remaining shared stage-plus-child duration")
        argv = [sys.executable, "-I", "-B", "-u", str(task/"sources/neural_media_worker.py"),
                "--bank-root", str(bank_root), "--bank-manifest-sha256", plan["bank_manifest"]["sha256"],
                "--source-manifest-sha256", MANIFEST_SHA, "--plan-sha256", args.plan_sha256,
                "--output", str(out/"calculation"),
                "--remaining-seconds", repr(remaining)]
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
                           TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
        for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                     "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
            environment[name] = "1"
        os.chdir(task)
        signal.setitimer(signal.ITIMER_REAL, 0)
        phase_row = phase.run_phase(argv, environment=environment,
            logs={"stdout": out/"child.stdout", "stderr": out/"child.stderr"}, deadline=CHILD_END, cap=32768)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, END-time.monotonic()))
        report.update(child_started="pid" in phase_row, group_absent=phase_row.get("group_absent"))
        put(out/"child_phase.json", encoded(phase_row))
        need(phase_row["complete"] and phase_row.get("group_absent") is True, "child lifecycle/resource failure")
        report["child_result"] = inspect_child(A, out/"calculation", plan["bank_manifest"]["sha256"],
                                                plan["policy_continuation"])
        report["passed"] = True
    except BaseException as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    finally:
        signal.setitimer(signal.ITIMER_REAL, max(0.001, END-time.monotonic()))
        if A is not None and snapshot:
            try:
                A.unchanged(snapshot)
                report["all_admitted_originals_after_verified"] = True
            except BaseException as exc:
                if isinstance(exc, TimeoutError):
                    raise
                report.update(passed=False, original_postcheck_error={"type": type(exc).__name__, "message": str(exc)[:1000]})
    artifacts, issues, total = inventory_output(out)
    if issues:
        report.update(passed=False, inventory_issues=issues)
    allowed = {"child.stdout", "child.stderr", "child_phase.json"} | {"calculation/"+n for n in output_schedule()}
    if not set(artifacts) <= allowed:
        report.update(passed=False, unexpected_output_namespace=True)
    if total > TOTAL-131072:
        report.update(passed=False, output_cap_exceeded=True)
    if time.monotonic() >= END:
        report.update(passed=False, absolute_deadline_exceeded=True)
    usage = {n: resource.getrusage(k) for n, k in (("self", resource.RUSAGE_SELF), ("reaped_children", resource.RUSAGE_CHILDREN))}
    report["usage_before_publication"] = {n: {"user_cpu_seconds": u.ru_utime, "system_cpu_seconds": u.ru_stime,
        "cpu_seconds": u.ru_utime+u.ru_stime, "maxrss_bytes": u.ru_maxrss*1024} for n, u in usage.items()}
    report.update(aggregate_cpu_seconds=sum(u.ru_utime+u.ru_stime for u in usage.values()),
                  cpu_limit_scope="per process 480/481; no aggregate 480-second CPU claim",
                  peak_RSS_values_not_additive=True, elapsed_before_publication=time.monotonic()-START,
                  output_bytes_before_parent_records=total, external_collection_reserve_bytes=131072,
                  normal_error_prefix_retained=True, hard_kill_may_prevent_final_receipt=True)
    receipt = encoded(report)
    index = encoded({"schema": "hepta.neural-media.policy-fixed-generator.parent-artifacts.v1",
                     "files": dict(artifacts, **{"parent_receipt.json": ident(receipt)}),
                     "manifest_excludes_itself": True, "external_input_and_source_originals_excluded": True}, 131072)
    need(total+len(receipt)+len(index)+131072 <= TOTAL, "whole output including external receipt reserve")
    put(out/"parent_receipt.json", receipt)
    put(out/"ARTIFACT_MANIFEST.json", index)
    passed = report["passed"] and time.monotonic() < END
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"passed": passed, "deployment_accepted": False, "task": str(task),
                      "parent_receipt": ident(receipt), "artifact_manifest": ident(index)}), flush=True)
    return 0 if passed and time.monotonic() < END else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({"parent_failed": type(error).__name__, "reason": str(error)[:1000],
                          "raw_prefix_preserved": True, "automatic_retries": 0}), flush=True)
        raise SystemExit(1)
