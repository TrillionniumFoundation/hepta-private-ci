"""Single audited module-path replay; upstream scientific functions are unchanged."""
from __future__ import annotations
import argparse, dataclasses, json, math, os, pathlib, sys, time, traceback
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import once_common as C

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--config-sha256", required=True)
    ap.add_argument("--deadline", type=float, required=True)
    args = ap.parse_args()
    started = time.monotonic()
    C.need(math.isfinite(args.deadline) and 0 < args.deadline-started <= C.SUCCESS_S,
           "invalid absolute worker deadline")
    c, config_desc, review = C.config_load(args.config, args.config_sha256)
    C.runtime_verify(c)
    root = pathlib.Path(c["execution_root"])
    C.need(root.is_dir() and (root/"OWNER_INTENT.json").is_file(), "owner intent absent")
    out = root/"outputs"
    out.mkdir(mode=0o700)
    C.fsync_dir(root)
    counts = {"host_forward_attempts": 0, "host_forward_returns": 0, "host_forward_rows_returned": 0,
              "replay_entry_attempts": 0, "replay_returns": 0,
              "checkpoint_save_attempts": 0, "checkpoint_save_returns": 0}
    events = (out/"FORWARD_EVENTS.jsonl").open("x", encoding="utf-8")
    result_desc = None
    failure = None
    base_integrity = {"before": None, "after_replay": None, "after_readout": None}
    try:
        frozen, roles, _ = C.verify_inputs(c["input_freeze"])
        C.need(frozen["layout"] == c["layout"], "input layout mismatch")
        C.need(frozen.get("complete_input_closure") is True, "input closure not qualified")
        repo = pathlib.Path(c["layout"]["repository_root"])
        hf = pathlib.Path(c["layout"]["hf_root"])
        raw = pathlib.Path(c["layout"]["scan_raw_root"])
        inst = hf/"weights"/"instances"/"ncc5c260f"
        sess = hf/"records"/"sessions"/"s9be29c2c302e4daa"
        for role, path in (("base_npz", inst/"model.npz"), ("forward", inst/"forward.py"),
                           ("final_program", sess/"final"/"centroid_meanrow_floor.py")):
            C.need(roles[role]["path"] == str(path), "role path mismatch: "+role)
        C.need(roles["final_program"]["sha256"] == C.PROGRAM_SHA and
               roles["forward"]["sha256"] == c["forward_sha256"], "program/forward identity")
        sys.path.insert(0, str(repo))
        import numpy as np
        C.need(np.__version__ == c["numpy_version"], "NumPy version mismatch")
        from weightcode.baselines.instance_io import load_instance
        from weightcode.common.identity import params_sha256, save_params
        from weightcode.examples.scan import test_rows
        from weightcode.examples.replay import replay_session, recorded_experience_sha256
        from weightcode.harness.seqskill import scan_experience
        from weightcode.evalkit import scanskill as K
        from weightcode.sandbox.program import UnisolatedRunner
        C.need(time.monotonic() < args.deadline, "deadline before model load")
        instance = load_instance(inst)
        C.need(instance.params_sha256 == c["parent_canonical_sha256"], "base canonical identity")
        base_integrity["before"] = params_sha256(instance.params)
        original_forward = instance.forward
        base = instance.params
        child = None
        phase = "experience"
        forwarded = []

        def counted_forward(params, x):
            nonlocal child
            tag = ("base" if set(params) == set(base) and
                   all(params[k] is base[k] for k in base) else
                   "child" if child is not None and set(params) == set(child) and
                   all(params[k] is child[k] for k in child) else None)
            C.need(tag is not None, "unregistered parameter object")
            C.need(time.monotonic() < args.deadline, "deadline before forward")
            event = {"index": counts["host_forward_attempts"], "phase": phase, "parameters": tag,
                     "rows": len(x), "shape": list(x.shape)}
            C.json_event(events, {"event": "forward_intent", **event})
            counts["host_forward_attempts"] += 1
            value = original_forward(params, x)
            counts["host_forward_returns"] += 1
            counts["host_forward_rows_returned"] += len(x)
            forwarded.append(event)
            C.json_event(events, {"event": "forward_return", **event,
                                 "output_shape": list(value.shape)})
            return value

        instance = dataclasses.replace(instance, forward=counted_forward)
        new, old = test_rows(raw, instance.private)
        C.need(len(new["x"]) == 2568 and len(old["x"]) == 1000, "test sizes")
        experience = scan_experience(instance)
        C.need(experience[1]["n_prim"] == 1 and experience[1]["n_old"] == 64,
               "experience sizes not 1+64")
        C.need(experience[1]["content_sha256"] == recorded_experience_sha256(sess) == C.EXPERIENCE_SHA,
               "recorded experience mismatch")
        C.need(args.deadline-time.monotonic() > 310.0, "insufficient time for original 300s program cap")
        counts["replay_entry_attempts"] += 1
        C.json_event(events, {"event": "replay_entry_intent", "attempt": 1})
        runner = UnisolatedRunner(python=pathlib.Path(sys.executable),
                                  memory_bytes=C.PROGRAM_AS, threads=4)
        replay = replay_session(instance, sess, C.PROGRAM_SHA, C.CHILD_SHA,
                                runner, out/"replay", experience=experience, wall_s=300.0)
        counts["replay_returns"] += 1
        C.json_event(events, {"event": "replay_return", "child_sha256": replay.child_sha256,
                             "exact": replay.exact})
        base_integrity["after_replay"] = params_sha256(base)
        C.need(base_integrity["after_replay"] == base_integrity["before"], "parent mutated by replay")
        C.need(replay.exact and replay.child_sha256 == C.CHILD_SHA,
               "child mismatch: tests are not consumed")
        child = replay.child
        phase = "held_out"
        readout = K.scan_readout_arrays(new, old, instance.forward, base, child, 1024)
        base_integrity["after_readout"] = params_sha256(base)
        C.need(base_integrity["after_readout"] == base_integrity["before"], "parent mutated by readout")
        expected_batches = [
            ("experience","base",1),("experience","base",64),
            ("held_out","base",1024),("held_out","base",1024),("held_out","base",520),
            ("held_out","child",1024),("held_out","child",1024),("held_out","child",520),
            ("held_out","base",1000),("held_out","child",1000)]
        actual_batches = [(x["phase"],x["parameters"],x["rows"]) for x in forwarded]
        C.need(actual_batches == expected_batches, "actual forward sequence differs from frozen call path")
        C.need(counts["host_forward_attempts"] == counts["host_forward_returns"] == 10 and
               counts["host_forward_rows_returned"] == 7201, "forward counts")
        n_weights = int(sum(x.size for x in base.values()))
        C.need(n_weights == 803975 and replay.n_changed == 257, "parameter/edit counts")
        C.need(abs(readout["gain_points"] - 99.80529595015575) < 1e-9 and
               abs(readout["clean_points"]) < 1e-9, "paper summary mismatch")
        driver_path = out/"replay"/"run"/"out"/"result.json"
        driver = json.loads(driver_path.read_bytes())
        C.need(driver["status"] == "ok", "original driver report not successful")
        counts["checkpoint_save_attempts"] += 1
        saved_child = save_params(out/"child.npz", child)
        counts["checkpoint_save_returns"] += 1
        C.need(saved_child == C.CHILD_SHA, "persisted child canonical mismatch")
        _, _, post_inputs = C.verify_inputs(c["input_freeze"])
        C.source_verify(c["source_freeze"])
        summary = {
            "schema": "hepta.weightcode.scan.once-result.v1", "status": "completed",
            "execution_id": c["execution_id"], "science_key": c["science_key"],
            "config": config_desc, "input_freeze": c["input_freeze"],
            "source_freeze": c["source_freeze"], "final_review": c["final_review"],
            "prior_preparation_costs": {"descriptor": c["preparation_costs"],
                                      "record": C.preparation_costs(c["preparation_costs"])},
            "parent_integrity": base_integrity, "input_files_preserved": len(post_inputs),
            "n_weights": n_weights, "replay": replay.record, "readout": readout,
            "matches_paper": True, "counts": counts, "forward_batches": forwarded,
            "original_driver_result": {"descriptor": C.file_desc(driver_path), "record": driver},
            "program_update_count": {
                "completed": 1, "basis": "successful unchanged replay/run_update/driver control flow",
                "separately_instrumented_program_process_return": False},
            "program_internal_forward_calls": {
                "count": 10, "rows": 15195, "forward_chunks": 31,
                "basis": "bound fixed program/forward and successful unchanged update control flow; not a runtime hook"},
            "gradient_steps": {"count": 0, "basis": "bound final source review"},
            "optimizer_steps": {"count": 0, "basis": "bound final source review"},
            "new_llm_calls": 0, "candidate_programs": 1, "gradient_based_training": False,
            "model_output_bias_calibration": True,
            "grammar_input_exposure": {"all_unique_commands": 20910, "old_commands": 13203,
                                      "jump_compositions_probe_rows": 964, "held_out_inputs_unseen": False},
            "successful_total_forward_calls": {"count": 20, "basis": "host event ledger plus exact program control flow"},
            "successful_total_forward_rows": 22396,
            "successful_total_forward_chunks": {"count": 49, "basis": "fixed CHUNK512 control flow"},
            "live_same_target_restore_experiment": False,
            "child_file": C.file_desc(out/"child.npz"),
            "elapsed_before_result_fsync_s": time.monotonic()-started}
        C.need(time.monotonic() < args.deadline, "deadline before result")
        result_desc = C.create_json(out/"RESULT.json", summary)
    except BaseException as e:
        failure = {"type": type(e).__name__, "message": str(e), "traceback": traceback.format_exc()}
    finally:
        events.flush()
        os.fsync(events.fileno())
        events.close()
    status = "completed" if failure is None else "failed"
    terminal = {"schema": "hepta.weightcode.scan.worker-terminal.v1", "status": status,
                "counts": counts, "counts_on_failure_are_completed_lower_bounds": failure is not None,
                "parent_integrity": base_integrity, "result": result_desc, "failure": failure,
                "elapsed_before_terminal_fsync_s": time.monotonic()-started}
    C.create_json(out/"WORKER_TERMINAL.json", terminal)
    C.need(time.monotonic() <= args.deadline, "deadline after terminal fsync")
    return 0 if failure is None else 1

if __name__ == "__main__":
    raise SystemExit(main())
