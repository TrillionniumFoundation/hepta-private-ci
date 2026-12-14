"""Calibrate on already observed development records; never open the final pool."""
import argparse
from pathlib import Path
import subprocess
import resource
import sys
import time
import traceback
from router_support import (MODES, PRIOR_COMMIT, PRIOR_MANIFEST, PRIOR_SOURCE, Q,
    binary_identity, invoke, load, manifest, project, require, save, score, seal, sha)

# Exact event-sweep function reused from the already dual-verified diagnostic:
# PR7758 / 544d1246e1835ca5a9ed9cc5aacbc2d056fd32b4 / threshold_intervals.py.
def intervals(rows):
    events = {}
    old_regressions = new_correct = old_correct = 0
    for row in rows:
        actual, parent, child, margin = (row[key] for key in ("actual", "parent", "child", "margin"))
        pc, cc = int(parent == actual), int(child == actual)
        old = actual < 5
        bad = int(old and pc and not cc)
        old_regressions += bad
        old_correct += cc * old
        new_correct += cc * (not old)
        group = events.setdefault(margin, [0, 0, 0])
        group[0] -= bad
        group[1] += (pc - cc) * (not old)
        group[2] += (pc - cc) * old
    result = []
    lower = None
    for margin, change in sorted(events.items()):
        result.append(dict(lower=lower, upper=margin - 1, old_regressions=old_regressions,
                           new_correct=new_correct, old_correct=old_correct))
        old_regressions += change[0]
        new_correct += change[1]
        old_correct += change[2]
        lower = margin
    result.append(dict(lower=lower, upper=None, old_regressions=old_regressions,
                       new_correct=new_correct, old_correct=old_correct))
    return result

def ranking(row):
    return (-row["new_correct"], -row["old_correct"], -row["width"],
        row["candidate"], row["lower"], row["upper"])

def run(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    for name in ("commands", "evaluations", "selected"):
        (root / name).mkdir()
    started = time.perf_counter()
    cpu_before = resource.getrusage(resource.RUSAGE_SELF)
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    status = "incomplete"
    try:
        repo = Path(__file__).resolve().parents[2]
        source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        require(source == args.expected_source, "calibration source head")
        require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=repo), "calibration source dirty")
        binary_sha256 = binary_identity(args.router)
        protocol, protocol_raw = load(Path(__file__).with_name("PROTOCOL.json"))
        (root / "PROTOCOL.json").write_bytes(protocol_raw)
        original = args.prior_execution.resolve()
        inventory = manifest(original, PRIOR_MANIFEST)
        old_source, source_raw = load(original / "SOURCE.json")
        require(old_source["commit"] == PRIOR_COMMIT and sha(source_raw) == PRIOR_SOURCE, "original native execution")
        study = original / "router-study"
        result, result_raw = load(study / "RESULT.json")
        require(result["execution_complete"] and not result["development_gate_passed"]
            and result["selection"]["selected"] is None and not result["final"]["scored"], "original failed-grid scope")
        evaluation, evaluation_raw = load(study / "evaluation.json")
        require(len(evaluation["rows"]) == 160 and sum(r["label"] < 5 for r in evaluation["rows"]) == 100, "development split")
        entries, groups, receipts, references = [], {}, {}, {}
        for attempt in result["attempts"]:
            if attempt["threshold_q24"] != 0:
                continue
            key = format(attempt["ridge"], "g") + "/" + attempt["variant"]
            require(key not in groups, "duplicate group")
            info = attempt["modes"]["intact"]
            receipt, raw = load(study / info["result_path"])
            require(sha(raw) == info["result_sha256"], "original t0 receipt")
            rows = receipt["predictions"]
            require(rows == project(rows, 0, "intact") and score(rows) == info["score"], "original native t0 relation")
            require([r["index"] for r in rows] == [r["index"] for r in evaluation["rows"]], "development order")
            groups[key], receipts[key], references[key] = rows, receipt, attempt
            canonical = [dict(actual=r["actual"], parent=r["parent"], child=r["child"],
                margin=int(r["route_margin_q24"])) for r in rows]
            for interval in intervals(canonical):
                lo = max(-Q, interval["lower"]) if interval["lower"] is not None else -Q
                hi = min(Q, interval["upper"]) if interval["upper"] is not None else Q
                if lo > hi:
                    continue
                record = dict(interval, candidate=key, lower=lo, upper=hi, width=hi-lo+1,
                    threshold=(lo+hi)//2, eligible=interval["old_regressions"] == 0 and interval["new_correct"] >= 48)
                for endpoint in {lo, hi, record["threshold"]}:
                    direct = score(project(rows, endpoint, "intact"))
                    require(all(direct[k] == record[k] for k in ("old_regressions", "old_correct", "new_correct", "eligible")), "sweep/endpoint disagreement")
                entries.append(record)
        require(sorted(groups) == sorted(protocol["calibration"]["candidate_names"]) and len(groups) == 8, "exact candidate bank")
        save(root / "ALL_INTERVALS.json", dict(intervals=entries, source_manifest=inventory,
            original_result_sha256=sha(result_raw), final_loaded=False, final_scored=False))
        eligible = sorted((e for e in entries if e["eligible"]), key=ranking)
        save(root / "RANKED_ELIGIBLE.json", eligible)
        if not eligible:
            save(root / "NO_SELECTION.json", dict(selected=None, final_loaded=False, final_scored=False))
            status = "completed-no-selection"
            return
        chosen = eligible[0]
        key = chosen["candidate"]
        attempt = references[key]
        fit_name = "ridge-" + str(attempt["ridge"]).replace(".", "p")
        originals = dict(parent=study/"fits/parent/artifact.json", child=study/"fits/child/artifact.json",
            router=study/"fits"/fit_name/"artifact.json", encoder=study/"encoder/encoder.json")
        files = {}
        for name, path in originals.items():
            raw = path.read_bytes()
            target = root / "selected" / (name + ".json")
            target.write_bytes(raw)
            files[name] = target
        pins = {name: sha(path.read_bytes()) for name, path in files.items()}
        require(pins["parent"] == protocol["fitting"]["parent_sha256"] and pins["child"] == protocol["fitting"]["child_sha256"]
            and pins["router"] == attempt["router_artifact_sha256"] and pins["encoder"] == result["encoder_sha256"], "selected model pins")
        data = root / "development.json"
        data.write_bytes(evaluation_raw)
        modes = {}
        for mode in MODES:
            expected = project(groups[key], chosen["threshold"], mode)
            _, modes[mode] = invoke(root, "development-" + mode, args.router, data, files,
                attempt["variant"], chosen["threshold"], mode, binary_sha256, expected,
                receipts[key]["training_input_digest"], model_sha256=pins, input_sha256=sha(evaluation_raw))
        require(modes["intact"]["score"]["eligible"], "selected native development gate")
        labels = dict(evaluation, rows=[dict(r, label=(r["label"]+3)%10) for r in evaluation["rows"]])
        control_data = root / "development-label-control.json"
        control_input_sha256 = save(control_data, labels, compact=True)
        expected = [dict(r, actual=(r["actual"]+3)%10) for r in project(groups[key], chosen["threshold"], "intact")]
        _, control = invoke(root, "development-label-control", args.router, control_data, files,
            attempt["variant"], chosen["threshold"], "intact", binary_sha256, expected,
            receipts[key]["training_input_digest"], model_sha256=pins, input_sha256=control_input_sha256)
        selected = dict(schema="hepta.digits-kernel-router.calibrated-selection.v1",
            native_source_commit=source, native_binary_sha256=binary_sha256,
            protocol_sha256=sha(protocol_raw), original_execution_manifest_sha256=PRIOR_MANIFEST,
            original_result_sha256=sha(result_raw), calibration_input_sha256=sha(evaluation_raw),
            candidate=key, child_variant=attempt["variant"], threshold_q24=chosen["threshold"],
            interval=chosen, model_sha256=pins, training_input_digest=receipts[key]["training_input_digest"],
            native_development=modes, native_label_control=control, all_intervals_sha256=sha((root/"ALL_INTERVALS.json").read_bytes()),
            native_development_confirmed=True, development_gate_passed=True,
            development_data_already_observed=True, independent_development_validation=False,
            final_loaded=False, final_scored=False, authority="DENY_ALL", adoption=False, reward=False)
        save(root / "SELECTED.json", selected)
        status = "completed"
        print(__import__("json").dumps(dict(candidate=key, threshold=chosen["threshold"],
            score=modes["intact"]["score"], selected_sha256=sha((root/"SELECTED.json").read_bytes()),
            final_scored=False)), flush=True)
    finally:
        error = sys.exc_info()
        cpu_after = resource.getrusage(resource.RUSAGE_SELF)
        children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        save(root / "EXECUTION.json", dict(status=status, wall_seconds=time.perf_counter()-started,
            self_cpu_seconds=cpu_after.ru_utime+cpu_after.ru_stime-cpu_before.ru_utime-cpu_before.ru_stime,
            child_cpu_seconds=children_after.ru_utime+children_after.ru_stime-children_before.ru_utime-children_before.ru_stime,
            original_exception=None if error[0] is None else "".join(traceback.format_exception(*error)),
            final_source_accessed=False, native_refits=0,
            cost_scope="calibration wrapper includes synchronous native children; do not sum nested CPU/wall scopes"))
        seal(root)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prior-execution", "router", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-source", required=True)
    run(parser.parse_args())
