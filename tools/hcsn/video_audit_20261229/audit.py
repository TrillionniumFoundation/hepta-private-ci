"""Check the public video pilot. Optional pixel replay needs one explicit licensed subset."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from pixels import LAST, MANIFEST, MEAN, SHA, SPLITS, bounded, psnr, replay, require, sha

PINS = "fee58e9a1152afd9d109c442b84eee47dbcdff2311cae90211a779f0f754169e"
PIXELS = "2d1bc672c89e428fcf3469e73ae8954aa36dc62d5e0b522513d3f03997d2cec6"
DOC = "research/hcsn_video_audit_20261229"
RUN = "actual/"
RESULTS = RUN + "results/"
PREP = "data_qualification_v1/PREPARE_READBACK_RECEIPT.json"


def identity(blob):
    return dict(bytes=len(blob), sha256=sha(blob))


def pinned(path, spec):
    blob = bounded(path, 200000)
    git = hashlib.sha1(b"blob %d\x00" % len(blob) + blob).hexdigest()
    require(spec == dict(**identity(blob), git_blob=git), "public source mismatch")
    return blob


def sources(repo, docs, video_only):
    raw = bounded(docs / "PINS.json", 10000)
    require(sha(raw) == PINS, "invalid pins")
    p = json.loads(raw)
    folder = repo / p["folder"]
    # The single public run subdirectory is aliased to actual/ in the pins.
    [run] = [q for q in folder.glob("actual_*_v1") if q.is_dir() and not q.is_symlink()]
    items = {k: pinned(run / k[len(RUN):] if k.startswith(RUN) else folder / k, spec)
             for k, spec in p["files"].items()}
    if not video_only:
        for k, spec in p["dependencies"].items():
            pinned(repo / k, spec)
    return p, items


def bind(p, items):
    js = {k: json.loads(v) for k, v in items.items() if k.endswith(".json")}
    a = js[RESULTS+"AGGREGATE.json"]
    partial = js[RESULTS+"AGGREGATE.partial.json"]
    freeze = js[RUN+"SOURCE_FREEZE.json"]
    plan = js["data_qualification_v1/VIDEO_RUN_FREEZE_V1.json"]
    receipt = js[PREP]
    orig = js[RUN+"RUN_RECEIPT.json"]
    old = js[RUN+"INDEPENDENT_REVIEW.json"]
    require(a["completed"] is True and partial["completed"] is False and
            a["runs"] == partial["runs"] and a["source"] == partial["source"], "partial vs final")
    require(a["source"]["capture_disjoint"] and plan["configuration"]["split_captures"] == SPLITS
            and plan["configuration"]["free_running"] and
            a["configuration"] == dict(batch=8, eval_every=50, lr=.001, seed=2973, steps=100, threads=2),
            "protocol")
    for name, v in plan["frozen_candidate_files"].items():
        require(v["bytes"] == len(items[name]) and v["sha256"] == receipt["source_identities"][name]
                == sha(items[name]), "candidate")
    require(plan["source_candidate_sha256"] == receipt["source_candidate_sha256"]
            == sha(items["VIDEO_SOURCE_CANDIDATE.json"]), "candidate digest")
    require(receipt["archive_sha256"] == SHA == a["subset_sha256"] == old["subset_sha256"] ==
            freeze["private_subset_identity"]["sha256"] == orig["private_subset_identity"]["sha256"],
            "subset binding")
    q = plan["data_qualification"]
    require(sha(items[PREP]) == q["receipt_sha256"] and q["subset_manifest_sha256"] == MANIFEST
            == receipt["manifest_sha256"], "preparation binding")
    refs = orig["source_identities"]
    require(len(refs) == 15 and refs == freeze["source_identities"], "source count")
    for k, v in refs.items():
        rel = k.removeprefix("science_repo/")
        if rel.startswith(p["folder"] + "/"):
            expected = identity(items[rel[len(p["folder"])+1:]])
        else:
            spec = p["dependencies"][rel]
            expected = {t: spec[t] for t in ("bytes", "sha256")}
        require(v == expected, "frozen inputs")
    require(old["aggregate_identity"] == identity(items[RESULTS+"AGGREGATE.json"]) and
            old["original_run_receipt_identity"] == identity(items[RUN+"RUN_RECEIPT.json"]) and
            old["baselines"] == a["baselines"] and old["review_source_sha256"] ==
            sha(items[RUN+"review_saved_results_v2.py"]), "upstream review binding")
    failure = js[RUN+"audit_failure_v1/AUDIT_FAILURE.json"]
    require(failure["exit_code"] != 0 and not failure["scientific_results_changed"] and
            failure["source_sha256"] == sha(items[RUN+"audit_failure_v1/review_saved_results.py"]) and
            old["audit_passed"] and not old["science_and_qualification_passed"] and
            old["original_failure_preserved"], "audit correction")
    phases = orig["phase_results"]
    codes = {k: r["exit_code"] for k, r in phases.items()}
    require(codes == dict(train=0, qualify_hcsn_state=1, qualify_mlp=1) and
            not any(r["timed_out"] for r in phases.values()) and not orig["execution_passed"] and
            phases == old["phase_results"] and orig["scientific_elapsed_seconds"] <
            plan["compute_contract"]["scientific_wall_seconds"], "phase status")
    for version in (1, 2):
        entry = js[f"{RUN}compute_attempts/cloud_v{version}/plan.result.json"]
        require(entry["exit_code"] == 2 and entry["scientific_execution_started"] is False, "plan")
    art = js[RUN+"ARTIFACT_REVIEW.json"]
    require(art["passed"] and art["all_frozen_source_bytes_exact"] and not art["original_execution_passed"]
            and art["original_outer_exit_code"] == 1, "artifacts")
    return js, dict(phase_exit_codes=codes, scientific_seconds=orig["scientific_elapsed_seconds"],
                    training_runs_added=0, frozen_inputs=15, upstream_audit_corrected=True,
                    upstream_execution_passed=False, aggregate_sha256=sha(items[RESULTS+"AGGREGATE.json"]))


def batch_schedule():
    """Integer sampler replay for the fixed small range, checked against both receipts."""
    import random
    import struct
    x = [12973]
    for i in range(1, 624):
        t = x[-1]
        x.append((1812433253 * (t ^ (t >> 30)) + i) & 0xffffffff)
    g = random.Random(0)
    g.setstate((3, tuple(x + [624]), None))
    indices = [g.getrandbits(32) % 68 for _ in range(800)]
    digest = sha(struct.pack("<800q", *indices))
    count = [indices.count(k) for k in range(68)]
    return dict(batch_sha256=digest, distinct_windows=68-count.count(0),
                presentations_per_window_min=min(count), presentations_per_window_max=max(count),
                distinct_target_frames=len({(j//17, j%17+h) for j in indices for h in range(4,8)}))


def check_metrics(row, split):
    require(row["windows"] == 34 and row["frames"] == 136 and row["pixels"] == 417792,
            "RGB scalar count")
    cap = row["per_capture"]
    require(sorted(cap) == sorted(SPLITS[split]) and all(v["windows"] == 17 for v in cap.values()),
            "capture weights")
    hor = row["per_horizon"]
    require([v["horizon"] for v in hor] == [1, 2, 3, 4], "horizons")
    mse = row["mse"]
    for score in [row] + hor:
        require(abs(score.get("psnr_from_mse_db", score.get("psnr_from_global_mse_db")) -
                    psnr(score["mse"])) < 1e-12, "PSNR")
    require(abs(sum(v["mse"] for v in cap.values())/2 - mse) < 1e-14 and
            abs(sum(v["mse"] for v in hor)/4 - mse) < 1e-14 and
            0 <= row["mae"]**2 <= mse+1e-14 <= row["mae"]+2e-14, "averaging")
    a = row["predicted_temporal_mean_absolute_delta"]
    b = row["target_temporal_mean_absolute_delta"]
    require((a-b)**2 <= row["temporal_delta_mse"] + 1e-14, "temporal inequality")


def compare(a, b, gaps, key=""):
    if isinstance(a, dict):
        require(a.keys() == b.keys(), "metric set")
        for k, v in a.items():
            compare(v, b[k], gaps, k)
    elif isinstance(a, list):
        require(len(a) == len(b), "metric rows")
        for x, y in zip(a, b):
            compare(x, y, gaps, key)
    else:
        gap = abs(a-b)
        if key in ("windows", "pixels", "frames", "horizon"):
            kind, tol = "counts_and_indices", 0
        elif "psnr" in key:
            kind, tol = "psnr_db", 1e-12
        else:
            kind, tol = "normalized", 1e-14
        require(gap <= tol, "baseline discrepancy")
        gaps.setdefault(kind, []).append(gap)


def baseline_check(js, artifact):
    a = js[RESULTS+"AGGREGATE.json"]
    require(artifact["archive_sha256"] == SHA and artifact["checked_frames"] == 192 and
            artifact["checked_members"] == 6, "pixel verification")
    gaps = {}
    for split, pairs in a["baselines"].items():
        cert = artifact["certificate"][split]
        for kind, row in pairs.items():
            check_metrics(row, split)
            compare(cert[kind]["score"], row, gaps)
            require(abs(sum(cert[kind]["decomposition"].values()) - row["mse"]) < 1e-14,
                    "baseline decomposition")
        exact = cert["unrounded_last"]
        require(exact["denominator"] == 417792*255**2 and
                sum(exact["sse_by_horizon"])/exact["denominator"] == exact["mse"] and
                abs(exact["mse"]-pairs[LAST]["mse"]) <= 2**-23+2**-48, "integer certificate")
    return {k: dict(fields=len(v), max_abs_gap=max(v)) for k, v in gaps.items()}


def positive(vals):
    return all(math.isfinite(v) and v > 0 for v in vals)


def gradients(receipt):
    vals = receipt["squared_l2_by_group"]
    ok = (len(vals) == 3 and positive(vals.values()) and not receipt["inactive_with_gradient"]
          and not receipt["missing_or_nonfinite_active"])
    require(receipt["passed"] is ok, "gradient status")
    return ok


def assess_gates(q, cfg):
    d, changes = q["diagnostics"], q["trained_parameter_changes"]
    group = changes["active_squared_l2_by_group"]
    moved = len(group) == 3 and positive(group.values())
    frozen = all(v == 0 for v in changes["inactive_squared_l2_by_tensor"].values())
    require(moved == changes["all_active_groups_updated"] and frozen == changes["inactive_unchanged"],
            "movement status")
    hcsn = q["kind"] == "hcsn_state"
    chunk = d["hcsn_context_chunking_state_max_abs_error"]
    feedback = q["first_generated_frame_gradient_from_later_frames_squared_l2"]
    inp = q["input_gradient_squared_l2"]
    parts = q["actual_context_frame_gradient_squared_l2"]
    require(len(parts) == 4 and abs(math.fsum(parts)-inp) <= 1e-14*inp and
            (chunk is None) != hcsn and q["temporal_diagnostics_are_not_quality_gates"],
            "fixed probe")
    gates = dict(
        active_gradients=gradients(q["active_gradient_receipt"]),
        nonzero_actual_path_derivatives=positive([inp, q["encoded_gradient_squared_l2"],
                                                  *q["actual_initial_state_gradient_squared_l2"]]),
        selected_checkpoint_trained=(cfg["selected_step"] > 0 and cfg["steps_executed"] == 100 and moved),
        inactive_parameters_unchanged=frozen,
        independent_reload=max(d["independent_reload_max_abs_error"],
                               d["initial_state_reference_max_abs_error"]) <= 1e-6,
        state_only_generator=max(d["state_only_rollout_max_abs_error"],
                                 d["first_frame_state_decode_max_abs_error"]) <= 1e-6,
        swap_intervention=(d["swap_matches_donor_output_max_abs_error"] <= 1e-6 and
                           d["swapped_output_max_abs_change"] > 1e-7),
        zero_intervention=(d["zero_initial_state_across_input_output_spread"] <= 1e-6 and
                           d["zero_output_max_abs_change"] > 1e-7),
        actual_input_intervention=min(d["full_context_reverse_state_change"],
                                      d["full_context_reverse_output_change"]) > 1e-7,
        no_future_target_path=(d["future_target_replacement_output_error"] == 0 and
                               d["future_target_input_gradient_max_abs"] == 0),
        hcsn_chunk_state_contract=(not hcsn or chunk <= 2e-6),
        hcsn_predicted_frame_feedback=(not hcsn or positive([feedback])),
    )
    # Only the original execution could check every saved state and output for finiteness.
    require(q["gates"]["finite_actual_path"] is True and
            q["gates"] == dict(gates, finite_actual_path=True) and q["passed"] == all(gates.values()),
            "qualification mismatch")
    return dict(failed=sorted(k for k in gates if not gates[k]), finite_status_receipt_only=True,
                hcsn_specific_gates_applicable=hcsn, input_probe_gradient_squared_l2=parts,
                last_frame_gradient_energy_fraction=parts[-1]/inp if inp else None,
                earlier_three_reorder_max=d["earlier_three_frames_reordered_output_change"],
                full_reverse_max=d["full_context_reverse_output_change"],
                feedback_gradient_squared_l2=feedback, active_parameter_delta_squared_l2=group)


def costs(kind, params):
    active = sum(v["parameters"] for v in params["tensors"] if v["trainable"])
    size = sum(v["parameters"] for v in params["tensors"])
    if kind == "hcsn_state":
        expected = 97*32 + 8*33*32 + 129*64 + 65*3072
        inactive = 2*33*32
        mac = (128+3*32)*(96*32 + 8*32*32) + 4*(128*64 + 64*3072)
        inert = 224*2*32*32
    else:
        expected = 12289*14 + 15*14 + 15*3072
        inactive = inert = 0
        mac = 12288*14 + 4*(14*14 + 14*3072)
    require(size == expected == params["allocated_parameters"] and
            active == size-inactive == params["active_parameters"] and
            mac == params["dense_forward_macs_per_context_and_four_outputs"] and
            inert == params["inactive_terminal_gate_out_macs"], "architecture counts")
    return dict(active=active, allocated=size, dense_macs=mac, inactive_dense_macs=inert)


def bound(normal, anchor):
    # e_h = prediction error. The nonzero eigenvalues of the four-node path Laplacian
    # are 2-sqrt(2), 2, 2+sqrt(2). The temporal metric averages over 3 differences.
    loss = normal["mse"]
    change = normal["temporal_delta_mse"]
    high = min(loss, 3*change/(4*(2-math.sqrt(2))))
    low = 3*change/(4*(2+math.sqrt(2)))
    common = loss-high
    anchor_total = anchor["score"]["mse"]
    anchor_common = anchor["decomposition"]["common_four_frame_mse"]
    require(0 <= low <= high <= loss and loss > anchor_total, "bound domain")
    return dict(common_four_frame_mse_lower=common, common_four_frame_mse_upper=loss-low,
                total_error_common_fraction_lower=common/loss,
                centered_mse_lower=low, centered_mse_upper=high,
                common_excess_over_last_lower=common-anchor_common,
                common_fraction_of_excess_lower=(common-anchor_common)/(loss-anchor_total),
                mse_distance_to_last_input_lower=(math.sqrt(loss)-math.sqrt(anchor_total))**2)


def run_checks(js, items, artifact, idx, batch):
    kind = ("hcsn_state", "mlp")[idx]
    a = js[RESULTS+"AGGREGATE.json"]
    report = a["runs"][idx]
    cfgpath = RESULTS+kind+".config.json"
    qpath = RESULTS+kind+".qualification.json"
    q, cfg = js[qpath], js[cfgpath]
    review = js[RUN+"INDEPENDENT_REVIEW.json"]["runs"][idx]
    orig = js[RUN+"RUN_RECEIPT.json"]["qualifications"][kind]
    require(all(review[k] == v for k, v in report.items()) and q == review["qualification"] and
            identity(items[qpath]) == review["qualification_identity"], "review copy")
    require(report["kind"] == q["kind"] == cfg["kind"] == kind and
            q["input_tensor_sha256"] == artifact["graph_probe_inputs_sha256"] and
            q["configuration_sha256"] == sha(items[cfgpath]) == orig["config_sha256"] ==
            report["config"]["sha256"] and q["reference_sha256"] == report["reload_reference"]["sha256"] and
            SHA == q["subset_sha256"] == cfg["subset_sha256"] and q["passed"] is orig["passed"] is False and
            q["checkpoint_sha256"] == cfg["checkpoint"]["sha256"] ==
            orig["checkpoint_sha256"] == report["checkpoint"]["sha256"] and
            q["trained_parameter_changes"] == report["selected_parameter_changes"], "run bindings")
    require(gradients(report["first_update_gradient"]) and cfg["steps_executed"] == 100 and
            cfg["seed"] == 2973 == report["seed"] and batch["batch_sha256"] == report["training_batch_index_sha256"]
            and report["train_window_presentations"] == 800 and report["train_target_frames"] == 3200 and
            report["train_rgb_target_values"] == 9830400, "training accounting")
    history = report["validation_history"]
    require([r["step"] for r in history] == [0, 50, 100], "steps")
    val = [r["validation"]["mse"] for r in history]
    step = history[val.index(min(val))]["step"]
    require(step == report["selected_step"] == cfg["selected_step"], "checkpoint")
    for row in history:
        check_metrics(row["validation"], "validation")
    for row in report["test"].values():
        check_metrics(row, "test")
    gate = assess_gates(q, cfg)
    require(gate["failed"] == review["failed_gates"], "gate list")
    private = review["private_tensor_serialization"]
    unit = 34*4*3072*4
    require(private["actual_torch_storage_sizes"] == [2*unit, unit, unit, unit] and
            private["logical_first_eight_payload_bytes"] == 8*4*3072*4*5 and
            private["file_bytes"] == report["private_test_outputs"]["bytes"] > 4194304,
            "storage accounting")
    obs = report["test"]["normal"]
    other = report["test"]
    last = artifact["certificate"]["test"][LAST]
    train = artifact["certificate"]["test"][MEAN]
    ratio = obs["mse"]/last["score"]["mse"]
    swap = other["cyclic_swapped_initial_state"]["mse"] - obs["mse"]
    zero = other["zero_initial_state"]["mse"] - obs["mse"]
    require(abs(ratio-review["normal_mse_ratio_to_last_frame"]) <= 1e-12 and
            swap == review["swapped_minus_normal_mse"] and zero == review["zero_minus_normal_mse"],
            "test comparison")
    return dict(cost=costs(kind, report["parameters"]), validation_mse_steps_0_50_100=val,
                selected_step=step, gates=gate, normal_test_mse=obs["mse"], ratio_to_last=ratio,
                test_mse_minus_training_mean=obs["mse"]-train["score"]["mse"],
                test_swap_minus_normal=swap, test_zero_minus_normal=zero,
                temporal_delta_mse=obs["temporal_delta_mse"],
                bounds_from_upstream_scores=bound(obs, last), train_validation_s=report["train_and_validation_seconds"],
                reported_private_test_artifact_bytes=private["file_bytes"])


def audit(p, items, artifact):
    js, status = bind(p, items)
    fields = baseline_check(js, artifact)
    batch = batch_schedule()
    h, m = [run_checks(js, items, artifact, i, batch) for i in range(2)]
    return dict(schema="hcsn.davis.audit.1", commit=p["commit"], upstream=status,
                aggregate_gap_vs_pixel_replay=fields, training_schedule=batch,
                hcsn_state=h, mlp=m, wall_ratio=h["train_validation_s"]/m["train_validation_s"],
                dense_ratio=h["cost"]["dense_macs"]/m["cost"]["dense_macs"],
                old_model_or_prediction_files_read=False, learned_pixel_scores="upstream receipts only",
                same_layer_ideal_memory_bound_after_rows={str(k): math.exp(-.5*.05*k) for k in (32, 64, 96)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True, help="upstream root at the pinned commit")
    ap.add_argument("--docs", type=Path, default=Path(DOC))
    ap.add_argument("--video-only", action="store_true", help="skip four common source files outside the video folder")
    ap.add_argument("--rgb", type=Path, help="explicit licensed local RGB32 archive to recompute scores")
    args = ap.parse_args()
    p, items = sources(args.repo, args.docs, args.video_only)
    raw = bounded(args.docs / "PIXELS.json", 12000)
    require(sha(raw) == PIXELS, "pixel certificate")
    artifact = json.loads(raw)
    if args.rgb is not None:
        live = replay(args.rgb, json.loads(items[PREP]), json.loads(items[RESULTS+"AGGREGATE.json"])["source"])
        compare(artifact["certificate"], live["certificate"], {})
        for k in ("archive_sha256", "checked_frames", "checked_members", "graph_probe_inputs_sha256"):
            require(artifact[k] == live[k], "replay identity")
    print(json.dumps(audit(p, items, artifact), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, IndexError) as err:
        raise SystemExit("audit rejected (" + type(err).__name__ + ")") from None
