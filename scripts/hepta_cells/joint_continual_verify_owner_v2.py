"""Read-only mode-aware owner adapter for the independent v2 cold verifier.

Checks extend the frozen v1 verifier. No artifact, training, admission operation
or label is generated or mutated. A study case has one exclusive writer.
"""

import hashlib
from pathlib import Path
import sqlite3

import numpy as np


def expected_selection(gate, old, anchor, policy, order, p):
    if old[0] > anchor + p["old_task_tolerance_nll"]:
        raise ValueError("source old-task guard violated")

    def passes(target, source):
        return (
            gate[target] <= gate[source] - p["minimum_gate_improvement"]
            and old[target] <= anchor + p["old_task_tolerance_nll"]
        )

    acceptable = [0] + [j for j in (1, 2, 3) if passes(j, 0)]
    sequence, current = [], 0
    for i in order:
        target = current | (1 << i)
        if passes(target, current):
            sequence.append(i)
            current = target
    masks = dict(
        frozen=0,
        sequential=current,
        joint=3 if passes(3, 0) else 0,
        enumeration=min(acceptable, key=lambda j: (gate[j], j.bit_count(), j)),
    )
    if any(
        m not in acceptable or gate[masks["enumeration"]] > gate[m]
        for m in masks.values()
    ):
        raise ValueError("finite feasible-set witness differs")
    mask = masks[policy]
    selected = (
        sequence if policy == "sequential" else [i for i in (0, 1) if mask & (1 << i)]
    )
    mode = (
        "none"
        if not selected
        else "single"
        if len(selected) == 1
        else "ordered_single"
        if policy == "sequential"
        else "atomic_group"
    )
    return dict(
        policy=policy,
        mask=mask,
        selected=selected,
        adoption_mode=mode,
        acceptable_masks=acceptable,
        counterfactual_masks=masks,
        exact_gate_dominance_checked=True,
        tie_break=["gate_nll", "changed_component_count", "mask_integer"],
    )


def verify_owner(core, root, arm, models, trace, p, seed, rho):
    require, near, decode, training, C = (
        core.require,
        core.near,
        core.decode,
        core.training,
        core.C,
    )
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
        plan_row = db.execute(
            "SELECT digest,record FROM population_plan WHERE singleton=1"
        ).fetchone()
        plan = decode(plan_row["record"])
        require(
            C.digest(plan) == plan_row["digest"], "retained population plan differs"
        )
        versions = {
            s["cell_id"]: dict(
                cell_id=s["cell_id"], identity=s["initial_identity"], logical_epoch=0
            )
            for s in plan["cells"]
        }
        require(
            set(versions) == {"perc", "mem", "pred", "ctrl", "verify", "act", "learn"},
            "seven-cell plan differs",
        )
        require(
            [versions[k]["identity"] for k in ("mem", "pred")]
            == models["initial"]["ids"],
            "initial owner identities differ",
        )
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
            selection = expected_selection(
                e["gate"], e["old"]["nll"], e["anchor"], arm, order, p
            )
            selected, mode = selection["selected"], selection["adoption_mode"]
            require(
                e["selection"] == selection
                and e["selected"] == selected
                and e["order"] == order
                and e["selection_policy"] == arm
                and event["adoption"]["mode"] == mode,
                "explicit selection/adoption mode differs",
            )
            require(
                e["source_identities"] == src["ids"]
                and e["candidate_identities"] == cand["ids"],
                "scored component identities differ",
            )
            snapshot_digest = C.digest(
                dict(
                    population_digest=plan_row["digest"],
                    versions=[versions[k] for k in sorted(versions)],
                )
            )
            require(
                e["source_population_digest"]
                == event["adoption"]["source_population_digest"]
                == snapshot_digest,
                "scored population snapshot differs",
            )
            with np.load(
                root / "fit-panels" / f"train-{batch}.npz", allow_pickle=False
            ) as archive:
                features, episodes = archive["features"], archive["episodes"]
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
                    payload = decode(row["payload"])
                    expected_payload = (
                        dict(inputs=features.tolist())
                        if i == 0
                        else dict(
                            operation="observe",
                            observation=episodes[
                                int(request.split(":")[0]), int(request.split(":")[1])
                            ].tolist(),
                            cursor=int(request.split(":")[1]),
                        )
                    )
                    require(
                        payload == expected_payload,
                        "owner observation differs from retained training input",
                    )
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
                event["adoption"]["consumed"] == len(used)
                and event["adoption"]["consumed_keys"]
                == [list(row) for row in sorted(used)],
                "observation consumption differs",
            )
            consumed.update(used)
            for i in selected:
                pending[i].clear()
                current[i] = cand["ids"][i]
                epochs[i] += 1
                versions[("mem", "pred")[i]].update(
                    identity=current[i], logical_epoch=epochs[i]
                )
            require(
                event["adoption"]["result_population_digest"]
                == C.digest(
                    dict(
                        population_digest=plan_row["digest"],
                        versions=[versions[k] for k in sorted(versions)],
                    )
                ),
                "result population snapshot differs",
            )
            receipts = event["adoption"]["receipts"]
            require(
                len(receipts) == (1 if mode == "atomic_group" else len(selected)),
                "adoption receipt count differs",
            )
            for receipt in receipts:
                checks = (
                    [receipt]
                    if mode != "atomic_group"
                    else list(receipt["checkpoints"].values())
                )
                if mode == "atomic_group":
                    groups.add(receipt["group_digest"])
                    qualification = C.GroupQualification(
                        snapshot_digest,
                        tuple(
                            sorted(
                                (
                                    C.Partition(
                                        "principal:joint-study",
                                        "agent:joint-study",
                                        ("mem", "pred")[i],
                                        f"batch:{batch}",
                                    ).digest,
                                    src["ids"][i],
                                    cand["ids"][i],
                                )
                                for i in selected
                            )
                        ),
                        C.digest(e),
                    )
                    require(
                        receipt["qualification"] == qualification.record()
                        and receipt["group_digest"] == qualification.digest,
                        "group members or source snapshot differ",
                    )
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
