"""Real fixed-endpoint fits and immutable full checkpoint restoration."""

from pathlib import Path

import numpy as np
import regularized_fit as neural
from learning_core import (
    Budget,
    Ledger,
    digest_array,
    fit_linear,
    public_features,
)
from reg_barriers import fit_phase_registry, require_final
from reg_cost import absorb_failure, generate_panel, prepare
from reg_io import (
    add,
    arrays,
    cases,
    clock,
    pinned,
    read,
    seal,
    sha,
    timing,
    verify,
    write,
)

MODELS = {
    "zero_frozen",
    "reg_frozen",
    "zero_jacobi",
    "zero_sequential",
    "reg_jacobi",
    "reg_sequential",
    "ordinary_source",
    "ordinary26",
}


def identity(model):
    return (
        neural.pair_identity(model)
        if isinstance(model, neural.Pair)
        else digest_array(model)
    )


def retain_panel(directory, name, value):
    selected = {
        key: np.asarray(value[key]) for key in ("features", "episodes", "labels")
    }
    if not np.array_equal(
        selected["features"], public_features(selected["episodes"])[1]
    ):
        raise ValueError("retained public inputs differ")
    pin = arrays(directory / (name + ".npz"), **selected)
    metadata = {key: value[key] for key in ("role", "task", "batch", "clock", "family")}
    return {
        "name": name,
        "sha256": pin,
        "rows": len(value["labels"]),
        "metadata": metadata,
    }


def save_models(directory, models):
    if set(models) != MODELS:
        raise ValueError("complete model registry required")
    result = {}
    for name, model in sorted(models.items()):
        is_pair = isinstance(model, neural.Pair)
        values = neural.arrays(model) if is_pair else {"beta": model}
        path = "models/" + name + ".npz"
        result[name] = {
            "path": path,
            "sha256": arrays(directory / path, **values),
            "identity": identity(model),
            "kind": "pair" if is_pair else "linear",
            "l2": model.pred.l2 if is_pair else 0.1,
            "configuration": model.pred.config if is_pair else None,
            "numeric_values": sum(v.size for v in values.values()),
        }
    write(directory / "MODELS.json", result)
    return result


def restore_models(directory):
    rows = read(directory / "MODELS.json")
    if set(rows) != MODELS:
        raise ValueError("full model set missing")
    result = {}
    for name, row in sorted(rows.items()):
        path = directory / row["path"]
        if row["path"] != "models/" + name + ".npz" or sha(path) != row["sha256"]:
            raise ValueError("checkpoint path/bytes differ")
        with np.load(path, allow_pickle=False) as saved:
            values = {key: saved[key].copy() for key in saved.files}
        if row["kind"] == "pair":
            if row["l2"] != (0.1 if name.startswith("reg_") else 0.0):
                raise ValueError("wrong factor in full optimizer checkpoint")
            model = neural.restore(values, row["configuration"], row["l2"])
            for group in (model.pred.params, model.pred.m, model.pred.v):
                for value in group.values():
                    value.setflags(write=False)
            model.mem_weight.setflags(write=False)
            model.mem_bias.setflags(write=False)
        else:
            if name not in ("ordinary_source", "ordinary26") or set(values) != {"beta"}:
                raise ValueError("wrong linear checkpoint role")
            model = values["beta"]
            if (
                model.shape != (26,)
                or model.dtype != np.float64
                or not np.isfinite(model).all()
            ):
                raise ValueError("wrong linear checkpoint shape")
            model.setflags(write=False)
        if identity(model) != row["identity"]:
            raise ValueError("restored checkpoint semantic identity differs")
        result[name] = model
    return result, rows


def fit_case(root, p, case, source_pin):
    start, cost = clock(), {}
    directory = Path(root) / "fit" / case["name"]
    directory.mkdir(parents=True, exist_ok=False)
    write(
        directory / "INTENT.json",
        {
            "case": case,
            "source_pin": source_pin,
            "protocol_sha256": sha(Path(root) / "PROTOCOL.json"),
            "automatic_retry": False,
        },
    )
    models, traces = {}, {}
    try:
        old = generate_panel(p, case, "warmup", 0, 0, 64, cost, "training_information")
        panels = [retain_panel(directory / "panels", "old", old)]
        write(directory / "OLD_PANEL.json", panels[0])
        new = generate_panel(
            p, case, "train", 1, 0, 24, cost, "training_information", clock=2
        )
        panels.append(retain_panel(directory / "panels", "new", new))
        write(directory / "NEW_PANEL.json", panels[1])
        warm = prepare(old["episodes"], old["labels"], {0: 1.0}, cost)
        replay = prepare(
            np.concatenate((old["episodes"], new["episodes"])),
            np.concatenate((old["labels"], new["labels"])),
            {0: 0.5, 1: 0.5},
            cost,
        )
        initial_id = None
        for label, strength in (("zero", 0.0), ("reg", 0.1)):
            initial = neural.initial_pair(case["seed"], l2=strength)
            this_id = identity(initial)
            if initial_id is not None and this_id != initial_id:
                raise ValueError("factor changed initialization")
            initial_id = this_id
            frozen = label + "_frozen"
            model, receipt = neural.fit_pair(
                initial, warm, 64, "parallel_joint", Budget(8192, 100000000)
            )
            models[frozen] = model
            add(cost, "training", receipt["costs"])
            traces[frozen] = receipt
            write(directory / ("TRACE_" + frozen + ".json.gz"), receipt)
            for suffix, mode in (
                ("jacobi", "parallel_joint"),
                ("sequential", "coupled_joint"),
            ):
                name = label + "_" + suffix
                model, receipt = neural.fit_pair(
                    models[frozen], replay, 128, mode, Budget(22528, 100000000)
                )
                models[name] = model
                add(cost, "training", receipt["costs"])
                traces[name] = receipt
                write(directory / ("TRACE_" + name + ".json.gz"), receipt)
        model, receipt = fit_linear(
            np.zeros(26), warm, 128, Budget(8192, 100000000), l2=0.1
        )
        models["ordinary_source"] = model
        add(cost, "training", receipt["costs"])
        traces["ordinary_source"] = receipt
        write(directory / "TRACE_ordinary_source.json.gz", receipt)
        model, receipt = fit_linear(
            model, replay, 256, Budget(22528, 100000000), l2=0.1
        )
        models["ordinary26"] = model
        add(cost, "training", receipt["costs"])
        traces["ordinary26"] = receipt
        write(directory / "TRACE_ordinary26.json.gz", receipt)
        model_rows = save_models(directory, models)
        summaries = {
            name: {
                "source": row["source"],
                "result": row["result"],
                "costs": row["costs"],
                "final": row["final"],
            }
            for name, row in traces.items()
        }
        record = {
            "status": "completed",
            "case": case,
            "source_pin": source_pin,
            "protocol_sha256": sha(Path(root) / "PROTOCOL.json"),
            "panels": panels,
            "models": model_rows,
            "trace_summary": summaries,
            "costs": cost,
            "timing": timing(start),
            "cost_scope": "Declared algorithmic counters; CPU includes unitemized copies, hashes and IO.",
            "calibration_labels_generated": False,
            "confirmation_labels_generated": False,
        }
        record_pin = write(directory / "RECORD.json", record)
        return {
            "case": case,
            "index_pin": seal(directory),
            "record_pin": record_pin,
            "costs": cost,
        }
    except Exception as error:
        partial = absorb_failure(cost, error, "training")
        write(
            directory / "FAILURE.json.gz",
            {
                "status": "failed",
                "error": repr(error),
                "costs": cost,
                "timing": timing(start),
                "partial_operator_receipt": partial,
                "cost_scope": "Declared algorithmic counters; incomplete calls remain bounded separately; CPU includes unmetered copying, hashing and IO.",
                "automatic_retry": False,
            },
        )
        raise


def seal_fits(root, p, source_pin):
    root = Path(root)
    registry = cases(p)
    bindings = fit_phase_registry(root, p, source_pin)
    if {x.name for x in (root / "fit").iterdir()} != {c["name"] for c in registry}:
        raise ValueError("exact complete fit registry required")
    rows, cost = [], {}
    for case in registry:
        directory = root / "fit" / case["name"]
        pin = sha(directory / "INDEX.json")
        binding = bindings[case["index"]]
        original = binding["case_result"]
        if original["index_pin"] != pin or original["record_pin"] != sha(
            directory / "RECORD.json"
        ):
            raise ValueError("case artifacts differ from original successful fit phase")
        verify(directory, pin)
        record = read(directory / "RECORD.json")
        models, model_rows = restore_models(directory)
        if (
            record["case"] != case
            or record["status"] != "completed"
            or record["source_pin"] != source_pin
            or record["protocol_sha256"] != sha(root / "PROTOCOL.json")
            or record["costs"] != original["costs"]
            or record["models"] != model_rows
        ):
            raise ValueError("case source or full model records differ")
        for name, row in record["trace_summary"].items():
            if row["result"] != identity(models[name]):
                raise ValueError("terminal model differs from fit trace")
            if name.endswith(("jacobi", "sequential")):
                frozen = name.split("_")[0] + "_frozen"
                if row["source"] != identity(models[frozen]):
                    raise ValueError("order arms did not share full warm source")
        add(cost, "fit", record["costs"])
        rows.append(
            {
                "case": case,
                "index_pin": pin,
                "record_pin": sha(directory / "RECORD.json"),
                "fit_phase": binding,
            }
        )
    body = {
        "status": "prepared",
        "source_pin": source_pin,
        "cases": rows,
        "protocol_sha256": sha(root / "PROTOCOL.json"),
        "costs": cost,
        "calibration_labels_generated": False,
        "confirmation_labels_generated": False,
    }
    name = "PROPOSED_FIT_SEAL.json"
    return {"prepared_path": name, "prepared_pin": write(root / name, body)}


def load_fits(root, p, source_pin, fit_pin):
    root = Path(root)
    sealed = require_final(root, "FIT_SEAL.json", fit_pin, "seal-fit", source_pin)
    bindings = fit_phase_registry(root, p, source_pin)
    if sealed["source_pin"] != source_pin or [
        r["case"] for r in sealed["cases"]
    ] != cases(p):
        raise ValueError("complete external fit seal differs")
    result = {}
    for row in sealed["cases"]:
        if row["fit_phase"] != bindings[row["case"]["index"]]:
            raise ValueError("original successful fit phase changed")
        directory = root / "fit" / row["case"]["name"]
        verify(directory, row["index_pin"])
        record = pinned(directory / "RECORD.json", row["record_pin"])
        models, model_rows = restore_models(directory)
        if model_rows != record["models"]:
            raise ValueError("loaded full checkpoint differs")
        result[row["case"]["name"]] = models
    return result, sealed


def margin(model, panel, cost, scope):
    before = identity(model)
    _, mem, linear = public_features(panel["episodes"])
    if isinstance(model, neural.Pair):
        meter = Ledger()
        try:
            logits = neural.predict(model, panel["episodes"], mem, meter, scope)
        finally:
            add(cost, scope, meter.totals())
        value = logits[:, 1] - logits[:, 0]
    else:
        value = linear @ model
        add(
            cost,
            scope,
            {"dense_mac": linear.size, "linear_prediction_rows": len(linear)},
        )
    if identity(model) != before or not np.isfinite(value).all():
        raise ValueError("prediction changed source or produced nonfinite values")
    return value
