"""Complete retained training data for the existing seven-role Python owner.

The teacher is a declared synthetic source. Digests bind bytes under one trusted
host; they do not authenticate an independent evaluation authority.
"""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
for sibling in ("cell-complementarity", "cell-joint-adoption", "cell-hia-state-integration", "cell-hia-local-credit"):
    sys.path.insert(0, str(HERE.parent / sibling))

from joint_owner import JointCellOwner
from models import fit_temporal, load_models, save_models
from task import SETTINGS, array_digest
from hepta_cells.component_types import Budget, CellError, OwnerLimits, Partition, digest
from hepta_cells.deterministic import NumericAlgorithm, RuleVerifier, ToolCell, ToolReply
from hepta_cells.population import CellSpec, PopulationPlan
from hepta_cells.semantic import LocalHead, LocalObjective, SemanticCell, _digest
from hepta_cells.semantic_component import SemanticComponent, semantic_bundle
from hepta_cells.temporal_component import TemporalComponent


GROUP = "integrated:seven"
SEED, FAMILY, ROWS, LENGTH, EPISODES_PER_PARTITION = 27011, "constant_mode", 256, 8, 8
PROFILE = "99c3c6b96a67857e6a35021caa5339f7c22d55521a5121a42a827fe246308d83"
BUDGET = Budget(max_work_units=1000000000, max_elapsed_ms=60000)
TOTAL = 1000000000000
LIMITS = OwnerLimits(max_cells=128, max_intents=8192, max_checkpoints=4096, max_epochs=4096)
GRAPH = digest({"PERC": "numeric identity", "MEM": "goal head", "PRED": "action-conditioned GRU",
                "CTRL": "goal-outcome probability dot product", "VERIFY": "finite action rules",
                "ACT": "pure synthetic action emission", "LEARN": "original producers from committed rows"})


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def part(cell, run="train:0"):
    return Partition("principal:integration", "agent:integration", cell, run)


def components(artifact_root, output, tag="parent", run="train:0"):
    models = load_models(artifact_root, run)
    mem, pred = models["mem_" + tag], models["pred_" + tag]
    cell = SemanticCell("perc", mem._cell.binding, LocalHead(np.eye(4), np.zeros(4)),
                        LocalObjective("mse", 4, "numeric-identity"), mem._cell.budget)
    return {
        "perc": SemanticComponent(mem._pool, cell, semantic_bundle(cell, "artifact:perc:identity")),
        "mem": mem, "pred": pred,
        "ctrl": NumericAlgorithm("dot", digest("goal-outcome-probability-dot-v1")),
        "verify": RuleVerifier([
            {"field": "action", "op": "member", "values": [-1, 1]},
            {"field": "consumer", "op": "required"},
            {"field": "snapshot", "op": "required"}], digest("finite-synthetic-action-v1")),
        "act": NumericAlgorithm("dot", digest("pure-action-emission-v1")),
        "learn": ToolCell("integration:train", digest(["committed-source-producer", PROFILE]),
                          TrainingPort(artifact_root, output), digest("integration-learn-v1")),
    }


def population(parents):
    specs = []
    rules = {"mem": _digest("local-head-sgd-v1", SETTINGS["mem_steps"], SETTINGS["mem_lr"], "cross_entropy"),
             "pred": digest(["adam", SETTINGS, False])}
    for name, component in parents.items():
        family = "shared_semantic" if name in ("perc", "mem") else "stateful_temporal" if name == "pred" else "deterministic"
        kernel = "shared_head" if name in ("perc", "mem") else "gru" if name == "pred" else "rule_verifier" if name == "verify" else "tool_wrapper" if name == "learn" else "numerical"
        specs.append(CellSpec(name, name.upper(), family, kernel, component.identity.digest,
            "synthetic:" + name, "heads" if name == "mem" else "kernel_and_heads" if name == "pred" else "frozen",
            rules.get(name), PROFILE if name in rules else None,
            ROWS if name == "mem" else ROWS * LENGTH if name == "pred" else 1, BUDGET, TOTAL))
    return PopulationPlan("principal:integration", "agent:integration", tuple(specs), 2)


def training_view(data):
    selected = {key: data[key] for key in ("cue", "history", "action", "goal", "outcome")}
    return {"schema": "hepta.integration.synthetic-teacher.v1", "profile": PROFILE,
            "rows": ROWS, "length": LENGTH, "goal": data["goal"].tolist(),
            "action": data["action"].tolist(), "outcome": data["outcome"].tolist(),
            "selected_arrays_sha256": array_digest(selected),
            "scope": "synthetic exogenous teacher under the same trusted host"}


def applied(receipt):
    if receipt["status"] != "committed" or receipt["state_applied"] is not True:
        raise CellError("required original operation did not commit")
    return receipt


def retain_observations(artifact_root, output):
    output, artifact_root = Path(output), Path(artifact_root)
    with np.load(artifact_root / "TRAINING.npz", allow_pickle=False) as saved:
        data = {key: saved[key].copy() for key in saved.files}
    view = training_view(data)
    parents = components(artifact_root, output)
    plan = population(parents)
    owner = JointCellOwner(output / "owner.sqlite", population=plan, limits=LIMITS)
    try:
        for name, component in parents.items():
            owner.create(part(name), component, retrieval_view=view if name in ("perc", "mem", "pred") else None,
                         budget=BUDGET, total_work_units=TOTAL)
        for group in range(1, ROWS // EPISODES_PER_PARTITION):
            run = "train:" + str(group)
            temporal = TemporalComponent(parents["pred"].kernel, parents["pred"].bundle, run)
            owner.create(part("pred", run), temporal, retrieval_view=view, budget=BUDGET, total_work_units=TOTAL)
        for index in range(ROWS):
            run = "train:" + str(index // EPISODES_PER_PARTITION)
            pred = TemporalComponent(parents["pred"].kernel, parents["pred"].bundle, run)
            if index % EPISODES_PER_PARTITION:
                owner.reset(part("pred", run), pred, pred.identity.digest)
            perceived = applied(owner.step(part("perc"), parents["perc"], f"train:{index:03}", {"inputs": [data["cue"][index].tolist()]}))
            applied(owner.step(part("mem"), parents["mem"], f"train:{index:03}", {"inputs": perceived["output"]["logits"]}))
            for cursor, observation in enumerate(data["history"][index]):
                applied(owner.step(part("pred", run), pred, f"train:{index:03}:observe:{cursor}",
                    {"operation": "observe", "observation": observation.tolist(), "cursor": cursor}))
        write_json(output / "POPULATION.json", plan.record())
        write_json(output / "TEACHER.json", view)
        write_json(output / "RETAINED.json", {"perc_intents": ROWS, "mem_intents": ROWS,
            "pred_intents": ROWS * LENGTH, "pred_partitions": ROWS // EPISODES_PER_PARTITION,
            "total_partitions": owner.db.execute("SELECT count(*) FROM cells").fetchone()[0],
            "limits": asdict(LIMITS), "per_partition_caps_unchanged": True})
    finally:
        owner.close()


def committed_data(output, parents):
    """Reconstruct every producer input from applied, unused original intents."""
    output = Path(output)
    expected_view = json.loads((output / "TEACHER.json").read_text())
    if expected_view["profile"] != PROFILE or expected_view["rows"] != ROWS or expected_view["length"] != LENGTH:
        raise CellError("teacher profile or dataset dimensions changed")
    with sqlite3.connect(output / "owner.sqlite") as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        records = {}
        for name in ("perc", "mem", "pred"):
            current = db.execute("SELECT * FROM population_current WHERE cell_id=?", (name,)).fetchone()
            if current["epoch"] != 0 or json.loads(current["identity"]) != asdict(parents[name].identity):
                raise CellError("training source version is no longer the parent")
            records[name] = db.execute("SELECT i.*,c.view,p.epoch AS logical_epoch,z.request AS consumed FROM intents i "
                "JOIN cells c ON c.partition=i.partition JOIN population_partitions p ON p.partition=i.partition "
                "LEFT JOIN population_consumed z ON z.partition=i.partition AND z.request=i.request WHERE p.cell_id=?",
                (name,)).fetchall()
        provenance, lookups = [], {}
        for name, rows in records.items():
            if len(rows) != (ROWS * LENGTH if name == "pred" else ROWS):
                raise CellError("incomplete or extra training observations")
            lookup = {}
            for row in rows:
                receipt = applied(json.loads(row["receipt"]))
                if (row["status"] != "committed" or row["consumed"] is not None or row["logical_epoch"] != 0
                    or json.loads(row["view"]) != expected_view or receipt["population"]["logical_epoch"] != 0
                    or receipt["identity_digest"] != parents[name].identity.digest
                    or receipt["epoch"] != row["generation"] or receipt["partition_digest"] != row["partition"]):
                    raise CellError("training receipt, teacher view or version differs")
                key = (row["partition"], row["request"])
                lookup[key] = (json.loads(row["payload"]), receipt, row["generation"])
                provenance.append({"cell": name, "partition": row["partition"], "request": row["request"],
                    "generation": row["generation"], "receipt_sha256": digest(receipt), "payload_sha256": digest(json.loads(row["payload"]))})
            lookups[name] = lookup
        cue, history = [], []
        for index in range(ROWS):
            pp, pr, pg = lookups["perc"][(part("perc").digest, f"train:{index:03}")]
            mp, _, mg = lookups["mem"][(part("mem").digest, f"train:{index:03}")]
            if pg or mg or set(pp) != {"inputs"} or set(mp) != {"inputs"} or mp["inputs"] != pr["output"]["logits"] or mp["inputs"] != pp["inputs"]:
                raise CellError("perception-to-memory provenance changed")
            cue.append(mp["inputs"][0])
            events = []
            for cursor in range(LENGTH):
                run = "train:" + str(index // EPISODES_PER_PARTITION)
                payload, receipt, generation = lookups["pred"][(part("pred", run).digest, f"train:{index:03}:observe:{cursor}")]
                if (set(payload) != {"operation", "observation", "cursor"} or payload["operation"] != "observe"
                    or payload["cursor"] != cursor or receipt["output"]["cursor"] != cursor + 1
                    or generation != index % EPISODES_PER_PARTITION):
                    raise CellError("temporal episode boundary or cursor changed")
                events.append(payload["observation"])
            history.append(events)
    data = {"cue": np.asarray(cue, dtype=np.float64), "history": np.asarray(history, dtype=np.float64),
            "action": np.asarray(expected_view["action"], dtype=np.float64),
            "goal": np.asarray(expected_view["goal"], dtype=np.int64),
            "outcome": np.asarray(expected_view["outcome"], dtype=np.int64)}
    if array_digest(data) != expected_view["selected_arrays_sha256"]:
        raise CellError("reconstructed producer inputs differ from the frozen dataset")
    return data, {"rows": sorted(provenance, key=lambda x: (x["cell"], x["partition"], x["request"])),
                  "teacher_digest": digest(expected_view), "selected_arrays_sha256": array_digest(data),
                  "source_identities": {name: parents[name].identity.digest for name in ("perc", "mem", "pred")}}


class TrainingPort:
    """Local candidate-only workflow, retained separately from owner acceptance."""

    def __init__(self, artifact_root, output):
        self.artifact_root, self.output = Path(artifact_root), Path(output)

    def invoke(self, invocation):
        if set(invocation.arguments) != {"cell"} or invocation.arguments["cell"] not in ("mem", "pred"):
            raise CellError("unsupported producer request")
        cell = invocation.arguments["cell"]
        ledger = self.output / ("producer-" + cell)
        ledger.mkdir(exist_ok=False)
        write_json(ledger / "INVOCATION.json", asdict(invocation))
        started = time.perf_counter_ns()
        parents = components(self.artifact_root, self.output)
        data, provenance = committed_data(self.output, parents)
        write_json(ledger / "PROVENANCE.json", provenance)
        if cell == "mem":
            candidate, produced = parents[cell].propose(list(data["cue"]), data["goal"],
                artifact_id="artifact:mem:candidate", evaluation_profile=PROFILE,
                steps=SETTINGS["mem_steps"], learning_rate=SETTINGS["mem_lr"])
            record = produced.training_receipt
            work = ROWS * SETTINGS["mem_steps"]
        else:
            candidate, record = fit_temporal(parents[cell], data, PROFILE, "candidate")
            work = ROWS * LENGTH * SETTINGS["pred_updates"] * candidate.kernel.parameter_count
        expected = load_models(self.artifact_root)[cell + "_candidate"]
        if candidate.identity != expected.identity:
            raise CellError("committed-data producer did not reproduce the frozen candidate")
        save_models(ledger, {cell + "_candidate": candidate})
        write_json(ledger / "TRAINING.json", record)
        output = {"cell": cell, "candidate_identity": candidate.identity.digest,
                  "provenance_sha256": sha(ledger / "PROVENANCE.json"), "training_sha256": sha(ledger / "TRAINING.json"),
                  "artifact_record_sha256": sha(ledger / "MODELS.json"), "original_elapsed_ns": time.perf_counter_ns() - started,
                  "actual_producer_rerun": True, "candidate_only": True}
        write_json(ledger / "REPLY.json", {"output": output, "work_units": work})
        return ToolReply(output, work)

    def readback(self, invocation):
        ledger = self.output / ("producer-" + invocation.arguments.get("cell", "invalid"))
        if not (ledger / "REPLY.json").is_file():
            return None
        if json.loads((ledger / "INVOCATION.json").read_text()) != asdict(invocation):
            raise CellError("readback names another original producer invocation")
        reply = json.loads((ledger / "REPLY.json").read_text())
        with sqlite3.connect(self.output / "owner.sqlite") as db:
            row = db.execute("SELECT elapsed_ns FROM attempts WHERE partition=? AND request=? AND phase='invocation' ORDER BY rowid LIMIT 1",
                             (invocation.partition_digest, invocation.request_id)).fetchone()
        return ToolReply(**reply, original_elapsed_ns=row[0] if row else None)


def produce_candidates(artifact_root, output):
    parents = components(artifact_root, output)
    owner = JointCellOwner(Path(output) / "owner.sqlite")
    try:
        receipts = {cell: applied(owner.step(part("learn"), parents["learn"], "produce:" + cell, {"cell": cell}))
                    for cell in ("mem", "pred")}
        write_json(Path(output) / "PRODUCER_RECEIPTS.json", receipts)
    finally:
        owner.close()
    return {cell: load_models(Path(output) / ("producer-" + cell), "train:0")[cell + "_candidate"]
            for cell in ("mem", "pred")}
