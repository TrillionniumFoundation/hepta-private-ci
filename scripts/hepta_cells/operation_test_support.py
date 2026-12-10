"""Finite protocol fixture, not the frozen E4/E6 training or evaluation driver."""

from dataclasses import asdict
import json
import sqlite3

import numpy as np

from .bundle import Bundle, OPTIONAL, REQUIRED
from .component_types import Partition, digest
from .deterministic import NumericAlgorithm, RuleVerifier, ToolCell, ToolReply
from .operation_edge_owner import CellOperationOwner
from .operation_edges import CellOperationPlan
from .population import CellSpec, LINEAGES, PopulationPlan
from .population_closure import BUDGET, CONFIG, TOTAL, WorkflowPort, semantic
from .semantic import _digest
from .sign_operation_circuit import sign_operation_plan
from .temporal import TemporalKernel
from .temporal_component import TemporalComponent


class FixtureProposalPort:
    """Durable local protocol echo only; it does not train or qualify a model."""

    def __init__(self, root, lose_ack=False):
        self.root, self.lose_ack = root, lose_ack
        with sqlite3.connect(root / "tools.sqlite") as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS fixture_proposals(operation TEXT PRIMARY KEY, invocation TEXT NOT NULL, reply TEXT NOT NULL)"
            )

    def invoke(self, invocation):
        output = {
            "requested_cell": invocation.arguments["cell_id"],
            "fixture_only": True,
            "external_effects": 0,
        }
        reply = {"output": output, "work_units": 1}
        with sqlite3.connect(self.root / "tools.sqlite") as db:
            db.execute(
                "INSERT INTO fixture_proposals VALUES(?,?,?)",
                (
                    invocation.operation_id,
                    json.dumps(asdict(invocation), sort_keys=True),
                    json.dumps(reply, sort_keys=True),
                ),
            )
        if self.lose_ack and invocation.arguments["cell_id"] == "mem":
            raise ConnectionError("fixture lost ACK after durable local reply")
        return ToolReply(**reply)

    def readback(self, invocation):
        with sqlite3.connect(self.root / "tools.sqlite") as db:
            row = db.execute(
                "SELECT invocation,reply FROM fixture_proposals WHERE operation=?",
                (invocation.operation_id,),
            ).fetchone()
        if row is None or json.loads(row[0]) != asdict(invocation):
            return None
        with sqlite3.connect(self.root / "owner.sqlite") as db:
            cost = db.execute(
                "SELECT elapsed_ns FROM attempts WHERE partition=? AND request=? AND phase='invocation' ORDER BY rowid LIMIT 1",
                (invocation.partition_digest, invocation.request_id),
            ).fetchone()
        return ToolReply(
            **json.loads(row[1]), original_elapsed_ns=cost[0] if cost else None
        )


class OperationFixture:
    def __init__(
        self,
        root,
        customize=None,
        lose_ack=False,
        budgets=None,
        control_operation="logit_margin_sum_decision",
    ):
        self.root = root
        self.path = root / "owner.sqlite"
        self.profile = digest("operation-unit-profile-not-independent-eval")
        self.budgets = {
            role.lower(): (budgets or {}).get(role.lower(), BUDGET) for role in LINEAGES
        }
        self.rules = {
            "mem": _digest("local-head-sgd-v1", 2, 0.1, "cross_entropy"),
            "pred": digest(["adam-unit-fixture", 2, 0.05, 5.0]),
        }
        kernel = TemporalKernel("pred", CONFIG)
        fields = {name: digest(["operation-test", name]) for name in REQUIRED}
        fields.update({name: None for name in OPTIONAL})
        fields.update(
            base=kernel.kernel_sha256,
            heads=kernel.heads_sha256,
            composition=CONFIG.sha256,
        )
        self.learn_port = FixtureProposalPort(root, lose_ack)
        self.cells = {
            "perc": semantic("perc", np.eye(2), np.zeros(2)),
            "mem": semantic("mem", np.zeros((2, 2)), np.zeros(2)),
            "pred": TemporalComponent(
                kernel, Bundle("artifact:operation-test:parent", 1, fields), "legacy"
            ),
            "ctrl": NumericAlgorithm(
                control_operation, digest(["fixed-unit-control", control_operation])
            ),
            "verify": RuleVerifier(
                [
                    {"field": "action", "op": "member", "values": [0, 1]},
                    {"field": "action_partition", "op": "required"},
                    {"field": "action_request", "op": "required"},
                ],
                digest("bounded-exact-action-verification"),
            ),
            "act": ToolCell(
                "closure:act",
                digest("local verified action ledger"),
                WorkflowPort(root, "act"),
                digest("act-v1"),
            ),
            "learn": ToolCell(
                "fixture:propose",
                digest("protocol-echo-not-training"),
                self.learn_port,
                digest("fixture-learn-v1"),
            ),
        }
        specs = []
        for role in LINEAGES:
            name = role.lower()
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
                    role,
                    family,
                    kind,
                    self.cells[name].identity.digest,
                    "fixture:" + name,
                    trainable="heads"
                    if name == "mem"
                    else "kernel_and_heads"
                    if name == "pred"
                    else "frozen",
                    update_rule=self.rules.get(name),
                    evaluation_profile=self.profile if name in self.rules else None,
                    min_observations=1,
                    budget=self.budgets[name],
                    total_work_units=TOTAL,
                )
            )
        self.population = PopulationPlan(
            "principal:operation", "agent:operation", tuple(specs)
        )
        self.plan = sign_operation_plan(self.population)
        if customize:
            record = self.plan.record()
            customize(record)
            self.plan = CellOperationPlan.from_record(record)
        self.owner = CellOperationOwner(
            self.path, population=self.population, qualify_group=lambda *_: True
        )
        self.create_run("legacy")
        self.owner.manage_composition(self.plan.digest)
        self.owner.manage_edges(self.plan)
        self.create_run("run")

    def close(self):
        self.owner.close()

    def part(self, name, run="run"):
        return Partition(
            self.population.principal_id, self.population.agent_id, name, run
        )

    def component(self, name, run="run", cells=None):
        value = (cells or self.cells)[name]
        return (
            TemporalComponent(value.kernel, value.bundle, run)
            if name == "pred"
            else value
        )

    def create_run(self, run, cells=None):
        for name in self.cells:
            self.owner.create(
                self.part(name, run),
                self.component(name, run, cells),
                budget=self.budgets[name],
                total_work_units=TOTAL,
            )

    def step(
        self, name, mode, request, *, external=None, edges=(), run="run", cells=None
    ):
        envelopes = [
            self.owner.edge_envelope(
                self.part(source, run),
                source_request,
                self.part(name, run),
                request,
                port,
                target_mode=mode,
            )
            for source, source_request, port in edges
        ]
        return self.owner.step_mode(
            self.part(name, run),
            self.component(name, run, cells),
            request,
            mode,
            external=external,
            envelopes=envelopes,
        )

    def prepare_readouts(self, run="run", cells=None):
        result = {}
        result["perc"] = self.step(
            "perc",
            "input",
            "cue",
            external={"inputs": [[0.8, 0.0]]},
            run=run,
            cells=cells,
        )
        result["marker"] = self.step("perc", "marker", "marker", run=run, cells=cells)
        result["mem"] = self.step(
            "mem",
            "infer",
            "mem",
            edges=[("perc", "cue", "inputs")],
            run=run,
            cells=cells,
        )
        result["observe_cue"] = self.step(
            "pred",
            "observe_cue",
            "obs:0",
            edges=[("perc", "cue", "observation")],
            run=run,
            cells=cells,
        )
        result["observe_marker"] = self.step(
            "pred",
            "observe_marker",
            "obs:1",
            edges=[("perc", "marker", "observation")],
            run=run,
            cells=cells,
        )
        result["pred"] = self.step("pred", "predict", "pred", run=run, cells=cells)
        result["ctrl"] = self.step(
            "ctrl",
            "decide",
            "ctrl",
            edges=[("mem", "mem", "mem_logits"), ("pred", "pred", "pred_logits")],
            run=run,
            cells=cells,
        )
        return result

    def verify(self, request="effect:one", run="run", cells=None):
        return self.step(
            "verify",
            "check",
            request,
            edges=[("ctrl", "ctrl", "action")],
            run=run,
            cells=cells,
        )

    def act(
        self, request="effect:one", verify_request="effect:one", run="run", cells=None
    ):
        return self.step(
            "act",
            "record",
            request,
            edges=[
                ("ctrl", "ctrl", "action"),
                ("verify", verify_request, "verify_partition"),
                ("verify", verify_request, "verify_request"),
            ],
            run=run,
            cells=cells,
        )

    def candidates(self):
        """Two tiny source-derived updates for adoption tests; no task claim."""
        rows = self.owner.db.execute(
            "SELECT payload FROM intents WHERE partition=? AND request='mem'",
            (self.part("mem").digest,),
        ).fetchall()
        values = [np.asarray(json.loads(row[0])["inputs"][0]) for row in rows]
        mem, _ = self.cells["mem"].propose(
            values,
            np.asarray([int(v[0] > 0) for v in values]),
            artifact_id="artifact:unit:mem",
            evaluation_profile=self.profile,
            steps=2,
            learning_rate=0.1,
        )
        rows = self.owner.db.execute(
            "SELECT payload FROM intents WHERE partition=? AND request IN ('obs:0','obs:1') ORDER BY request",
            (self.part("pred").digest,),
        ).fetchall()
        observed = np.asarray([[json.loads(row[0])["observation"] for row in rows]])
        kernel, receipt = self.cells["pred"].kernel.train_candidate(
            observed,
            np.zeros((1, 1)),
            np.asarray([[False, True]]),
            updates=2,
            lr=0.05,
            clip=5.0,
        )
        bundle = self.cells["pred"].bundle.successor(
            "artifact:unit:pred",
            {
                **self.cells["pred"].bundle.components,
                "base": kernel.kernel_sha256,
                "heads": kernel.heads_sha256,
            },
            receipt["data_sha256"],
            self.rules["pred"],
            self.profile,
        )
        return [
            (self.part("mem"), mem),
            (self.part("pred"), TemporalComponent(kernel, bundle, "run")),
        ]
