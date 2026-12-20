"""Cold read-only artifact verifier: saved-label scoring, never training or selection.
--source selects frozen code. Receipts do not authenticate training or label origin."""

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sqlite3
import sys
import time

import numpy as np


def require(value, message):
    if not value:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def decode(text):
    return json.loads(
        text,
        object_pairs_hook=unique,
        parse_constant=lambda x: require(False, "nonfinite JSON"),
    )


def read(path):
    return decode(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def near(actual, expected, label):
    require(
        np.shape(actual) == np.shape(expected)
        and np.isfinite(actual).all()
        and np.allclose(actual, expected, rtol=1e-10, atol=1e-10),
        label,
    )


def bind(source, manifest):
    scripts = source / "scripts"
    require(manifest, "empty source manifest")
    for name, value in manifest.items():
        path = (scripts / name).resolve()
        require(
            path.is_relative_to(scripts.resolve()) and sha(path) == value,
            "source mismatch: " + name,
        )
    require(
        not any(
            n.startswith(("hepta_cells.", "hepta_pred1.")) and n != __name__
            for n in sys.modules
        ),
        "fresh process required",
    )
    sys.path.insert(0, str(scripts))
    for name in ("hepta_cells", "hepta_pred1"):
        if name in sys.modules:
            sys.modules[name].__path__ = [str(scripts / name)]
    modules = {
        n: importlib.import_module("hepta_cells." + n)
        for n in (
            "bundle",
            "component_types",
            "semantic",
            "semantic_component",
            "temporal",
            "temporal_component",
        )
    }
    for name, module in tuple(sys.modules.items()):
        if name.startswith(("hepta_cells.", "hepta_pred1.")) and name != __name__:
            path = Path(module.__file__).resolve()
            require(
                path.is_relative_to(scripts.resolve())
                and str(path.relative_to(scripts)) in manifest,
                "unlisted replay source",
            )
    globals().update(
        B=modules["bundle"],
        C=modules["component_types"],
        S=modules["semantic"],
        SC=modules["semantic_component"],
        T=modules["temporal"],
        TC=modules["temporal_component"],
    )


def restore(root, row, p, seed):
    with np.load(root / (row["name"] + "-mem.npz"), allow_pickle=False) as data:
        require(
            len(data.files) == 2 and set(data.files) == {"first", "bias"},
            "MEM arrays differ",
        )
        require(
            data["first"].shape == (11, 2)
            and data["bias"].shape == (2,)
            and all(data[k].dtype == np.float64 for k in data.files),
            "MEM shape/dtype differs",
        )
        head = S.LocalHead(data["first"], data["bias"])
    binding = S.SemanticBinding(
        *(C.digest(["joint-continual-input-v1", n]) for n in B.REQUIRED[:5])
    )
    cell = S.SemanticCell(
        "mem", binding, head, S.LocalObjective("cross_entropy", 2, "released-label")
    )
    bundles = [B.Bundle(**b) for b in row["bundles"]]
    require(
        len(bundles) == 2 and bundles[0].components == SC.semantic_components(cell),
        "MEM binding differs",
    )
    kernel, state = T.TemporalKernel.restore_checkpoint(
        root / (row["name"] + "-pred.npz"),
        expected_sha256=row["pred_checkpoint_sha256"],
        cell_id="pred",
        config=T.TemporalConfig(5, 1, 2, hidden_dim=p["hidden_dim"], seed=seed),
    )
    pred = TC.TemporalComponent(kernel, bundles[1], "sealed")
    require(state == kernel.initial_state("sealed"), "sealed PRED state is not fresh")
    identities = [
        C.ComponentIdentity("shared-semantic-v1", bundles[0].digest()).digest,
        pred.identity.digest,
    ]
    require(
        identities == row["identities"]
        and kernel.optimizer_sha256 == row["optimizer_sha256"],
        "model/optimizer identity differs",
    )
    return dict(cell=cell, kernel=kernel, bundles=bundles, ids=identities)


def training(receipt, source, candidate, p, warm=False):
    m, q = receipt["mem"], receipt["pred"]
    n, ms, ps = (
        (p["warmup_rows"], p["warmup_steps"], p["warmup_steps"])
        if warm
        else (p["train_rows"], p["mem_steps"], p["pred_steps"])
    )
    require(
        m["status"] == "completed"
        and m["requested_steps"] == m["completed_steps"] == ms
        and m["items"] == n,
        "MEM steps/items differ",
    )
    require(
        q["status"] == "completed_candidate_only"
        and q["requested_updates"] == ps
        and len(q["losses"]) == ps
        and q["batch_episodes"] == n
        and q["events_per_episode"] == p["episode_length"],
        "PRED steps/items differ",
    )
    require(
        m["learning_rate"] == p["mem_learning_rate"]
        and q["learning_rate"] == p["pred_learning_rate"]
        and q["gradient_norm_cap"] == p["gradient_clip"]
        and q["optimizer"] == "adam",
        "training rule differs",
    )
    require(
        m["candidate_bundle_digest"] == candidate["bundles"][0].digest()
        and q["candidate_weights_sha256"] == candidate["kernel"].weights_sha256
        and q["candidate_optimizer_sha256"] == candidate["kernel"].optimizer_sha256,
        "candidate receipt differs",
    )
    for i, dataset in enumerate((m["dataset_digest"], q["data_sha256"])):
        require(
            candidate["bundles"][i].training_lineage["dataset"] == dataset
            and candidate["bundles"][i].training_lineage["evaluation_profile"]
            == C.digest(p),
            "training lineage differs",
        )
    start = 0 if source is None else source["kernel"]._model.steps
    require(
        0 <= q["validated_updates"] <= ps
        and candidate["kernel"]._model.steps - start == q["validated_updates"],
        "Adam step history differs",
    )
    if source is not None:
        require(
            m["source_digest"] == source["cell"].digest
            and m["source_bundle_digest"] == source["bundles"][0].digest()
            and q["parent_weights_sha256"] == source["kernel"].weights_sha256
            and q["parent_optimizer_sha256"] == source["kernel"].optimizer_sha256,
            "parent receipt differs",
        )
        require(
            all(
                b.rollback_predecessor == s.digest()
                for b, s in zip(candidate["bundles"], source["bundles"])
            ),
            "candidate predecessor differs",
        )


def cost(p, n):
    h, t = p["hidden_dim"], p["episode_length"]
    head = (h + 1) * h + 2 * h
    return (
        22 * n,
        n * (3 * t * (5 * h + h * h) + head),
        n * (t * (30 * h + 9 * h * h) + 3 * head + 1),
    )


def owner(root, arm, models, trace, p, seed, rho):
    path = root / (arm + ".sqlite")
    wal = Path(str(path) + "-wal")
    require(not wal.exists() or wal.stat().st_size == 0, "owner has an uncollected WAL")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    try:
        require(
            db.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
            "owner database integrity failed",
        )
        require(
            set(trace["retained_owner_rows"])
            == {
                "cells",
                "intents",
                "history",
                "checkpoints",
                "population_consumed",
                "group_adoptions",
            },
            "retained tables differ",
        )
        for table, count in trace["retained_owner_rows"].items():
            require(
                db.execute("SELECT count(*) FROM " + table).fetchone()[0] == count,
                "retained row count differs",
            )
        intents = {
            (r["partition"], r["request"]): dict(r)
            for r in db.execute("SELECT * FROM intents")
        }
        expected, consumed, pending, current, epochs, work, groups = (
            set(),
            set(),
            [set(), set()],
            models["initial"]["ids"][:],
            [0, 0],
            0,
            set(),
        )
        for batch, event in enumerate(trace["events"]):
            src, cand = (
                models[f"{arm}-{batch}-{tag}"] for tag in ("source", "candidate")
            )
            require(src["ids"] == current, "candidate source is stale")
            training(event["training"], src, cand, p)
            e = event["evaluation"]
            require(
                e["arm"] == arm
                and e["released_batch"] == batch
                and e["tick"] == batch + p["feedback_delay_batches"],
                "feedback release differs",
            )
            require(
                all(len(e[k]["nll"]) == 4 for k in ("old", "current_task")),
                "gate combinations incomplete",
            )
            near(
                e["gate"],
                (np.asarray(e["old"]["nll"]) + e["current_task"]["nll"]) / 2,
                "gate composition differs",
            )
            order = [0, 1] if (seed + rho + batch) % 2 == 0 else [1, 0]
            selected, state = [], 0
            for i in [2] if arm == "joint" else order:
                target = 3 if i == 2 else state | (1 << i)
                if (
                    e["gate"][target]
                    <= e["gate"][state] - p["minimum_gate_improvement"]
                    and e["old"]["nll"][target]
                    <= e["anchor"] + p["old_task_tolerance_nll"]
                ):
                    selected.extend([0, 1] if i == 2 else [i])
                    state = target
            require(
                e["order"] == order and e["selected"] == selected,
                "admission policy differs",
            )
            for i, name in enumerate(("mem", "pred")):
                part = C.Partition(
                    "principal:joint-study", "agent:joint-study", name, f"batch:{batch}"
                ).digest
                requests = (
                    ["inputs"]
                    if i == 0
                    else [
                        f"{r}:{t}"
                        for r in range(p["train_rows"])
                        for t in range(p["episode_length"])
                    ]
                )
                for request in requests:
                    key = (part, request)
                    row = intents[key]
                    r = decode(row["receipt"])
                    require(
                        row["status"] == r["status"] == "committed"
                        and r["state_applied"] is True
                        and C.ComponentIdentity(**decode(row["identity"])).digest
                        == r["identity_digest"]
                        == src["ids"][i]
                        and r["population"]["logical_epoch"] == epochs[i],
                        "observation receipt differs",
                    )
                    require(
                        r["partition_digest"] == part and r["request_id"] == request,
                        "observation binding differs",
                    )
                    require(
                        row["fingerprint"]
                        == C.digest(
                            [
                                src["ids"][i],
                                row["generation"],
                                row["payload"],
                                row["view"],
                                row["budget"],
                            ]
                        ),
                        "observation payload fingerprint differs",
                    )
                    require(
                        r["work_units"]
                        == (
                            123 * p["train_rows"]
                            if i == 0
                            else sum(
                                a.size for a in src["kernel"]._model.params.values()
                            )
                        ),
                        "observation work differs",
                    )
                    expected.add(key)
                    pending[i].add(key)
                    work += r["work_units"]
            used = set().union(*(pending[i] for i in selected)) if selected else set()
            require(
                event["adoption"]["consumed"] == len(used),
                "observation consumption differs",
            )
            consumed.update(used)
            for i in selected:
                pending[i].clear()
                current[i] = cand["ids"][i]
                epochs[i] += 1
            receipts = event["adoption"]["receipts"]
            require(
                len(receipts)
                == (int(bool(selected)) if arm == "joint" else len(selected)),
                "adoption receipt count differs",
            )
            for receipt in receipts:
                checks = (
                    [receipt]
                    if arm == "sequential"
                    else list(receipt["checkpoints"].values())
                )
                if arm == "joint":
                    groups.add(receipt["group_digest"])
                    saved = db.execute(
                        "SELECT receipt FROM group_adoptions WHERE digest=?",
                        (receipt["group_digest"],),
                    ).fetchone()
                    require(
                        saved is not None
                        and decode(saved[0]) == receipt
                        and receipt["qualification"]["evaluation_digest"]
                        == C.digest(e),
                        "group receipt differs",
                    )
                for checkpoint in checks:
                    saved = db.execute(
                        "SELECT snapshot FROM checkpoints WHERE digest=?",
                        (checkpoint["digest"],),
                    ).fetchone()
                    require(
                        saved is not None
                        and hashlib.sha256(saved[0].encode()).hexdigest()
                        == checkpoint["digest"]
                        and dict(digest=checkpoint["digest"], **decode(saved[0]))
                        == checkpoint,
                        "adoption checkpoint differs",
                    )
            if (e["tick"] + 1) % p["batches_per_phase"] == 0:
                require(
                    models[f"{arm}-phase-{(e['tick'] + 1) // p['batches_per_phase']}"][
                        "ids"
                    ]
                    == current,
                    "phase model differs",
                )
        require(
            set(intents) == expected
            and set(
                map(
                    tuple,
                    db.execute("SELECT partition,request FROM population_consumed"),
                )
            )
            == consumed,
            "owner observations incomplete",
        )
        require(
            {r[0] for r in db.execute("SELECT digest FROM group_adoptions")} == groups,
            "group history differs",
        )
        count = len(trace["events"])
        require(
            trace["retained_owner_rows"]["cells"] == 7 + 2 * count,
            "owner partitions incomplete",
        )
        retained = 7 + count * (p["train_rows"] + 1) + sum(epochs)
        require(
            all(
                trace["retained_owner_rows"][k] == retained
                for k in ("history", "checkpoints")
            ),
            "reset/adoption history incomplete",
        )
        for i, name in enumerate(("mem", "pred")):
            row = db.execute(
                "SELECT identity,epoch FROM population_current WHERE cell_id=?", (name,)
            ).fetchone()
            require(
                C.ComponentIdentity(**decode(row[0])).digest == current[i]
                and row[1] == epochs[i],
                "final owner version differs",
            )
        require(work == trace["costs"]["owner_work_units"], "owner cost differs")
        return work
    finally:
        db.close()


def margin(model, data):
    a = model["cell"].head.predict(data["features"])
    b = model["kernel"]._model.forward(data["episodes"], np.zeros((len(a), 1)))
    return a[:, 1] - a[:, 0] + b[:, 1] - b[:, 0]


def score(model, data):
    z = margin(model, data)
    return dict(
        nll=float(np.mean(np.logaddexp(0, np.where(data["labels"] == 1, -z, z)))),
        error=float(np.mean((z > 0) != data["labels"])),
    )


def case(root, sealed, p):
    seed, rho = sealed["seed"], sealed["rho"]
    t, result = read(root / "TRAINING_TRACE.json"), read(root / "CONFIRMATION.json")
    require(
        t["seed"] == result["seed"] == seed
        and t["correlation"] == result["correlation"] == p["correlations"][rho]
        and set(t["arms"]) == set(result["arms"]) == set(p["arms"]),
        "case identity/arms differ",
    )
    rounds = len(p["phases"]) * p["batches_per_phase"] - p["feedback_delay_batches"]
    names = {"initial"} | {
        f"{a}-phase-{i + 1}" for a in p["arms"] for i in range(len(p["phases"]))
    }
    names |= {
        f"{a}-{i}-{tag}"
        for a in p["arms"][1:]
        for i in range(rounds)
        for tag in ("source", "candidate")
    }
    require(
        len(sealed["models"]) == len(names)
        and {r["name"] for r in sealed["models"]} == names,
        "sealed model set incomplete",
    )
    require(
        {f.name for f in (root / "models").iterdir()}
        == {n + "-" + k + ".npz" for n in names for k in ("mem", "pred")},
        "model files incomplete",
    )
    models = {r["name"]: restore(root / "models", r, p, seed) for r in sealed["models"]}
    training(t["warmup_receipt"], None, models["initial"], p, warm=True)
    panels, values = {}, {}
    for task in range(3):
        for family in range(2):
            with np.load(
                root / f"confirmation-{task}-{family}.npz", allow_pickle=False
            ) as data:
                require(
                    len(data.files) == 3
                    and set(data.files) == {"episodes", "features", "labels"},
                    "confirmation fields differ",
                )
                d = {k: data[k] for k in data.files}
            n = p["confirmation_rows"]
            require(
                d["episodes"].shape == (n, p["episode_length"], 5)
                and d["features"].shape == (n, 11)
                and d["labels"].shape == (n,)
                and np.isin(d["labels"], [0, 1]).all()
                and all(np.isfinite(v).all() for v in d.values()),
                "confirmation data differ",
            )
            panels[task, family] = d
    mf, pf, step = cost(p, p["train_rows"])
    gf = sum(cost(p, p["gate_rows"])[:2])
    cf = sum(cost(p, p["confirmation_rows"])[:2])
    wm, _, ws = cost(p, p["warmup_rows"])
    expected_warm = dict(
        training_dense_mac=(2 * p["warmup_steps"] + 2) * wm + p["warmup_steps"] * ws,
        mem_steps=p["warmup_steps"],
        pred_steps=p["warmup_steps"],
        training_examples_per_cell=p["warmup_rows"],
        initial_gate_dense_mac=gf,
    )
    require(
        all(t["common_warmup_cost"][k] == v for k, v in expected_warm.items()),
        "warmup cost differs",
    )
    for arm in p["arms"]:
        tr, report = t["arms"][arm], result["arms"][arm]
        require(
            len(tr["events"]) == (0 if arm == "frozen" else rounds),
            "released candidate rounds incomplete",
        )
        expected = dict(
            online_dense_mac=len(p["phases"]) * p["batches_per_phase"] * (mf + pf)
        )
        if arm != "frozen":
            require(
                all(e["evaluation"]["anchor"] == t["old_anchor"] for e in tr["events"]),
                "old anchor changed",
            )
            work = owner(root, arm, models, tr, p, seed, rho)
            expected.update(
                training_dense_mac=rounds
                * ((2 * p["mem_steps"] + 2) * mf + p["pred_steps"] * step),
                mem_steps=rounds * p["mem_steps"],
                pred_steps=rounds * p["pred_steps"],
                training_examples_per_cell=rounds * p["train_rows"],
                gate_dense_mac=4 * rounds * gf,
                observation_dense_mac=rounds
                * (
                    mf
                    + p["train_rows"]
                    * 3
                    * p["episode_length"]
                    * (5 * p["hidden_dim"] + p["hidden_dim"] ** 2)
                ),
                owner_work_units=work,
            )
        else:
            require(
                all(
                    models[f"{arm}-phase-{i + 1}"]["ids"] == models["initial"]["ids"]
                    for i in range(len(p["phases"]))
                ),
                "frozen baseline changed",
            )
        require(tr["costs"] == expected, "training/selection cost differs")
        rows, phase_values = [], []
        for phase in range(len(p["phases"])):
            risks = []
            for task in sorted(set(p["phases"][: phase + 1])):
                for family in range(2):
                    row = dict(
                        phase=phase,
                        task=task,
                        family=p["confirmation_families"][family],
                        **score(
                            models[f"{arm}-phase-{phase + 1}"], panels[task, family]
                        ),
                    )
                    if task == 0:
                        row["old_task_gap"] = (
                            row["nll"]
                            - score(models["initial"], panels[task, family])["nll"]
                        )
                    rows.append(row)
                    risks.append(row["nll"])
            phase_values.append(float(np.mean(risks)))
        require(len(report["rows"]) == len(rows), "confirmation rows incomplete")
        for actual, wanted in zip(report["rows"], rows):
            require(
                set(actual) == set(wanted)
                and all(actual[k] == wanted[k] for k in ("phase", "task", "family")),
                "confirmation row identity differs",
            )
            near(
                [actual[k] for k in wanted if k not in ("phase", "task", "family")],
                [wanted[k] for k in wanted if k not in ("phase", "task", "family")],
                "confirmation scores differ",
            )
        near(report["phase_nll"], phase_values, "phase scores differ")
        values[arm] = float(np.mean(phase_values))
        near(report["primary_nll"], values[arm], "case primary differs")
        expected["confirmation_dense_mac"] = len(rows) * cf
        if arm != "frozen":
            expected["confirmation_interaction_dense_mac"] = 4 * rounds * cf
        wanted = (
            {
                (b, p["phases"][b // p["batches_per_phase"]], f)
                for b in range(rounds)
                for f in p["confirmation_families"]
            }
            if arm != "frozen"
            else set()
        )
        require(
            len(report["interactions"]) == len(wanted)
            and {
                (r["release_batch"], r["task"], r["family"])
                for r in report["interactions"]
            }
            == wanted,
            "four-combination panels incomplete",
        )
        require(
            report["costs"] == expected
            and result["shared_confirmation_cost"]
            == {"confirmation_dense_mac": 2 * cf},
            "confirmation cost differs",
        )
    return values


def verify(root, source, require_confirmation=False):
    before = {str(f.relative_to(root)): sha(f) for f in root.rglob("*") if f.is_file()}
    protocol, seal, result = (
        read(root / n) for n in ("PROTOCOL.json", "SEALED_MODELS.json", "RESULT.json")
    )
    p = protocol["protocol"]
    part = protocol["partition"]
    require(
        part in ("development", "confirmation")
        and (not require_confirmation or part == "confirmation"),
        "wrong run partition",
    )
    require(
        not protocol["smoke"] or part == "development", "confirmation smoke forbidden"
    )
    original = (
        source / "research/seven_cell_audit_20261219/joint_continual_protocol.json"
    )
    require(
        read(original) == p and sha(original) == protocol["protocol_sha256"],
        "frozen protocol differs",
    )
    bind(source, protocol["source_sha256"])
    seeds = p[part + "_seeds"][:1] if protocol["smoke"] else p[part + "_seeds"]
    rhos = [1] if protocol["smoke"] else list(range(len(p["correlations"])))
    require(
        protocol["seeds"] == seeds and protocol["correlation_indices"] == rhos,
        "run sample differs",
    )
    expected = {(s, r) for s in seeds for r in rhos}
    require(
        {f.name for f in root.iterdir() if f.is_dir()}
        == {f"{s}-{r}" for s, r in expected},
        "case directories differ",
    )
    require(
        len(seal["cases"]) == len(expected)
        and {(c["seed"], c["rho"]) for c in seal["cases"]} == expected,
        "case set incomplete",
    )
    require(
        protocol["confirmation_generated"] is False
        and seal["confirmation_generated"] is False
        and "FAILED.json" not in before,
        "run failed or seal malformed",
    )
    cases = {
        (c["seed"], c["rho"]): case(root / f"{c['seed']}-{c['rho']}", c, p)
        for c in seal["cases"]
    }
    aggregates = []
    for seed in seeds:
        arms = {a: float(np.mean([cases[seed, r][a] for r in rhos])) for a in p["arms"]}
        aggregates.append(
            dict(
                seed=seed,
                arms=arms,
                joint_minus_sequential=arms["joint"] - arms["sequential"],
            )
        )
    require(
        result["status"] == "COMPLETED_DESCRIPTIVE"
        and result["partition"] == part
        and result["smoke"] == protocol["smoke"]
        and result["seed_groups"] == len(seeds)
        and all(
            result[k] is False
            for k in ("inferential_claims", "rsi_claim", "native_adoption")
        ),
        "result scope differs",
    )
    require(
        len(result["seed_aggregates"]) == len(aggregates), "seed aggregates incomplete"
    )
    for actual, expected_row in zip(result["seed_aggregates"], aggregates):
        require(
            actual["seed"] == expected_row["seed"]
            and set(actual["arms"]) == set(p["arms"]),
            "seed aggregate identity differs",
        )
        near(
            list(actual["arms"].values()),
            [expected_row["arms"][k] for k in actual["arms"]],
            "seed risks differ",
        )
        near(
            actual["joint_minus_sequential"],
            expected_row["joint_minus_sequential"],
            "seed delta differs",
        )
    primary = float(np.mean([r["joint_minus_sequential"] for r in aggregates]))
    near(result["primary_mean_delta"], primary, "primary delta differs")
    require(
        before
        == {str(f.relative_to(root)): sha(f) for f in root.rglob("*") if f.is_file()},
        "input artifacts changed during verification",
    )
    require(
        all(
            sha(source / "scripts" / k) == v
            for k, v in protocol["source_sha256"].items()
        ),
        "replay source changed",
    )
    return dict(
        status="VERIFIED",
        cases=len(cases),
        seed_groups=len(seeds),
        primary_mean_delta=primary,
        seed_aggregates=aggregates,
        protocol_sha256=protocol["protocol_sha256"],
        input_sha256=before,
        source_manifest=protocol["source_sha256"],
        inferential_claims=False,
        limits="Primary/phase/row risks recomputed; training/gate receipts checked. Interaction/prequential scores not recomputed. No training replay, label-origin/custody or physical-total-cost proof; training/gate labels unretained.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--require-confirmation", action="store_true")
    args = parser.parse_args()
    root, output = args.run.resolve(), args.output.resolve()
    require(
        not output.is_relative_to(root) and not output.exists(),
        "output must be new and outside the run",
    )
    started = time.perf_counter()
    try:
        result = verify(root, args.source.resolve(), args.require_confirmation)
    except Exception as error:
        result = dict(status="REJECTED", error=f"{type(error).__name__}: {error}")
    result.update(
        verifier_sha256=sha(Path(__file__)),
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
