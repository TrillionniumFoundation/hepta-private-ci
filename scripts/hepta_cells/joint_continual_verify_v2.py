"""Cold v2 artifact replay: saved arrays only; never train or generate labels.

Run as a fresh Python process. The frozen v1 primary/cost checker is reused with
an explicitly replaced read-only owner checker for v2's recorded adoption modes.
"""

import argparse
from functools import partial
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def load_core(source, manifest):
    path = source / "scripts/hepta_cells/joint_continual_verify.py"
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != manifest["hepta_cells/joint_continual_verify.py"]
    ):
        raise ValueError("frozen primary verifier differs")
    core = module(path, "joint_v2_frozen_primary")
    core.bind(source, manifest)
    return core


def panels(core, root, p, stage, seal_sha):
    directory = root / ("fit-panels" if stage == "fit" else "postseal-panels")
    index = core.read(directory / "INDEX.json")
    stream = [task for task in p["phases"] for _ in range(p["batches_per_phase"])]
    expected = (
        {f"prequential-{b}" for b in range(len(stream))}
        if stage == "postseal"
        else {"warmup", "old"}
        | {f"incoming-{b}" for b in range(len(stream))}
        | {
            f"{role}-{b}"
            for role in ("train", "gate")
            for b in range(len(stream) - p["feedback_delay_batches"])
        }
    )
    records = index["panels"]
    core.require(
        index["stage"] == stage
        and len(records) == len(expected)
        and {r["name"] for r in records} == expected,
        "retained panel set differs",
    )
    result = {}
    for row in records:
        name = row["name"]
        role, batch = (
            (name, 0)
            if name in ("warmup", "old")
            else (name.rsplit("-", 1)[0], int(name.rsplit("-", 1)[1]))
        )
        shared, hidden = role in ("warmup", "old"), role == "incoming"
        tick = (
            -1 if shared else batch if hidden else batch + p["feedback_delay_batches"]
        )
        task = 0 if shared else stream[batch]
        role_name = "train" if role in ("incoming", "prequential") else role
        metadata = dict(
            role=role_name,
            task=task,
            batch=batch,
            clock=None if shared or hidden else tick,
        )
        expected_arms = (
            ["shared"]
            if shared
            else p["arms"]
            if hidden
            else ["scoring-only-never-fit"]
            if stage == "postseal"
            else p["arms"][1:]
        )
        core.require(
            row["metadata"] == metadata
            and row["stage"] == stage
            and row["labelled"] is (not hidden)
            and [u["arm"] for u in row["uses"]] == expected_arms,
            "panel release/consumer metadata differs",
        )
        for use in row["uses"]:
            core.require(
                use["logical_tick"] == tick
                and use["sealed_sha256"] == (seal_sha if stage == "postseal" else None),
                "panel clock or seal differs",
            )
            core.require(
                set(use["clock"])
                == {
                    "perf_counter_ns",
                    "process_time_ns",
                    "thread_time_ns",
                    "pid",
                    "thread_id",
                }
                and all(type(x) is int and x >= 0 for x in use["clock"].values()),
                "runtime clock provenance differs",
            )
        core.require(
            row["file"] == name + ".npz"
            and core.sha(directory / row["file"]) == row["sha256"],
            "retained panel bytes differ",
        )
        with np.load(directory / row["file"], allow_pickle=False) as saved:
            data = {key: saved[key] for key in saved.files}
        n = (
            p["warmup_rows"]
            if role == "warmup"
            else p["gate_rows"]
            if role in ("old", "gate")
            else p["train_rows"]
        )
        core.require(
            set(data)
            == (
                {"features", "episodes"}
                if hidden
                else {"features", "episodes", "labels"}
            )
            and data["features"].shape == (n, 11)
            and data["episodes"].shape == (n, p["episode_length"], 5)
            and all(np.isfinite(v).all() for v in data.values()),
            "retained panel arrays differ",
        )
        if not hidden:
            core.require(
                data["labels"].shape == (n,)
                and data["labels"].dtype == np.int64
                and np.isin(data["labels"], [0, 1]).all(),
                "retained labels differ",
            )
        arrays = {
            key: dict(
                shape=list(value.shape),
                dtype=str(value.dtype),
                sha256=hashlib.sha256(
                    np.ascontiguousarray(value).tobytes()
                ).hexdigest(),
            )
            for key, value in data.items()
        }
        core.require(
            arrays == row["arrays"]
            and core.C.digest(dict(metadata=metadata, arrays=arrays))
            == row["content_digest"],
            "panel array identity differs",
        )
        result[name] = data
    core.require(
        {path.name for path in directory.iterdir()}
        == {"INDEX.json"} | {n + ".npz" for n in expected},
        "panel directory incomplete",
    )
    return result


def four(source, candidate, data):
    def split(model):
        m = model["cell"].head.predict(data["features"])
        q = model["kernel"]._model.forward(data["episodes"], np.zeros((len(m), 1)))
        return m[:, 1] - m[:, 0], q[:, 1] - q[:, 0]

    m0, q0 = split(source)
    m1, q1 = split(candidate)
    risks = [
        float(np.mean(np.logaddexp(0, np.where(data["labels"] == 1, -(m + q), m + q))))
        for m, q in ((m0, q0), (m1, q0), (m0, q1), (m1, q1))
    ]
    return dict(
        nll=risks,
        interaction=risks[3] - risks[1] - risks[2] + risks[0],
        bound=float(np.mean(np.abs((m1 - m0) * (q1 - q0)))) / 4,
    )


def training_data(core, receipt, data):
    target = data["labels"]
    items = [
        core.S._digest("array", row.dtype.str, row.shape, row.tobytes())
        for row in data["features"]
    ]
    mem = core.S._digest(
        "semantic-dataset-v1", *items, target.shape, target.dtype.str, target.tobytes()
    )
    pred = core.T._digest_arrays(
        dict(
            episodes=data["episodes"],
            actions=np.zeros((len(target), 1)),
            allowed=np.eye(2, dtype=bool)[target],
        )
    )
    core.require(
        receipt["mem"]["dataset_digest"] == mem
        and receipt["pred"]["data_sha256"] == pred,
        "training receipt differs from retained arrays",
    )


def fit_seal(core, root, expected_sha):
    path = root / "FIT_EVIDENCE.json"
    core.require(core.sha(path) == expected_sha, "fit evidence seal differs")
    rows = core.read(path)["files"]
    core.require(len(rows) == len({r["path"] for r in rows}), "duplicate fit artifact")
    for row in rows:
        target = (root / row["path"]).resolve()
        core.require(
            target.is_relative_to(root.resolve())
            and target.stat().st_size == row["bytes"]
            and core.sha(target) == row["sha256"],
            "fit artifact differs: " + row["path"],
        )
    expected = {
        str(f.relative_to(root))
        for directory in ("models", "warmup-model", "fit-panels")
        for f in (root / directory).rglob("*")
        if f.is_file()
    } | {
        "TRAINING_TRACE.json",
        "sequential.sqlite",
        "joint.sqlite",
        "enumeration.sqlite",
    }
    core.require({r["path"] for r in rows} == expected, "fit artifact set incomplete")


def replay_extra(core, root, sealed, p, seal_sha):
    trace, report = (
        core.read(root / "TRAINING_TRACE.json"),
        core.read(root / "CONFIRMATION.json"),
    )
    fit, post = (
        panels(core, root, p, "fit", seal_sha),
        panels(core, root, p, "postseal", seal_sha),
    )
    for row in sealed["models"]:
        core.require(
            core.sha(root / "models" / (row["name"] + "-mem.npz"))
            == row["mem_checkpoint_sha256"],
            "MEM checkpoint bytes differ",
        )
    models = {
        r["name"]: core.restore(root / "models", r, p, sealed["seed"])
        for r in sealed["models"]
    }
    pre = core.restore(
        root / "warmup-model", trace["prewarmup_model"], p, sealed["seed"]
    )
    core.training(trace["warmup_receipt"], pre, models["initial"], p, warm=True)
    training_data(core, trace["warmup_receipt"], fit["warmup"])
    core.near(
        trace["old_anchor"],
        core.score(models["initial"], fit["old"])["nll"],
        "old anchor differs",
    )
    stream = [task for task in p["phases"] for _ in range(p["batches_per_phase"])]
    count = 0
    for arm in p["arms"]:
        tr, out = trace["arms"][arm], report["arms"][arm]
        for batch, event in enumerate(tr["events"]):
            source, candidate = [
                models[f"{arm}-{batch}-{tag}"] for tag in ("source", "candidate")
            ]
            training_data(core, event["training"], fit[f"train-{batch}"])
            for name, data in (
                ("old", fit["old"]),
                ("current_task", fit[f"gate-{batch}"]),
            ):
                wanted = four(source, candidate, data)
                core.require(
                    abs(wanted["interaction"]) <= wanted["bound"] + 1e-10,
                    "gate interaction bound differs",
                )
                for key in wanted:
                    core.near(
                        event["evaluation"][name][key],
                        wanted[key],
                        "retained gate risk differs",
                    )
                count += 1
        current = models["initial"].copy()
        core.require(
            len(tr["pre_feedback_margins"]) == len(out["prequential"]) == len(stream),
            "prequential stream incomplete",
        )
        for tick, task in enumerate(stream):
            data = dict(
                fit[f"incoming-{tick}"], labels=post[f"prequential-{tick}"]["labels"]
            )
            for key in ("features", "episodes"):
                core.require(
                    np.array_equal(data[key], post[f"prequential-{tick}"][key]),
                    "post-seal input differs from online input",
                )
            core.near(
                tr["pre_feedback_margins"][tick],
                core.margin(current, data),
                "online prediction differs",
            )
            wanted = core.score(current, data)
            row = out["prequential"][tick]
            core.require(
                row["tick"] == tick and row["task"] == task,
                "prequential row identity differs",
            )
            for key in wanted:
                core.near(row[key], wanted[key], "prequential risk differs")
            released = tick - p["feedback_delay_batches"]
            if arm != "frozen" and released >= 0:
                event = tr["events"][released]
                candidate = models[f"{arm}-{released}-candidate"]
                for i in event["evaluation"]["selected"]:
                    key = ("cell", "kernel")[i]
                    current[key] = candidate[key]
        core.near(
            out["mean_prequential_nll"],
            float(np.mean([r["nll"] for r in out["prequential"]])),
            "mean prequential differs",
        )
        for row in out["interactions"]:
            family = p["confirmation_families"].index(row["family"])
            with np.load(
                root / f"confirmation-{row['task']}-{family}.npz", allow_pickle=False
            ) as archive:
                data = dict(archive)
            source, candidate = [
                models[f"{arm}-{row['release_batch']}-{tag}"]
                for tag in ("source", "candidate")
            ]
            for key, value in four(source, candidate, data).items():
                core.near(row[key], value, "confirmation interaction differs")
    return count


def verify(root, source, require_confirmation=False):
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    core = load_core(source, protocol["source_sha256"])
    before = {
        str(f.relative_to(root)): core.sha(f) for f in root.rglob("*") if f.is_file()
    }
    p, seal, result = (
        protocol["protocol"],
        core.read(root / "SEALED_MODELS.json"),
        core.read(root / "RESULT.json"),
    )
    original = (
        source / "research/seven_cell_audit_20261219/joint_continual_protocol_v2.json"
    )
    core.require(
        core.read(original) == p
        and core.sha(original) == protocol["protocol_sha256"]
        and p["schema"] == "hepta.joint-continual-protocol.v2"
        and p["primary_comparison"] == "joint_minus_enumeration"
        and p["arms"] == ["frozen", "sequential", "joint", "enumeration"],
        "frozen v2 protocol differs",
    )
    part, smoke = protocol["partition"], protocol["smoke"]
    core.require(
        part in ("development", "confirmation")
        and (not smoke or part == "development")
        and (not require_confirmation or part == "confirmation"),
        "wrong confirmation partition",
    )
    seeds = p[part + "_seeds"][:1] if smoke else p[part + "_seeds"]
    rhos = [1] if smoke else list(range(len(p["correlations"])))
    expected = {(s, r) for s in seeds for r in rhos}
    core.require(
        protocol["seeds"] == seeds
        and protocol["correlation_indices"] == rhos
        and {f.name for f in root.iterdir() if f.is_dir()}
        == {f"{s}-{r}" for s, r in expected},
        "case directories/sample differ",
    )
    core.require(
        len(seal["cases"]) == len(seal["fit_artifacts"]) == len(expected)
        and {(c["seed"], c["rho"]) for c in seal["cases"]}
        == {(c["seed"], c["rho"]) for c in seal["fit_artifacts"]}
        == expected,
        "global case/fit seals incomplete",
    )
    core.require(
        seal["protocol_digest"] == core.C.digest(p)
        and seal["protocol_sha256"] == protocol["protocol_sha256"]
        and protocol["confirmation_generated"] is False
        and seal["confirmation_generated"] is False
        and "FAILED.json" not in before,
        "global protocol/seal differs",
    )
    helper_path = Path(__file__).with_name("joint_continual_verify_owner_v2.py")
    helper_sha = core.sha(helper_path)
    helper = module(helper_path, "joint_v2_owner_replay")
    # Explicit verification adapter only: no owner operation or artifact changes.
    core.owner = partial(helper.verify_owner, core)
    fits = {(c["seed"], c["rho"]): c["sha256"] for c in seal["fit_artifacts"]}
    cases, gate_panels = {}, 0
    for row in seal["cases"]:
        key = row["seed"], row["rho"]
        directory = root / f"{key[0]}-{key[1]}"
        fit_seal(core, directory, fits[key])
        cases[key] = core.case(directory, row, p)
        gate_panels += replay_extra(
            core, directory, row, p, core.sha(root / "SEALED_MODELS.json")
        )
    aggregate = []
    for seed in seeds:
        arms = {a: float(np.mean([cases[seed, r][a] for r in rhos])) for a in p["arms"]}
        aggregate.append(
            dict(
                seed=seed,
                arms=arms,
                joint_minus_enumeration=arms["joint"] - arms["enumeration"],
                joint_minus_sequential=arms["joint"] - arms["sequential"],
                enumeration_minus_sequential=arms["enumeration"] - arms["sequential"],
            )
        )
    core.require(
        result["schema"] == "hepta.joint-continual-result.v2"
        and result["status"] == "COMPLETED_DESCRIPTIVE"
        and result["primary_comparison"] == "joint_minus_enumeration"
        and result["partition"] == part
        and result["smoke"] == smoke
        and result["seed_groups"] == len(seeds)
        and result["total_cases"] == len(cases)
        and len(result["seed_aggregates"]) == len(aggregate)
        and all(
            result[k] is False
            for k in ("inferential_claims", "native_adoption", "rsi_claim")
        ),
        "result scope/denominator differs",
    )
    for actual, wanted in zip(result["seed_aggregates"], aggregate):
        core.require(
            actual["seed"] == wanted["seed"]
            and set(actual) == set(wanted)
            and set(actual["arms"]) == set(p["arms"]),
            "seed aggregate fields differ",
        )
        for arm in p["arms"]:
            core.near(actual["arms"][arm], wanted["arms"][arm], "seed mean differs")
        for key in (
            "joint_minus_enumeration",
            "joint_minus_sequential",
            "enumeration_minus_sequential",
        ):
            core.near(actual[key], wanted[key], "seed contrast differs")
    primary = float(np.mean([r["joint_minus_enumeration"] for r in aggregate]))
    core.near(result["primary_mean_delta"], primary, "primary contrast differs")
    core.require(
        before
        == {
            str(f.relative_to(root)): core.sha(f)
            for f in root.rglob("*")
            if f.is_file()
        },
        "input artifacts changed",
    )
    core.require(
        all(
            core.sha(source / "scripts" / k) == v
            for k, v in protocol["source_sha256"].items()
        )
        and core.sha(helper_path) == helper_sha,
        "verifier/replay source changed",
    )
    return dict(
        status="VERIFIED",
        cases=len(cases),
        seed_groups=len(seeds),
        primary_mean_delta=primary,
        gate_panels_recomputed=gate_panels,
        seed_aggregates=aggregate,
        input_sha256=before,
        source_manifest=protocol["source_sha256"],
        owner_verifier_sha256=helper_sha,
        frozen_primary_verifier_sha256=core.sha(Path(core.__file__)),
        inferential_claims=False,
        limits="Saved warmup/old/train/gate arrays and release clocks, receipt dataset identities, model/Adam identities, owner observations/consumption/modes, gate/confirmation/prequential risks and seed primary recomputed or checked. No optimizer-step replay, label-origin/custody, multi-writer single-cell full-population CAS, or physical-total-cost proof. Raw NLL remains descriptive only.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--require-confirmation", action="store_true")
    args = parser.parse_args()
    root, output = args.run.resolve(), args.output.resolve()
    if output.is_relative_to(root) or output.exists():
        raise ValueError("output must be new and outside the run")
    started = time.perf_counter()
    try:
        result = verify(root, args.source.resolve(), args.require_confirmation)
    except Exception as error:
        result = dict(status="REJECTED", error=f"{type(error).__name__}: {error}")
    result.update(
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(),
        numpy=np.__version__,
        wall_seconds=time.perf_counter() - started,
    )
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
    print(
        json.dumps(
            {
                k: v
                for k, v in result.items()
                if k not in ("input_sha256", "source_manifest", "seed_aggregates")
            }
        )
    )
    return 0 if result["status"] == "VERIFIED" else 1


if __name__ == "__main__":
    sys.exit(main())
