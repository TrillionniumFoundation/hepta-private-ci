"""One published calibrated candidate on the frozen final pool; no refits or reselection."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import re
import resource
import subprocess
import sys
import time
import traceback
from router_support import (MODES, Q, binary_identity, invoke, load, manifest,
    project, require, save, score, seal, sha)

PUBLICATION_DIRECTORY = "qualification/dense-calibrated-router-results-20261201/development"

def published(repo, commit, name):
    require(re.fullmatch(r"[0-9a-f]{40}", commit) is not None, "publication commit identity")
    raw = subprocess.check_output(["git", "show",
        commit + ":" + PUBLICATION_DIRECTORY + "/" + name], cwd=repo)
    require(len(raw) <= 4 * 1024 * 1024, "publication document bound")
    return raw

def validate_pool(pool, protocol):
    final = protocol["final"]
    require(pool["schema"] == final["pool_schema"]
        and pool["source_sha256"] == final["source_raw_sha256"], "frozen pool source")
    rows = pool["rows"]
    require(len(rows) == final["rows"] == 3823, "complete final pool")
    counts = [0] * 10
    pixels_seen = set()
    prepared = []
    for index, row in enumerate(rows):
        require(type(row["index"]) is int and row["index"] == index, "original final row order")
        label, pixels = row["label"], row["pixels"]
        require(type(label) is int and 0 <= label < 10 and len(pixels) == 64
            and all(type(value) is int and 0 <= value <= 16 for value in pixels), "final row domain")
        packed = bytes(pixels)
        require(packed not in pixels_seen and sha(packed) == row["content_sha256"], "final image identity")
        pixels_seen.add(packed)
        provenance = "hepta.digits.uci-final-row.v1|" + pool["source_sha256"] + "|" + str(index)
        require(sha(provenance.encode()) == row["source_row_sha256"], "final source row commitment")
        counts[label] += 1
        prepared.append(dict(index=index, label=label, pixels=pixels))
    require(counts == final["per_class"] and sum(counts[:5]) == 1921
        and sum(counts[5:]) == 1902, "frozen class counts")
    return dict(schema="hepta.digits-router.evaluation.v1", rows=prepared)

def run(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    for name in ("commands", "evaluations"):
        (root/name).mkdir()
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    status, source_accessed, native_attempted, primary_complete = "incomplete", False, False, False
    try:
        repo = Path(__file__).resolve().parents[2]
        source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        require(source == args.expected_source, "final evaluator source")
        require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo), "final evaluator source dirty")
        selection = args.selection.resolve()
        selected, selected_raw = load(selection/"SELECTED.json")
        require(re.fullmatch(r"[0-9a-f]{64}", args.selected_sha256) is not None
            and sha(selected_raw) == args.selected_sha256, "explicit published selection hash")
        require(published(repo, args.publication_commit, "SELECTED.json") == selected_raw, "published selection bytes")
        published_manifest = published(repo, args.publication_commit, "MANIFEST.json")
        inventory = manifest(selection, sha(published_manifest))
        protocol, protocol_raw = load(Path(__file__).with_name("PROTOCOL.json"))
        require(selected["protocol_sha256"] == sha(protocol_raw)
            and (selection/"PROTOCOL.json").read_bytes() == protocol_raw, "published frozen protocol")
        require(selected["schema"] == "hepta.digits-kernel-router.calibrated-selection.v1"
            and selected["native_source_commit"] == source
            and selected["native_development_confirmed"] is True
            and selected["development_gate_passed"] is True
            and selected["final_loaded"] is False and selected["final_scored"] is False
            and selected["authority"] == "DENY_ALL" and selected["adoption"] is False
            and selected["reward"] is False, "eligible unconsumed native selection")
        require(protocol["final"]["candidate_count"] == 1
            and protocol["final"]["no_reselection"] is True
            and protocol["final"]["no_refitting"] is True, "single fixed final protocol")
        threshold = selected["threshold_q24"]
        interval = selected["interval"]
        require(type(threshold) is int and -Q <= threshold <= Q
            and threshold == (interval["lower"]+interval["upper"])//2
            and selected["candidate"] == interval["candidate"]
            and selected["candidate"] in protocol["calibration"]["candidate_names"], "selected route interval")
        ranked, _ = load(selection/"RANKED_ELIGIBLE.json")
        require(ranked and ranked[0] == interval, "published top-ranked interval")
        require(sha((selection/"ALL_INTERVALS.json").read_bytes()) == selected["all_intervals_sha256"],
            "published complete calibration intervals")
        files = {name:selection/"selected"/(name+".json") for name in ("parent","child","router","encoder")}
        require(set(selected["model_sha256"]) == set(files), "complete selected model bank")
        for name, file in files.items():
            require(sha(file.read_bytes()) == selected["model_sha256"][name], "selected artifact changed")
        require(selected["model_sha256"]["parent"] == protocol["fitting"]["parent_sha256"]
            and selected["model_sha256"]["child"] == protocol["fitting"]["child_sha256"], "original parent/child")
        binary_sha256 = binary_identity(args.router, selected["native_binary_sha256"])
        save(root/"PUBLICATION_BINDING.json", dict(publication_commit=args.publication_commit,
            published_directory=PUBLICATION_DIRECTORY, selected_sha256=args.selected_sha256,
            selection_manifest=inventory, source_commit=source, native_binary_sha256=binary_sha256,
            protocol_sha256=sha(protocol_raw), model_sha256=selected["model_sha256"]))
        (root/"PROTOCOL.json").write_bytes(protocol_raw)
        (root/"SELECTED.json").write_bytes(selected_raw)
        # Exclusive local marker precedes reading final bytes. It is not a distributed
        # one-shot capability; the coordinator must publish this attempt and never retry.
        marker = selection.parent/("FINAL_CONSUMED_"+args.selected_sha256+".json")
        admission = dict(schema="hepta.calibrated-router.final-local-admission.v1",
            selected_sha256=args.selected_sha256, publication_commit=args.publication_commit,
            output=str(root), admitted_utc=datetime.now(timezone.utc).isoformat(),
            global_single_use_authority=False, final_pool_sha256=protocol["final"]["canonical_pool_sha256"])
        save(marker, admission)
        save(root/"FINAL_ADMISSION.json", admission)
        source_accessed = True
        pool, pool_raw = load(args.final_pool)
        require(sha(pool_raw) == protocol["final"]["canonical_pool_sha256"], "frozen final pool bytes")
        inputs = validate_pool(pool, protocol)
        data = root/"final-input.json"
        input_digest = save(data, inputs, compact=True)
        require(data.stat().st_size <= 1024*1024, "original native one-MiB input cap")
        variant = selected["child_variant"]
        require(selected["candidate"].endswith("/"+variant), "selected child variant")
        native_attempted = True
        intact, intact_record = invoke(root, "final-intact", args.router, data, files,
            variant, threshold, "intact", binary_sha256,
            training_digest=selected["training_input_digest"], model_sha256=selected["model_sha256"], input_sha256=input_digest)
        primary_complete = True
        modes = dict(intact=intact_record)
        primary_rows = intact["predictions"]
        require(intact_record["score"]["old_rows"] == 1921
            and intact_record["score"]["new_rows"] == 1902, "native final class counts")
        for mode in MODES[1:]:
            _, modes[mode] = invoke(root, "final-"+mode, args.router, data, files,
                variant, threshold, mode, binary_sha256, project(primary_rows, threshold, mode),
                selected["training_input_digest"], model_sha256=selected["model_sha256"], input_sha256=input_digest)
        control = dict(inputs, rows=[dict(row, label=(row["label"]+3)%10) for row in inputs["rows"]])
        control_path = root/"final-label-control.json"
        control_input_sha256 = save(control_path, control, compact=True)
        expected = [dict(row, actual=(row["actual"]+3)%10) for row in primary_rows]
        _, label_control = invoke(root, "final-label-control", args.router, control_path, files,
            variant, threshold, "intact", binary_sha256, expected, selected["training_input_digest"],
            model_sha256=selected["model_sha256"], input_sha256=control_input_sha256)
        primary = score(primary_rows)
        gate = primary["old_regressions"] == 0 and 5*primary["new_correct"] >= 4*1902
        result = dict(schema="hepta.digits-kernel-router.calibrated-final-result.v1",
            experiment_completed=True, primary_gate_passed=gate, primary=primary,
            candidate=selected["candidate"], threshold_q24=threshold, native_modes=modes,
            native_label_control=label_control, native_controls_passed=True,
            selected_sha256=args.selected_sha256, selection_publication_commit=args.publication_commit,
            source_commit=source, native_binary_sha256=binary_sha256,
            final_pool_sha256=sha(pool_raw), native_final_input_sha256=input_digest,
            final_loaded=True, final_scored=True, final_pool_consumed=True,
            candidate_count=1, refits=0, reselection=False, post_final_threshold_change=False,
            authority="DENY_ALL", adoption=False, reward=False, consumer_use_verified=False,
            proof_of_useful_work_established=False, foundation_model_claim=False,
            scope=protocol["final"]["success_scope"])
        save(root/"RESULT.json", result)
        status = "completed"
        print(__import__("json").dumps(dict(primary_gate_passed=gate, primary=primary,
            candidate=selected["candidate"], threshold_q24=threshold, final_pool_consumed=True)), flush=True)
    finally:
        error = sys.exc_info()
        after = resource.getrusage(resource.RUSAGE_SELF)
        children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        save(root/"EXECUTION.json", dict(status=status, wall_seconds=time.perf_counter()-started,
            self_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            child_cpu_seconds=children_after.ru_utime+children_after.ru_stime-children_before.ru_utime-children_before.ru_stime,
            original_exception=None if error[0] is None else "".join(traceback.format_exception(*error)),
            final_source_accessed=source_accessed, final_native_attempted=native_attempted,
            final_primary_complete=primary_complete, final_pool_consumed=source_accessed,
            native_refits=0, reselection=False,
            cost_scope="includes preparation, integrity and all synchronous native children; nested scopes must not be added"))
        seal(root)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("selection", "router", "final-pool", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("expected-source", "publication-commit", "selected-sha256"):
        parser.add_argument("--"+name, required=True)
    run(parser.parse_args())
