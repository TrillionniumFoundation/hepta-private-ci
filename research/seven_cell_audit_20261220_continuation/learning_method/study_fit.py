"""One declared case per fit shard, followed by complete-set cold restoration."""

from pathlib import Path

import numpy as np
from learning_core import Budget, Ledger, fit_linear, prepare_batch
from neural_fit import fit_pair, initial_pair
from study_data import make_panel, retain_panel
from study_io import (
    add,
    cases,
    elapsed,
    finish,
    load,
    pinned,
    read,
    save_arrays,
    seal_directory,
    sha,
    verify_directory,
    write,
)
from study_models import model_identity, restore_models, retain_models

TRACES = {
    "neural_source": "TRACE_NEURAL_WARMUP.json",
    "ordinary_source": "TRACE_ORDINARY_WARMUP.json",
    "ordinary26": "TRACE_ORDINARY_NEW.json",
    "parallel_joint": "TRACE_PARALLEL.json",
    "coupled_joint": "TRACE_COUPLED.json",
}


def fit_case(root, p, case, source_pin, start, costs):
    root = Path(root)
    directory = root / "cases" / case["name"]
    directory.mkdir(parents=True, exist_ok=False)
    warm = make_panel(p, case, "warmup", 0, 0, 64)
    new = make_panel(p, case, "train", 1, 0, 24, clock=2)
    panels = [
        retain_panel(directory / "panels", "warmup", warm),
        retain_panel(directory / "panels", "train", new),
    ]
    prep = Ledger()
    try:
        warm_batch = prepare_batch(
            warm["episodes"], warm["labels"], {0: 1.0}, ledger=prep
        )
        replay = prepare_batch(
            np.concatenate((warm["episodes"], new["episodes"])),
            np.concatenate((warm["labels"], new["labels"])),
            {0: 0.5, 1: 0.5},
            ledger=prep,
        )
    finally:
        add(costs, "preprocessing", prep.totals())
    add(
        costs,
        "information",
        {"unique_training_label_rows": 88, "historical_label_rows": 64},
    )
    save_arrays(
        directory / "TRAINING_WEIGHTS.npz",
        warmup=warm_batch.weights,
        replay=replay.weights,
        replay_tasks=replay.tasks,
    )
    models, receipts = {}, {}
    models["neural_source"], receipts["neural_source"] = fit_pair(
        initial_pair(case["seed"]),
        warm_batch,
        64,
        "parallel_joint",
        Budget(8192, 18424256),
    )
    add(costs, "training", receipts["neural_source"]["costs"])
    write(directory / TRACES["neural_source"], receipts["neural_source"])
    models["ordinary_source"], receipts["ordinary_source"] = fit_linear(
        np.zeros(26), warm_batch, 128, Budget(8192, 18424256), l2=0.1
    )
    add(costs, "training", receipts["ordinary_source"]["costs"])
    write(directory / TRACES["ordinary_source"], receipts["ordinary_source"])
    for mode in ("parallel_joint", "coupled_joint"):
        models[mode], receipts[mode] = fit_pair(
            models["neural_source"], replay, 128, mode, Budget(22528, 50789848)
        )
        add(costs, "training", receipts[mode]["costs"])
        write(directory / TRACES[mode], receipts[mode])
    models["ordinary26"], receipts["ordinary26"] = fit_linear(
        models["ordinary_source"], replay, 256, Budget(22528, 50789848), l2=0.1
    )
    add(costs, "training", receipts["ordinary26"]["costs"])
    write(directory / TRACES["ordinary26"], receipts["ordinary26"])
    if (
        costs["training_dense_mac"]
        != p["budget"]["total_training_dense_mac_per_case_with_shared_source_once"]
    ):
        raise ValueError("executed training cost differs from frozen preset")
    model_records = retain_models(directory, models, p, costs)
    load(root, source_pin, costs)
    record = {
        "schema": "hepta.macro-replay-fit.v1",
        "status": "completed",
        "case": case,
        "source_pin": source_pin,
        "protocol_sha256": sha(root / "PROTOCOL.json"),
        "panels": panels,
        "models": model_records,
        "trace_files": TRACES,
        "costs": costs,
        "timing": elapsed(start),
        "fixture": bool(p.get("fixture_mode")),
        "candidate_selection": "fixed endpoint",
    }
    write(directory / "RECORD.json", record)
    index_pin = seal_directory(directory)
    return {
        "case": case,
        "index_sha256": index_pin,
        "record_sha256": sha(directory / "RECORD.json"),
        "source_pin": source_pin,
        "status": "completed",
    }


def checked_case(root, p, case, source_pin, index_pin, costs):
    directory = Path(root) / "cases" / case["name"]
    verify_directory(directory, index_pin, costs)
    record = read(directory / "RECORD.json")
    if (
        record["case"] != case
        or record["source_pin"] != source_pin
        or record["protocol_sha256"] != sha(Path(root) / "PROTOCOL.json")
        or record["status"] != "completed"
        or record["trace_files"] != TRACES
    ):
        raise ValueError("case record/source/protocol differs")
    models, model_records = restore_models(directory, case, p, costs)
    if model_records != record["models"]:
        raise ValueError("fit model index differs from retained record")
    traces = {name: read(directory / path) for name, path in TRACES.items()}
    lengths = {
        "neural_source": 64,
        "ordinary_source": 128,
        "ordinary26": 256,
        "parallel_joint": 128,
        "coupled_joint": 128,
    }
    for name, trace in traces.items():
        if (
            trace["status"] != "completed"
            or len(trace["iterations"]) != lengths[name]
            or trace["result"] != model_identity(models[name])
        ):
            raise ValueError(
                "checkpoint/trajectory identity or fixed iteration count differs"
            )
    if any(
        traces[name]["source"] != traces["neural_source"]["result"]
        for name in ("parallel_joint", "coupled_joint")
    ):
        raise ValueError("neural candidates did not share source and Adam state")
    if traces["ordinary26"]["source"] != traces["ordinary_source"]["result"]:
        raise ValueError("ordinary replay did not continue its warmup source")
    if (
        record["costs"]["training_dense_mac"]
        != p["budget"]["total_training_dense_mac_per_case_with_shared_source_once"]
    ):
        raise ValueError("per-case training count differs")
    expected = [("warmup", 64, 0, "warmup", None), ("train", 24, 1, "train", 2)]
    for descriptor, (name, count, task, role, tick) in zip(
        record["panels"], expected, strict=True
    ):
        if (
            descriptor["name"] != name
            or descriptor["rows"] != count
            or descriptor["metadata"]
            != {"role": role, "task": task, "batch": 0, "clock": tick, "family": 0}
        ):
            raise ValueError("fixed training panel or release clock differs")
        with np.load(
            directory / "panels" / (name + ".npz"), allow_pickle=False
        ) as saved:
            if saved["episodes"].shape != (count, 6, 5) or saved["labels"].shape != (
                count,
            ):
                raise ValueError("training rows missing")
    return models, record


def seal_candidates(root, p, source_pin, start, costs):
    root = Path(root)
    registry = cases(p)
    if {d.name for d in (root / "cases").iterdir() if d.is_dir()} != {
        c["name"] for c in registry
    }:
        raise ValueError("all and only the declared fit shards are required")
    invocations = []
    coverage = []
    receipts = {}
    for path in sorted((root / "FIT_RUNS").glob("*.json")):
        run = read(path)
        if run["source_pin"] != source_pin or run["status"] != "completed":
            raise ValueError("fit invocation source/status differs")
        indices = run["case_indices"]
        if (
            not indices
            or any(
                type(index) is not int or not 0 <= index < len(registry)
                for index in indices
            )
            or path.name
            != "cases-" + "-".join(str(index) for index in indices) + ".json"
            or len(run["cases"]) != len(indices)
        ):
            raise ValueError("fit invocation case registry/path differs")
        for index, receipt in zip(indices, run["cases"], strict=True):
            case = registry[index]
            directory = root / "cases" / case["name"]
            expected = {
                "case": case,
                "index_sha256": sha(directory / "INDEX.json"),
                "record_sha256": sha(directory / "RECORD.json"),
                "source_pin": source_pin,
                "status": "completed",
            }
            if receipt != expected or index in receipts:
                raise ValueError(
                    "fit invocation case receipt differs from the retained case"
                )
            receipts[index] = receipt
        if (
            run["costs"].get("casework_training_dense_mac")
            != len(indices)
            * p["budget"]["total_training_dense_mac_per_case_with_shared_source_once"]
        ):
            raise ValueError("fit invocation completed training cost differs")
        coverage.extend(run["case_indices"])
        invocations.append(
            {
                "path": str(path.relative_to(root)),
                "sha256": sha(path),
                "timing": run["timing"],
                "costs": run["costs"],
            }
        )
    if sorted(coverage) != list(range(len(registry))):
        raise ValueError("fit invocations must cover every case exactly once")
    retained = []
    for case in registry:
        directory = root / "cases" / case["name"]
        index_pin = receipts[case["index"]]["index_sha256"]
        _, record = checked_case(root, p, case, source_pin, index_pin, costs)
        retained.append(
            {
                "case": case,
                "index_sha256": index_pin,
                "record_sha256": receipts[case["index"]]["record_sha256"],
                "models": record["models"],
                "fit_costs": record["costs"],
                "fit_timing": record["timing"],
            }
        )
    total = sum(row["fit_costs"]["training_dense_mac"] for row in retained)
    if (
        total
        != len(registry)
        * p["budget"]["total_training_dense_mac_per_case_with_shared_source_once"]
    ):
        raise ValueError("complete training budget differs")
    body = {
        "schema": "hepta.macro-replay-candidates.v1",
        "status": "completed",
        "cases": retained,
        "fit_invocations": invocations,
        "protocol_sha256": sha(root / "PROTOCOL.json"),
        "fixture": bool(p.get("fixture_mode")),
        "executed_training_dense_mac": total,
        "restoration": "all three pairs and two linears in every declared case restored before sealing",
        "calibration_data_generated": False,
        "confirmation_data_generated": False,
    }
    return finish(root, source_pin, "CANDIDATE_SEAL.json", body, start, costs)


def load_candidates(root, p, source_pin, candidate_pin, costs):
    root = Path(root)
    seal = pinned(root / "CANDIDATE_SEAL.json", candidate_pin)
    registry = cases(p)
    if (
        seal["source_pin"] != source_pin
        or seal["protocol_sha256"] != sha(root / "PROTOCOL.json")
        or [row["case"] for row in seal["cases"]] != registry
        or seal["status"] != "completed"
    ):
        raise ValueError("complete externally pinned candidate set differs")
    for invocation in seal["fit_invocations"]:
        pinned(root / invocation["path"], invocation["sha256"])
    restored = {}
    for case, row in zip(registry, seal["cases"], strict=True):
        directory = root / "cases" / case["name"]
        if sha(directory / "RECORD.json") != row["record_sha256"]:
            raise ValueError("fit record differs from candidate seal")
        models, record = checked_case(
            root, p, case, source_pin, row["index_sha256"], costs
        )
        if record["models"] != row["models"] or record["costs"] != row["fit_costs"]:
            raise ValueError("candidate seal differs from restored fit")
        restored[case["name"]] = models
    return restored, seal
