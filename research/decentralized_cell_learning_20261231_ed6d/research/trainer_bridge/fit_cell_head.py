#!/usr/bin/env python3
"""Research bridge: supplied action labels -> fixed QR/SVD -> Q24 CellHead.

Centered one-hot scores are explicit supervision, not teacher logits or truth.
This program reads only training rows, parent head and fitting declarations.
"""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import platform
import resource
import sys
import time


def check(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return hashlib.sha256(raw).hexdigest()


def run(args):
    started = time.perf_counter_ns()
    sys.path.insert(0, str(args.chain_scripts.resolve()))
    import dev_native_head_evaluation as native
    import numpy as np

    training_raw = native.owned.read_bytes(args.training, native.MAX_JSON)
    parent_raw = native.owned.read_bytes(args.parent, native.MAX_JSON)
    spec_raw = native.owned.read_bytes(args.spec, 65536)
    parent, declaration = map(native.owned.decode, (parent_raw, spec_raw))
    native.validate_head(parent)
    native.fields(declaration, {
        "target_encoding", "rcond", "solver_source_sha256",
        "feature_schema_digest", "normalization_digest", "target_units_digest",
    }, "research fitting declaration")
    check(declaration["target_encoding"] == "centered-one-hot-v1", "target encoding differs")
    for key in (*native.PINS, "solver_source_sha256"):
        native.hex_pin(declaration[key], key)
    rcond = declaration["rcond"]
    check(type(rcond) in (int, float) and 0 <= rcond < 1, "invalid solver rcond")
    width, actions = parent["input_width"], parent["action_width"]
    check(1 <= width <= 64 and 2 <= actions <= 16, "bounded fitting geometry required")
    check(training_raw.endswith(b"\n"), "training JSONL requires final newline")
    lines = training_raw.split(b"\n")[:-1]
    check(1 <= len(lines) <= 16384, "training row bound differs")
    check(all(0 < len(line) <= 65536 for line in lines), "training line bound differs")
    rows, tasks = [], set()
    for line in lines:
        row = native.owned.decode(line)
        native.fields(row, native.ROW_META | native.ROW_DATA, "training row")
        task = native.stable_id(row["task_id"], "training task")
        check(task not in tasks, "duplicate training task")
        tasks.add(task)
        native.stable_id(row["cluster_id"], "training cluster")
        for key in ("source_event_sha256", "outcome_receipt_sha256"):
            native.hex_pin(row[key], key)
        native.vector(row["features_q24"], width, "training feature")
        check(row["feature_digest"] == native.feature_digest(row["features_q24"]),
              "training feature digest differs")
        check(row["expected_action_id"] in parent["action_ids"], "unknown training action")
        rows.append(row)
    solver_raw = native.owned.read_bytes(args.solver, 65536)
    check(pin(solver_raw) == declaration["solver_source_sha256"], "solver source identity differs")
    spec = importlib.util.spec_from_file_location("frozen_mergeable_readout", args.solver)
    solver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = solver
    exec(compile(solver_raw, str(args.solver), "exec"), solver.__dict__)
    features = np.asarray([row["features_q24"] for row in rows], dtype=np.float64) / native.Q24
    design = np.column_stack((features, np.ones(len(rows), dtype=np.float64)))
    labels = [parent["action_ids"].index(row["expected_action_id"]) for row in rows]
    targets = np.eye(actions, dtype=np.float64)[labels] - 1.0 / actions
    before = np.column_stack((
        np.asarray(parent["weights_q24"][:actions * width], dtype=np.float64).reshape(actions, width),
        np.asarray(parent["bias_q24"][:actions], dtype=np.float64),
    )) / native.Q24
    coordinate = native.digest(dict(
        encoder_digest=parent["encoder_digest"], input_width=width,
        action_ids=parent["action_ids"], bias="constant-one",
        target_encoding=declaration["target_encoding"],
        **{key: declaration[key] for key in native.PINS},
    ))
    summary = solver.leaf(design, targets, list(range(len(rows))), coordinate)
    field, diagnostics = solver.recover(summary, prior=before, rcond=rcond)
    check(np.isfinite(field).all(), "nonfinite fitted coefficients")
    rounded = np.rint(field * native.Q24)
    check(np.isfinite(rounded).all() and np.all(np.abs(rounded) <= native.MAX_Q24),
          "fitted Q24 coefficients exceed CellHead range")
    coefficients = rounded.astype(np.int64)
    candidate = dict(parent)
    candidate["generation"] = parent["generation"] + 1
    candidate["weights_q24"] = coefficients[:, :width].ravel().tolist() + parent["weights_q24"][actions * width:]
    candidate["bias_q24"] = coefficients[:, width].tolist() + parent["bias_q24"][actions:]
    candidate["head_digest"] = native.head_digest(candidate)
    native.validate_head(candidate)
    check(candidate["weights_q24"][actions * width:] == parent["weights_q24"][actions * width:]
          and candidate["bias_q24"][actions:] == parent["bias_q24"][actions:],
          "value or uncertainty parameters changed")
    candidate_raw = native.canonical(candidate) + b"\n"
    mapping = dict(
        target_definition="indicator(action=expected_action_id)-1/action_width",
        target_kind="supervised centered action scores; not teacher logits",
        action_ids=parent["action_ids"], bias_coordinate="constant-one",
        task_ids=[row["task_id"] for row in rows],
        row_source_sha256=[pin(native.canonical(row)) for row in rows],
        design_f64=design.tolist(), targets_f64=targets.tolist(), prior_f64=before.tolist(),
        fitted_f64=field.tolist(), rounded_q24=coefficients.tolist(),
    )
    output = args.output.absolute()
    check(output.parent.resolve() == output.parent, "unredirected output parent required")
    output.mkdir(mode=0o700, exist_ok=False)
    (output / "sources").mkdir(mode=0o700)
    files = {
        "training.jsonl": training_raw, "parent.json": parent_raw, "spec.json": spec_raw,
        "candidate.json": candidate_raw, "mapped_training.json": native.canonical(mapping) + b"\n",
        "sources/mergeable_readout.py": solver_raw,
        "sources/fit_cell_head.py": Path(__file__).read_bytes(),
    }
    for name, raw in files.items():
        (output / name).write_bytes(raw)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    receipt = dict(
        profile="hepta.research.cellhead-bridge.execution.v1",
        training_body_consumed=True, candidate_parameters_computed=True,
        target_encoding=declaration["target_encoding"], training_rows=len(rows),
        input_width=width, action_width=actions, rcond=rcond,
        parent_head_digest=parent["head_digest"], candidate_head_digest=candidate["head_digest"],
        candidate_sha256=pin(candidate_raw), source_sha256={
            "bridge": pin(files["sources/fit_cell_head.py"]), "solver": pin(solver_raw),
            "chain_native": pin(Path(native.__file__).read_bytes()),
            "chain_owned": pin(Path(native.owned.__file__).read_bytes()),
        },
        artifacts={name: dict(sha256=pin(raw), bytes=len(raw)) for name, raw in files.items()},
        solver_diagnostics=diagnostics, rounding="numpy.rint nearest-even to Q24",
        value_uncertainty_policy="preserve parent parameter rows and biases",
        evaluation_partitions_read=False,
        elapsed_inside_main_ns=time.perf_counter_ns() - started,
        process_user_seconds=usage.ru_utime, process_system_seconds=usage.ru_stime,
        process_peak_rss_raw=usage.ru_maxrss,
        process_peak_rss_unit="KiB" if sys.platform.startswith("linux") else "platform-dependent",
        timing_scope="inside main includes imports/reads/fit/conversion; excludes Python startup and receipt write",
        python=sys.version, numpy=np.__version__, platform=platform.platform(),
        **native.FALSE_FLAGS,
    )
    (output / "TRAINER_RECEIPT.json").write_bytes(native.canonical(receipt) + b"\n")
    print(native.canonical(dict(status="GENERATED_RESEARCH_CANDIDATE", output=str(output),
                               candidate_sha256=pin(candidate_raw), **native.FALSE_FLAGS)).decode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("training", "parent", "spec", "solver", "chain-scripts", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
