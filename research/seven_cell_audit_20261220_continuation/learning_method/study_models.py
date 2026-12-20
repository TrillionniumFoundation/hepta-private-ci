"""Complete checkpoint restoration and inference-only frozen prediction profiles."""

import numpy as np
from learning_core import Ledger, digest_array, public_features
from neural_fit import Pair, arrays, pair_identity, predict, restore
from study_io import add, read, save_arrays, sha, write

MODEL_NAMES = {
    "neural_source",
    "parallel_joint",
    "coupled_joint",
    "ordinary_source",
    "ordinary26",
}
ARMS = ["frozen_joint", "ordinary26", "parallel_joint", "coupled_joint"]


def model_identity(model):
    return pair_identity(model) if isinstance(model, Pair) else digest_array(model)


def retain_models(directory, models, p, costs):
    if set(models) != MODEL_NAMES:
        raise ValueError("complete three-pair/two-linear case required")
    rows = {}
    for name, model in sorted(models.items()):
        relative = "models/" + name + ".npz"
        values = (
            arrays(model) if isinstance(model, Pair) else {"beta": np.asarray(model)}
        )
        pin = save_arrays(directory / relative, **values)
        row = {
            "kind": "joint_pair" if isinstance(model, Pair) else "ordinary26",
            "path": relative,
            "sha256": pin,
            "identity": model_identity(model),
            "numeric_values": sum(value.size for value in values.values()),
        }
        if isinstance(model, Pair):
            row["configuration"] = model.pred.config
        else:
            row["specification"] = p["ordinary26"]
        rows[name] = row
        add(
            costs,
            "checkpoint",
            {
                "files": 1,
                "bytes": (directory / relative).stat().st_size,
                "numeric_values": row["numeric_values"],
            },
        )
    write(directory / "MODELS.json", rows)
    return rows


def restore_models(directory, case, p, costs):
    records = read(directory / "MODELS.json")
    if set(records) != MODEL_NAMES:
        raise ValueError("complete model set missing")
    models = {}
    for name, row in sorted(records.items()):
        path = directory / row["path"]
        if row["path"] != "models/" + name + ".npz" or sha(path) != row["sha256"]:
            raise ValueError("model path or byte identity differs")
        with np.load(path, allow_pickle=False) as saved:
            values = {key: saved[key].copy() for key in saved.files}
        if row["kind"] == "joint_pair":
            if name not in ("neural_source", "parallel_joint", "coupled_joint"):
                raise ValueError("wrong pair checkpoint role")
            if row["configuration"].get("seed") != case["seed"]:
                raise ValueError("model source seed differs from case")
            model = restore(values, row["configuration"])
            for group in (model.pred.params, model.pred.m, model.pred.v):
                for value in group.values():
                    value.setflags(write=False)
            model.mem_weight.setflags(write=False)
            model.mem_bias.setflags(write=False)
        elif row["kind"] == "ordinary26":
            if name not in ("ordinary_source", "ordinary26") or set(values) != {"beta"}:
                raise ValueError("wrong ordinary checkpoint role")
            model = values["beta"]
            if (
                model.shape != (26,)
                or model.dtype != np.float64
                or not np.isfinite(model).all()
                or row["specification"] != p["ordinary26"]
            ):
                raise ValueError("ordinary checkpoint specification differs")
            model.setflags(write=False)
        else:
            raise ValueError("unknown checkpoint kind")
        if model_identity(model) != row["identity"]:
            raise ValueError("full restored model/optimizer identity differs")
        add(
            costs,
            "restoration",
            {
                "pair_models": int(isinstance(model, Pair)),
                "linear_models": int(not isinstance(model, Pair)),
                "checkpoint_files": 1,
                "checkpoint_bytes": path.stat().st_size,
                "numeric_values": sum(v.size for v in values.values()),
            },
        )
        models[name] = model
    models["frozen_joint"] = models["neural_source"]
    return models, records


def panel_features(data, costs, scope):
    task, mem, ordinary = public_features(data["episodes"])
    add(
        costs,
        scope,
        {"public_context_scalar_products": 6 * len(task), "feature_rows": len(task)},
    )
    if not np.array_equal(mem, data["features"]):
        raise ValueError("saved public features differ from episode")
    return mem, ordinary


def margin(model, data, features, costs, scope):
    before = model_identity(model)
    if isinstance(model, Pair):
        ledger = Ledger()
        try:
            logits = predict(model, data["episodes"], features[0], ledger, scope)
        finally:
            add(costs, scope, ledger.totals())
        output = logits[:, 1] - logits[:, 0]
        add(costs, scope, {"margin_scalar_subtractions": len(output)})
    else:
        output = features[1] @ model
        add(
            costs,
            scope,
            {"dense_mac": 26 * len(output), "linear_forward_rows": len(output)},
        )
    if not np.isfinite(output).all() or model_identity(model) != before:
        raise ValueError("inference mutated a model or produced a nonfinite margin")
    return output
