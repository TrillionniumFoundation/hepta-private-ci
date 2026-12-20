"""Bounded Python-owner qualification; not native adoption or learned seven-role ability.

Two real candidate producers consume retained observations. LEARN only proposes;
a separate evaluator process qualifies, and the original owner adopts. A fresh
process loads current bundles and runs a finite numeric perception/action chain.
The local tool ledger tests lost-ACK readback; it grants no external capability.
"""

from dataclasses import asdict
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import numpy as np

from .bundle import Bundle, OPTIONAL, REQUIRED, validate_local_update
from .component_types import (
    Budget,
    CellError,
    Partition,
    PendingExecution,
    Qualification,
    digest,
)
from .deterministic import NumericAlgorithm, RuleVerifier, ToolCell, ToolReply
from .lifecycle import CellOwner
from .joint_closure import adopt_joint, evaluate_joint
from .population import CellSpec, LINEAGES, PopulationPlan
from .semantic import (
    CallableFeatureBackend,
    LocalHead,
    LocalObjective,
    SemanticBinding,
    SemanticCell,
    SharedSemanticPool,
    _digest,
)
from .semantic_component import SemanticComponent, semantic_bundle
from .temporal import TemporalConfig, TemporalKernel
from .temporal_component import TemporalComponent


PROTOCOL = {
    "schema": "hepta.population-owner-closure.v1",
    "training_cues": [-1.0, -0.75, -0.5, -0.25, 0.25, 0.5, 0.75, 1.0],
    "evaluation_cues": [-0.9, -0.6, -0.3, 0.3, 0.6, 0.9],
    "fresh_cue": 0.8,
    "teacher": "class 1 iff the first observed cue is positive; host-defined numeric task",
    "mem_steps": 64,
    "mem_lr": 0.2,
    "pred_updates": 64,
    "pred_lr": 0.03,
    "pred_clip": 5.0,
    "qualification": "finite held-out cue NLL strictly below parent; no task-general efficacy claim",
    "native_authority": False,
    "rsi_claim": False,
}
PROFILE = digest([PROTOCOL["qualification"], PROTOCOL["evaluation_cues"]])
RULES = {
    "mem": _digest(
        "local-head-sgd-v1", PROTOCOL["mem_steps"], PROTOCOL["mem_lr"], "cross_entropy"
    ),
    "pred": digest(
        ["adam", PROTOCOL["pred_updates"], PROTOCOL["pred_lr"], PROTOCOL["pred_clip"]]
    ),
}
CONFIG = TemporalConfig(2, 1, 2, hidden_dim=4, seed=41)
BUDGET = Budget(max_work_units=1000000, max_elapsed_ms=60000)
TOTAL = 100000000


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def partition(cell_id, run="train:0"):
    return Partition("principal:closure", "agent:closure", cell_id, run)


def semantic(cell_id, weights, bias, bundle=None):
    binding = SemanticBinding(
        *(digest(["numeric-cue-v1", name]) for name in REQUIRED[:5])
    )
    pool = SharedSemanticPool()
    pool.register_backend(
        CallableFeatureBackend(
            binding,
            2,
            lambda rows: np.asarray(rows, dtype=np.float64),
            lambda: binding.base,
        )
    )
    objective = LocalObjective(
        "cross_entropy" if cell_id == "mem" else "mse",
        2,
        "cue-sign" if cell_id == "mem" else "numeric-percept",
    )
    cell = SemanticCell(cell_id, binding, LocalHead(weights, bias), objective)
    return SemanticComponent(
        pool, cell, bundle or semantic_bundle(cell, f"artifact:{cell_id}:parent")
    )


def save_model(root, cell_id, tag, component):
    path = root / f"{cell_id}-{tag}.npz"
    if cell_id == "pred":
        checksum = component.kernel.checkpoint(
            path, component.kernel.initial_state("artifact:reset")
        )
    else:
        with path.open("xb") as stream:
            np.savez_compressed(
                stream,
                weights=component._cell.head.first,
                bias=component._cell.head.bias,
            )
            stream.flush()
            os.fsync(stream.fileno())
        checksum = sha(path)
    record = {
        "bundle": component.bundle.record(),
        "identity": component.identity.digest,
        "checkpoint_sha256": checksum,
    }
    write_json(root / f"{cell_id}-{tag}.json", record)
    return record


def load_model(root, cell_id, tag, run="train:0"):
    record = json.loads((root / f"{cell_id}-{tag}.json").read_text())
    path = root / f"{cell_id}-{tag}.npz"
    if sha(path) != record["checkpoint_sha256"]:
        raise CellError("checkpoint bytes changed")
    bundle = Bundle(**record["bundle"])
    if cell_id == "pred":
        kernel, _ = TemporalKernel.restore_checkpoint(
            path,
            expected_sha256=record["checkpoint_sha256"],
            cell_id=cell_id,
            config=CONFIG,
        )
        component = TemporalComponent(kernel, bundle, run)
    else:
        with np.load(path, allow_pickle=False) as arrays:
            component = semantic(cell_id, arrays["weights"], arrays["bias"], bundle)
    if component.identity.digest != record["identity"]:
        raise CellError("restored component identity differs")
    return component


def source_rows(root, cell_id, source):
    """Read a committed SQLite snapshot; the frozen teacher supplies target labels."""
    with sqlite3.connect(root / "owner.sqlite") as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        current = db.execute(
            "SELECT identity,epoch FROM population_current WHERE cell_id=?", (cell_id,)
        ).fetchone()
        if (
            current["epoch"] != 0
            or json.loads(current["identity"])["bundle_digest"]
            != source.bundle.digest()
        ):
            raise CellError(
                "training source is no longer the original admitted version"
            )
        rows = db.execute(
            "SELECT i.partition,i.request,i.payload,i.receipt FROM intents i "
            "JOIN population_partitions p ON p.partition=i.partition "
            "LEFT JOIN population_consumed c ON c.partition=i.partition AND c.request=i.request "
            "WHERE p.cell_id=? AND i.status='committed' AND c.request IS NULL ORDER BY i.partition,i.request",
            (cell_id,),
        ).fetchall()
    records = []
    for row in rows:
        payload, receipt = json.loads(row["payload"]), json.loads(row["receipt"])
        if (
            receipt["status"] != "committed"
            or not receipt["state_applied"]
            or receipt["identity_digest"] != source.identity.digest
            or receipt["population"]["logical_epoch"] != 0
        ):
            raise CellError("training row is not an applied original observation")
        if (
            cell_id == "mem"
            and set(payload) != {"inputs"}
            or cell_id == "pred"
            and payload.get("operation") != "observe"
        ):
            raise CellError("unexpected training payload")
        records.append(
            {
                "partition": row["partition"],
                "request_id": row["request"],
                "payload": payload,
                "payload_sha256": digest(payload),
                "receipt_sha256": digest(receipt),
                "logical_epoch": 0,
            }
        )
    if len(records) < 8:
        raise CellError("insufficient original observations")
    return records


def propose(root, cell_id):
    source = load_model(root, cell_id, "parent")
    original_identity = source.identity.digest
    original_optimizer = source.kernel.optimizer_sha256 if cell_id == "pred" else None
    rows = source_rows(root, cell_id, source)
    provenance = {
        "rows": rows,
        "rows_sha256": digest(rows),
        "teacher_rule": PROTOCOL["teacher"],
        "source_identity": source.identity.digest,
        "source_bundle": source.bundle.digest(),
    }
    write_json(root / f"{cell_id}-source-rows.json", provenance)
    if cell_id == "mem":
        if any(len(row["payload"]["inputs"]) != 1 for row in rows):
            raise CellError(
                "the frozen numeric task requires one feature row per observation"
            )
        inputs = [
            np.asarray(row["payload"]["inputs"][0], dtype=np.float64) for row in rows
        ]
        labels = np.asarray([int(value[0] > 0) for value in inputs])
        candidate, trained = source.propose(
            inputs,
            labels,
            artifact_id="artifact:mem:candidate",
            evaluation_profile=PROFILE,
            steps=PROTOCOL["mem_steps"],
            learning_rate=PROTOCOL["mem_lr"],
        )
        receipt, updates, parameters = (
            trained.training_receipt,
            PROTOCOL["mem_steps"],
            6,
        )
    else:
        episodes = {}
        for row in rows:
            episodes.setdefault(row["partition"], []).append(row["payload"])
        arrays = []
        for events in episodes.values():
            events.sort(key=lambda event: event["cursor"])
            if [event["cursor"] for event in events] != [0, 1]:
                raise CellError(
                    "training requires complete original two-event episodes"
                )
            arrays.append([event["observation"] for event in events])
        arrays = np.asarray(arrays, dtype=np.float64)
        allowed = np.eye(2, dtype=bool)[(arrays[:, 0, 0] > 0).astype(int)]
        kernel, receipt = source.kernel.train_candidate(
            arrays,
            np.zeros((len(arrays), 1)),
            allowed,
            updates=PROTOCOL["pred_updates"],
            lr=PROTOCOL["pred_lr"],
            clip=PROTOCOL["pred_clip"],
        )
        if (
            receipt["status"] != "completed_candidate_only"
            or receipt["validated_updates"] != PROTOCOL["pred_updates"]
        ):
            raise CellError(
                "temporal candidate did not complete its frozen update budget"
            )
        bundle = source.bundle.successor(
            "artifact:pred:candidate",
            {
                **source.bundle.components,
                "base": kernel.kernel_sha256,
                "heads": kernel.heads_sha256,
            },
            receipt["data_sha256"],
            RULES[cell_id],
            PROFILE,
        )
        validate_local_update(
            "stateful_temporal", source.bundle, bundle, "kernel_and_heads"
        )
        candidate = TemporalComponent(kernel, bundle, "train:0")
        updates, parameters = receipt["validated_updates"], kernel.parameter_count
    if (
        source.identity.digest != original_identity
        or cell_id == "pred"
        and source.kernel.optimizer_sha256 != original_optimizer
    ):
        raise CellError("candidate production mutated the admitted parent")
    save_model(root, cell_id, "candidate", candidate)
    report = {
        **provenance,
        "training_receipt": receipt,
        "candidate_identity": candidate.identity.digest,
        "candidate_bundle": candidate.bundle.record(),
        "producer_dataset_sha256": candidate.bundle.training_lineage["dataset"],
        "source_unchanged": True,
        "work_unit_scope": "updated parameter slots plus original rows; not FLOPs or full physical cost",
    }
    write_json(root / f"{cell_id}-training.json", report)
    return {
        "cell_id": cell_id,
        "candidate_identity": candidate.identity.digest,
        "source_identity": source.identity.digest,
        "rows_sha256": provenance["rows_sha256"],
        "training_report_sha256": sha(root / f"{cell_id}-training.json"),
    }, updates * parameters + len(rows)


class WorkflowPort:
    """Original local-tool results are durable; readback never produces candidates."""

    def __init__(self, root, kind, lose_ack=False):
        self.root, self.kind, self.lose_ack = root, kind, lose_ack
        with sqlite3.connect(root / "tools.sqlite") as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS operations(operation TEXT PRIMARY KEY, invocation TEXT NOT NULL, reply TEXT)"
            )

    def invoke(self, invocation):
        if invocation.tool_name != "closure:" + self.kind:
            raise CellError("tool capability differs")
        if self.kind == "act":
            args = invocation.arguments
            if set(args) != {"action", "verify_partition", "verify_request"}:
                raise CellError("action arguments differ")
            with sqlite3.connect(self.root / "owner.sqlite") as db:
                row = db.execute(
                    "SELECT payload,receipt FROM intents WHERE partition=? AND request=? AND status='committed'",
                    (args["verify_partition"], args["verify_request"]),
                ).fetchone()
            verified, declared = (
                (json.loads(row[1]), json.loads(row[0])) if row else (None, {})
            )
            if (
                not verified
                or verified["status"] != "committed"
                or not verified["state_applied"]
                or verified["population"]["lineage"] != "VERIFY"
                or not verified["output"]["passed"]
                or declared.get("action") != args["action"]
            ):
                raise CellError("action lacks its original successful verification")
            if (
                declared.get("action_partition") != invocation.partition_digest
                or declared.get("action_request") != invocation.request_id
            ):
                raise CellError("verification is bound to another action operation")
        with sqlite3.connect(self.root / "tools.sqlite") as db:
            db.execute(
                "INSERT INTO operations VALUES(?,?,NULL)",
                (
                    invocation.operation_id,
                    json.dumps(asdict(invocation), sort_keys=True),
                ),
            )
        if self.kind == "learn":
            if set(invocation.arguments) != {"cell_id"}:
                raise CellError("candidate workflow arguments differ")
            cell_id = invocation.arguments["cell_id"]
            if cell_id not in ("mem", "pred"):
                raise CellError("only the two frozen update points may train")
            try:
                output, work = propose(self.root, cell_id)
            except Exception as error:
                if hasattr(error, "receipt"):
                    write_json(
                        self.root / f"{cell_id}-training-failure.json", error.receipt
                    )
                raise
        else:
            output, work = (
                {"recorded_local_action": args["action"], "external_effects": 0},
                1,
            )
        reply = {"output": output, "work_units": work}
        with sqlite3.connect(self.root / "tools.sqlite") as db:
            db.execute(
                "UPDATE operations SET reply=? WHERE operation=?",
                (json.dumps(reply, sort_keys=True), invocation.operation_id),
            )
        if (
            self.lose_ack
            and self.kind == "learn"
            and invocation.arguments["cell_id"] == "mem"
        ):
            raise ConnectionError(
                "injected ACK loss after original proposal was retained"
            )
        return ToolReply(**reply)

    def readback(self, invocation):
        with sqlite3.connect(self.root / "tools.sqlite") as db:
            row = db.execute(
                "SELECT invocation,reply FROM operations WHERE operation=?",
                (invocation.operation_id,),
            ).fetchone()
        if not row or row[1] is None or json.loads(row[0]) != asdict(invocation):
            return None
        # The original owner measured the complete failed invocation, including
        # terminal persistence. An unobserved process death has no invented cost.
        with sqlite3.connect(self.root / "owner.sqlite") as db:
            cost = db.execute(
                "SELECT elapsed_ns FROM attempts WHERE partition=? AND request=? AND phase='invocation' ORDER BY rowid LIMIT 1",
                (invocation.partition_digest, invocation.request_id),
            ).fetchone()
        return ToolReply(
            **json.loads(row[1]), original_elapsed_ns=cost[0] if cost else None
        )


def components(root, run="train:0", tag="parent", lose_ack=False):
    return {
        "perc": semantic("perc", np.eye(2), np.zeros(2)),
        "mem": load_model(root, "mem", tag, run),
        "pred": load_model(root, "pred", tag, run),
        "ctrl": NumericAlgorithm("dot", digest("frozen sum of MEM/PRED logit margins")),
        "verify": RuleVerifier(
            [
                {"field": "action", "op": "member", "values": [0, 1]},
                {"field": "action_partition", "op": "required"},
                {"field": "action_request", "op": "required"},
            ],
            digest("bounded binary local action bound to one operation"),
        ),
        "act": ToolCell(
            "closure:act",
            digest("local verified action ledger"),
            WorkflowPort(root, "act"),
            digest("act-v1"),
        ),
        "learn": ToolCell(
            "closure:learn",
            digest(["candidate-only-workflow", PROTOCOL]),
            WorkflowPort(root, "learn", lose_ack),
            digest("learn-v1"),
        ),
    }


def evaluation(root):
    for cell_id in ("mem", "pred"):
        pair = [load_model(root, cell_id, tag) for tag in ("parent", "candidate")]
        losses = []
        for component in pair:
            logits = []
            for cue in PROTOCOL["evaluation_cues"]:
                if cell_id == "mem":
                    prediction = component._cell.head.predict(np.asarray([[cue, 0.0]]))[
                        0
                    ]
                else:
                    state = component.kernel.initial_state("eval")
                    for cursor, value in enumerate(([cue, 0.0], [0.0, 1.0])):
                        state = component.kernel.observe(
                            state, value, episode_id="eval", cursor=cursor
                        )
                    prediction = component.kernel.predict(
                        state, [0.0], episode_id="eval"
                    )
                logits.append(prediction)
            values = np.asarray(logits)
            labels = (np.asarray(PROTOCOL["evaluation_cues"]) > 0).astype(int)
            losses.append(
                float(
                    np.mean(
                        np.logaddexp(
                            0.0,
                            values[np.arange(len(labels)), 1 - labels]
                            - values[np.arange(len(labels)), labels],
                        )
                    )
                )
            )
        report = {
            "source_identity": pair[0].identity.digest,
            "candidate_identity": pair[1].identity.digest,
            "evaluation_profile": PROFILE,
            "evaluation_rows_sha256": digest(PROTOCOL["evaluation_cues"]),
            "parent_nll": losses[0],
            "candidate_nll": losses[1],
            "accepted": bool(np.isfinite(losses).all() and losses[1] < losses[0]),
            "evaluator_pid": os.getpid(),
            "scope": "separate computation under same trusted host; not independent credentials or native authorization",
        }
        write_json(root / f"{cell_id}-evaluation.json", report)
    evaluate_joint(root)


def qualification(root, cell_id):
    report = json.loads((root / f"{cell_id}-evaluation.json").read_text())
    return Qualification(
        report["source_identity"], report["candidate_identity"], digest(report)
    )


def evaluator_callback(root):
    def admit(request):
        for cell_id in ("mem", "pred"):
            report = json.loads((root / f"{cell_id}-evaluation.json").read_text())
            if request == Qualification(
                report["source_identity"], report["candidate_identity"], digest(report)
            ):
                return (
                    report["accepted"] is True
                    and report["evaluation_profile"] == PROFILE
                    and load_model(root, cell_id, "candidate").identity.digest
                    == request.candidate_identity
                )
        return False

    return admit


def subprocess_stage(root, stage):
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            filter(
                None,
                (
                    str(Path(__file__).resolve().parents[1]),
                    os.environ.get("PYTHONPATH", ""),
                ),
            )
        ),
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
    }
    started = time.perf_counter()
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "hepta_cells.population_closure",
            "--stage",
            stage,
            "--output",
            str(root),
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    write_json(
        root / f"{stage}-process.json",
        {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "wall_s_including_startup": time.perf_counter() - started,
        },
    )
    if result.returncode:
        raise RuntimeError(result.stderr)
    runtime = json.loads(result.stdout)
    if runtime["numpy"] != np.__version__ or runtime["stage"] != stage:
        raise RuntimeError("child stage dependency or execution identity differs")


def run(root):
    root = Path(root).resolve()
    root.mkdir(exist_ok=False)
    started, cpu, child_start = time.perf_counter(), time.process_time(), os.times()
    write_json(root / "protocol.json", PROTOCOL)
    save_model(root, "mem", "parent", semantic("mem", np.zeros((2, 2)), np.zeros(2)))
    kernel = TemporalKernel("pred", CONFIG)
    fields = {name: digest(["temporal-cue-v1", name]) for name in REQUIRED}
    fields.update({name: None for name in OPTIONAL})
    fields.update(
        base=kernel.kernel_sha256, heads=kernel.heads_sha256, composition=CONFIG.sha256
    )
    save_model(
        root,
        "pred",
        "parent",
        TemporalComponent(kernel, Bundle("artifact:pred:parent", 1, fields), "train:0"),
    )
    cells = components(root, lose_ack=True)
    specs = []
    for lineage in LINEAGES:
        name = lineage.lower()
        family, kind = (
            ("shared_semantic", "shared_head")
            if name in ("perc", "mem")
            else ("stateful_temporal", "gru")
            if name == "pred"
            else (
                "deterministic",
                "numerical"
                if name == "ctrl"
                else "rule_verifier"
                if name == "verify"
                else "tool_wrapper",
            )
        )
        specs.append(
            CellSpec(
                name,
                lineage,
                family,
                kind,
                cells[name].identity.digest,
                "objective:" + name,
                trainable="heads"
                if name == "mem"
                else "kernel_and_heads"
                if name == "pred"
                else "frozen",
                update_rule=RULES.get(name),
                evaluation_profile=PROFILE if name in RULES else None,
                min_observations=8,
                budget=BUDGET,
                total_work_units=TOTAL,
            )
        )
    plan = PopulationPlan("principal:closure", "agent:closure", tuple(specs))
    write_json(root / "population.json", plan.record())
    owner = CellOwner(root / "owner.sqlite", population=plan)
    try:
        for name, component in cells.items():
            owner.create(
                partition(name), component, budget=BUDGET, total_work_units=TOTAL
            )
        for name in ("mem", "pred"):
            owner.create(
                partition(name, "stale:one"),
                load_model(root, name, "parent", "stale:one"),
                budget=BUDGET,
                total_work_units=TOTAL,
            )
        for index, cue in enumerate(PROTOCOL["training_cues"]):
            perceived = owner.step(
                partition("perc"),
                cells["perc"],
                f"perceive:{index}",
                {"inputs": [[cue, 0.0]]},
            )
            value = perceived["output"]["logits"][0]
            owner.step(
                partition("mem"), cells["mem"], f"observe:{index}", {"inputs": [value]}
            )
            run_id = f"train:{index}"
            temporal = load_model(root, "pred", "parent", run_id)
            if index:
                owner.create(
                    partition("pred", run_id),
                    temporal,
                    budget=BUDGET,
                    total_work_units=TOTAL,
                )
            for cursor, observation in enumerate((value, [0.0, 1.0])):
                owner.step(
                    partition("pred", run_id),
                    temporal,
                    f"observe:{cursor}",
                    {
                        "operation": "observe",
                        "cursor": cursor,
                        "observation": observation,
                    },
                )
        for name in ("mem", "pred"):
            try:
                receipt = owner.step(
                    partition("learn"),
                    cells["learn"],
                    "propose:" + name,
                    {"cell_id": name},
                )
            except PendingExecution as error:
                if name != "mem" or not isinstance(error.__cause__, ConnectionError):
                    raise
                receipt = owner.reconcile(
                    partition("learn"),
                    cells["learn"],
                    "propose:" + name,
                    cells["learn"].readback,
                )
            if receipt["status"] != "committed" or receipt["requires_recovery"]:
                raise CellError(
                    "learning workflow did not settle within its original reservation"
                )
        write_json(root / "joint-source.json", owner.population_snapshot())
        subprocess_stage(root, "evaluate")
        negative, adoptions = {}, {}
        for name in ("mem", "pred"):
            candidate, approved = (
                load_model(root, name, "candidate"),
                qualification(root, name),
            )
            try:
                owner.adopt(
                    partition(name),
                    candidate,
                    Qualification(
                        approved.source_identity,
                        approved.candidate_identity,
                        digest("unrelated evaluator result"),
                    ),
                )
            except CellError:
                negative[name + ":unbound_qualification"] = True
            else:
                raise AssertionError("unbound qualification was accepted")
        joint_adoption = adopt_joint(root, owner)
        adoptions = {
            name: joint_adoption["checkpoints"][partition(name).digest]
            for name in ("mem", "pred")
        }
        # Separate single-cell authorization is used only for the existing
        # explicit stale-run and rollback negative controls below.
        owner.qualify = evaluator_callback(root)
        for name in ("mem", "pred"):
            approved = qualification(root, name)
            try:
                owner.adopt(
                    partition(name, "stale:one"),
                    load_model(root, name, "candidate", "stale:one"),
                    approved,
                )
            except CellError as error:
                negative[name + ":stale_run"] = str(error)
            else:
                raise AssertionError("stale run adopted")
        # A->B->A is an explicit isolated negative control; old observations do
        # not become fresh. Restore retained B afterwards without a new fit.
        owner.rollback(
            partition("mem"),
            cells["mem"],
            load_model(root, "mem", "candidate").identity.digest,
        )
        try:
            owner.adopt(
                partition("mem"),
                load_model(root, "mem", "candidate"),
                qualification(root, "mem"),
            )
        except CellError as error:
            negative["mem:consumed_observations_after_rollback"] = str(error)
        else:
            raise AssertionError("old observations funded a second adoption")
        owner.rollback(
            partition("mem"),
            load_model(root, "mem", "candidate"),
            cells["mem"].identity.digest,
        )
        write_json(
            root / "adoptions.json",
            {
                "adoptions": adoptions,
                "joint_adoption": joint_adoption,
                "negative_controls": negative,
                "learn_attempts": {
                    name: owner.attempts(partition("learn"), "propose:" + name)
                    for name in ("mem", "pred")
                },
                "explicit_negative_control_rollbacks": 2,
            },
        )
    finally:
        owner.close()
    subprocess_stage(root, "resume")
    report = {
        "protocol": PROTOCOL,
        "population_digest": plan.digest,
        "max_plastic_cells": plan.max_plastic_cells,
        "plastic_cells": [spec.cell_id for spec in plan.cells if spec.plastic],
        "parent_pid": os.getpid(),
        "resume": json.loads((root / "resume.json").read_text()),
        "adoption": json.loads((root / "adoptions.json").read_text()),
        "evaluation": {
            "joint": json.loads((root / "joint-evaluation.json").read_text()),
            **{
                name: json.loads((root / f"{name}-evaluation.json").read_text())
                for name in ("mem", "pred")
            },
        },
        "elapsed_wall_s": time.perf_counter() - started,
        "parent_cpu_s": time.process_time() - cpu,
        "child_cpu_s": os.times().children_user
        + os.times().children_system
        - child_start.children_user
        - child_start.children_system
        if os.name == "posix"
        else None,
        "subprocesses": {
            stage: json.loads((root / f"{stage}-process.json").read_text())
            for stage in ("evaluate", "resume")
        },
        "fresh_use_scope": "new cue and run of the same frozen numeric task; not a new task family",
        "attempt_cost_rule": "count original invocation elapsed once from settled receipt, then add readback_elapsed_ns; attempt rows repeat original cost",
        "limitations": [
            "trusted Python host and SQLite research owner",
            "same-principal evaluator process is not cryptographic role isolation",
            "synthetic numeric task, not seven learned competencies",
            "no native daemon activation, physical CellSplit, or RSI",
            "joint held-out cue qualification and atomic SQLite adoption do not prove global NDU benefit or provide atomic group rollback",
            "subsequent serving calls are not automatically pinned to one group version snapshot",
            "fresh same-task cue is not new-task-family generalization",
            "work units are not complete physical costs",
            "post-commit ACK exception is not arbitrary process-kill recovery",
        ],
    }
    write_json(root / "report.json", report)
    return report


def resume(root):
    cells = components(root, "fresh:one", "candidate")
    owner = CellOwner(root / "owner.sqlite")
    try:
        old_rejected = []
        for name in ("mem", "pred"):
            try:
                owner.create(
                    partition(name, "old:new"),
                    load_model(root, name, "parent", "old:new"),
                    budget=BUDGET,
                    total_work_units=TOTAL,
                )
            except CellError:
                old_rejected.append(name)
            else:
                raise AssertionError("new run loaded old logical-cell parameters")
        for name in ("perc", "mem", "pred", "ctrl", "verify", "act"):
            owner.create(
                partition(name, "fresh:one"),
                cells[name],
                budget=BUDGET,
                total_work_units=TOTAL,
            )
        receipts = {}
        receipts["perc"] = owner.step(
            partition("perc", "fresh:one"),
            cells["perc"],
            "fresh",
            {"inputs": [[PROTOCOL["fresh_cue"], 0.0]]},
        )
        values = receipts["perc"]["output"]["logits"]
        receipts["mem"] = owner.step(
            partition("mem", "fresh:one"), cells["mem"], "fresh", {"inputs": values}
        )
        for cursor, observation in enumerate((values[0], [0.0, 1.0])):
            owner.step(
                partition("pred", "fresh:one"),
                cells["pred"],
                f"observe:{cursor}",
                {"operation": "observe", "cursor": cursor, "observation": observation},
            )
        receipts["pred"] = owner.step(
            partition("pred", "fresh:one"),
            cells["pred"],
            "fresh",
            {"operation": "predict", "action": [0.0]},
        )
        margins = [
            receipts["mem"]["output"]["logits"][0],
            receipts["pred"]["output"]["logits"],
        ]
        receipts["ctrl"] = owner.step(
            partition("ctrl", "fresh:one"),
            cells["ctrl"],
            "fresh",
            {"left": [row[1] - row[0] for row in margins], "right": [1.0, 1.0]},
        )
        action = int(receipts["ctrl"]["output"]["value"] > 0)
        receipts["verify"] = owner.step(
            partition("verify", "fresh:one"),
            cells["verify"],
            "fresh",
            {
                "action": action,
                "action_partition": partition("act", "fresh:one").digest,
                "action_request": "fresh",
            },
        )
        payload = {
            "action": action,
            "verify_partition": partition("verify", "fresh:one").digest,
            "verify_request": "fresh",
        }
        receipts["act"] = owner.step(
            partition("act", "fresh:one"), cells["act"], "fresh", payload
        )
        if (
            owner.step(partition("act", "fresh:one"), cells["act"], "fresh", payload)
            != receipts["act"]
        ):
            raise AssertionError("action replay differs")
        learn = components(root)["learn"]
        for name in ("mem", "pred"):
            owner.step(partition("learn"), learn, "propose:" + name, {"cell_id": name})
        with sqlite3.connect(root / "tools.sqlite") as db:
            operations = [
                json.loads(row[0])
                for row in db.execute("SELECT invocation FROM operations")
            ]
        current = {
            row["cell_id"]: {"epoch": row["epoch"], "bundle": json.loads(row["bundle"])}
            for row in owner.db.execute(
                "SELECT * FROM population_current WHERE cell_id IN ('mem','pred')"
            )
        }
        consumed = owner.db.execute(
            "SELECT count(*) FROM population_consumed"
        ).fetchone()[0]
        result = {
            "pid": os.getpid(),
            "receipts": receipts,
            "old_new_run_rejected": old_rejected,
            "current": current,
            "consumed_original_observations": consumed,
            "tool_invocations": {
                kind: sum(row["tool_name"] == "closure:" + kind for row in operations)
                for kind in ("learn", "act")
            },
            "receipt_replays_without_new_tool_invocation": 3,
            "external_effects": 0,
        }
        write_json(root / "resume.json", result)
    finally:
        owner.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", choices=("run", "evaluate", "resume"), default="run")
    args = parser.parse_args()
    {"run": run, "evaluate": evaluation, "resume": resume}[args.stage](args.output)
    print(
        json.dumps(
            {
                "stage": args.stage,
                "python": sys.version.split()[0],
                "numpy": np.__version__,
            },
            allow_nan=False,
        )
    )
