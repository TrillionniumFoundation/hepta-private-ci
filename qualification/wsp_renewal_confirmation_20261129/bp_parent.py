"""One owned original-GEN baseline phase; no future-world access."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))
        stream.write("\n")


def main(args):
    process_started = time.process_time()
    protocol = json.loads((ROOT / "BASELINE_EXECUTION_PROTOCOL.json").read_text())
    for name, expected in protocol["source_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError("baseline execution source changed")
    if digest(ROOT / "PROTOCOL_DESIGN.json") != protocol["design_sha256"]:
        raise ValueError("prespecified confirmation design changed")
    if digest(args.budgets) != args.budgets_sha:
        raise ValueError("pretraining allowance seal changed")
    frozen = json.loads(args.budgets.read_text())
    if frozen["execution_protocol_sha256"] != digest(ROOT / "BASELINE_EXECUTION_PROTOCOL.json"):
        raise ValueError("allowance receipt bound to another execution protocol")
    seconds = frozen["parents"][str(args.fit)]["allowance_seconds"]
    if not math.isfinite(seconds) or not 0 < seconds <= 120:
        raise ValueError("fixed positive parent budget required")
    if any(os.environ.get(name) != "1" for name in protocol["single_thread_env"]):
        raise ValueError("fixed single-thread environment required")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    stat = args.output.stat()
    owned = stat.st_dev, stat.st_ino
    phase_started, phase_wall = time.process_time(), time.monotonic()
    record = dict(fit=args.fit, admitted=False, routing="KEEP", raw_candidate=None,
        allowance_seconds=seconds, work={}, method_uses_task_gradient=True,
        hidden_forwards=0, future_worlds=0, production_promotions=0)
    forest, vg, before_work = None, None, None

    def budget():
        if time.process_time() - phase_started > seconds:
            raise TimeoutError("original all-cost parent CPU allowance exceeded")

    try:
        if digest(args.original_protocol) != protocol["original_protocol_sha256"]:
            raise ValueError("original input protocol changed")
        for pin in protocol["loader_source_pins"]:
            if digest(args.pinned / pin["path"]) != pin["sha256"]:
                raise ValueError("original source dependency changed")
        import masked_bp as bp
        sys.path.insert(0, str(args.pinned))
        import study_io as io
        import data_contract as dc
        import value_graph as vg
        import soft_value
        import numpy as np
        if np.__version__ != "2.3.5":
            raise ValueError("fixed NumPy version differs")
        record["runtime"] = dict(python=sys.version, numpy=np.__version__, cpu_affinity=sorted(os.sched_getaffinity(0)))
        before_work = dict(vg.WORK)
        original = dc.read(args.original_protocol)
        if original["fit_ids"] != protocol["fits"]:
            raise ValueError("fixed five-parent order required")
        record["work"]["gen_input_reader_attempts"] = 1
        base, items = io.gen_items(original, args.inputs, args.fit)
        anchor = dc.head(base)
        if len(items) != 32 or anchor.shape != (4, 49) or not np.isfinite(anchor).all():
            raise ValueError("fixed original GEN/head profile required")
        for item in items:
            h, graph = item["H"], item["graph"]
            if (h.shape != (len(graph["states"]), 49) or not np.isfinite(h).all()
                    or not np.array_equal(h[:, 48], np.ones(len(h)))):
                raise ValueError("original augmented hidden rows required")
        budget()

        def radius(rows):
            record["work"]["exact_radius_attempts"] = record["work"].get("exact_radius_attempts", 0) + 1
            answer = dc.exact_radius(anchor, rows)
            if not answer["within_shared_ball"]:
                raise ArithmeticError("actual encoded head outside original exact ball")
            return answer

        numeric_radius = radius(anchor)["numeric_radius"]
        record["work"]["forest_constructions_attempted"] = 1
        forest = soft_value.Forest(items)
        budget()
        candidate, optimization = bp.optimize_q(forest, anchor, numeric_radius,
            seconds, phase_started, lambda a, b: radius(b), soft_value.project)
        record["optimization"] = optimization
        budget()
        radius(candidate)
        record["work"]["model_builder_radius_attempts"] = 1
        model, _ = dc.model_with_head(base, candidate, "Q")
        pin = dc.save(args.output / "RAW_CANDIDATE.model.json.gz", model)
        actual_model = dc.read(pin["path"])
        actual = dc.head(actual_model)
        if actual.tobytes() != candidate.tobytes() or actual[3].tobytes() != anchor[3].tobytes():
            raise ArithmeticError("serialized readout or protected Belief bytes changed")
        record["represented_radius"] = radius(actual)
        record["parent_model_sha256"] = original["fits"][str(args.fit)]["model"]["sha256"]
        record["parent_head_sha256"] = hashlib.sha256(bp.represented_bytes(anchor)).hexdigest()
        record["raw_candidate"] = dict(model_sha256=pin["sha256"],
            head_sha256=hashlib.sha256(bp.represented_bytes(actual)).hexdigest(),
            filename="RAW_CANDIDATE.model.json.gz")
        # The raw byte identity is sealed before the one hard-policy evaluation.
        save(args.output / "RAW_CANDIDATE_SEAL.json", record["raw_candidate"])
        deltas, reports = [], []
        for item in items:
            budget()
            parent_scores, _, _ = vg.strict_scores(anchor, item["H"])
            parent_report, _ = vg.evaluate(item["graph"], parent_scores)
            candidate_scores, _, _ = vg.strict_scores(actual, item["H"])
            candidate_report, _ = vg.evaluate(item["graph"], candidate_scores)
            delta = candidate_report["utility"] - parent_report["utility"]
            if not math.isfinite(delta):
                raise ArithmeticError("nonfinite original hard-policy value")
            deltas.append(delta)
            reports.append(dict(world_index=item["world_index"],
                graph_sha256=item["graph_pin"]["sha256"], f64_utility_delta=delta,
                parent_action_sha256=parent_report["action_sha256"],
                candidate_action_sha256=candidate_report["action_sha256"]))
        budget()
        record["mean_f64_utility_delta"], record["worst_f64_world_delta"] = float(np.mean(deltas)), min(deltas)
        record["original_generation_quality_gate"] = (
            record["mean_f64_utility_delta"] > original["mean_improvement_threshold"]
            and record["worst_f64_world_delta"] >= -original["maximum_selection_world_loss"])
        record["world_reports"] = reports
        # Exact final bytes and all source/selection validation remain in this phase.
        radius(actual)
        if digest(pin["path"]) != pin["sha256"]:
            raise ArithmeticError("serialized raw candidate changed")
        budget()
        record["admitted"] = bool(record["original_generation_quality_gate"]
                                  and optimization["status"] != "FAILED_KEEP")
        record["routing"] = "BP_Q147" if record["admitted"] else "KEEP"
        record["status"] = "PHASE_COMPLETED"
    except Exception:
        record.update(status="FAILED_KEEP", admitted=False, routing="KEEP",
                      error=traceback.format_exc())
    record.update(phase_cpu_seconds=time.process_time() - phase_started,
                  phase_wall_seconds=time.monotonic() - phase_wall)
    if record["phase_cpu_seconds"] > seconds:
        record.update(admitted=False, routing="KEEP", status="TOTAL_CPU_GATE_KEEP")
    if forest is not None:
        record["original_forest_counters"] = forest.counters()
    if before_work is not None:
        record["original_hard_work"] = {key: vg.WORK[key] - before_work[key] for key in before_work}
    stat = args.output.stat()
    if (stat.st_dev, stat.st_ino) != owned:
        raise RuntimeError("owned baseline evidence directory changed")
    record["process_cpu_before_evidence_write"] = time.process_time() - process_started
    save(args.output / "RESULT.json", record)
    return 0 if record["status"] == "PHASE_COMPLETED" else 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "budgets", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--budgets-sha", required=True)
    parser.add_argument("--fit", type=int, choices=[11, 23, 37, 53, 71], required=True)
    raise SystemExit(main(parser.parse_args()))
