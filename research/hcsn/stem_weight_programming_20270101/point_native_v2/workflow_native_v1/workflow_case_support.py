"""Helpers for the finite native Workflow qualification; no kernel at import."""
from dataclasses import asdict
import hashlib
import json
import struct
import sys


class Harness:
    def __init__(self, args):
        self.args = args
        sys.path.insert(0, str(args.runtime.resolve(strict=True)))
        from tools.hcsn.program_cell_20261231.object_tasks.hia_integer import NativeIntegerCell
        from tools.hcsn.program_cell_20261231.object_tasks.hia_point import NativePointHead
        from tools.hcsn.program_cell_20261231.object_tasks.objects import Frame, Goal, Node
        from tools.hcsn.program_cell_20261231.object_tasks.policy import Model
        from tools.hcsn.program_cell_20261231.object_tasks.session import Outcome
        from tools.hcsn.program_cell_20261231.object_tasks.workflow_owner import (
            Stage, StageBackends, Status, Workflow, WorkflowStopped,
        )
        self.Integer, self.Point = NativeIntegerCell, NativePointHead
        self.Frame, self.Goal, self.Node = Frame, Goal, Node
        self.Stage, self.Backends, self.Workflow = Stage, StageBackends, Workflow
        self.Status, self.Stopped, self.Outcome = Status, WorkflowStopped, Outcome
        raw = (args.parent.read_bytes(), args.child.read_bytes())
        expected = ("7c6a98def835452c386aa1edec91a5fe6e82d9e9dee20ba5a30abb35e01e471d",
                    "5da40d819cb8bbd9f6c68818f4b673bee73263fa3aa98710aef2ae0c0a9daf1c")
        if tuple(hashlib.sha256(x).hexdigest() for x in raw) != expected:
            raise ValueError("frozen parent/child model bytes differ")
        self.models = tuple(Model.loads(x) for x in raw)
        self.admission = json.loads(args.admission.read_bytes())
        self.protocol = json.loads(args.protocol.read_bytes())
        self.instances = []
        self.injected = {"program": 0, "point": 0}
        self.trace = (args.output / "TRACE.jsonl").open("x")

    def binding(self, index):
        program = self.Integer((self.args.integer_parent, self.args.integer_child)[index])
        point = self.Point(self.args.point, self.models[index],
            expected_build_sha256=self.admission["build_sha256"],
            expected_artifact_sha256=self.admission["artifact_sha256"])
        self.instances.append((program, point))
        return self.Backends(program, point)

    def plan(self, indexes=(0, 1), caps=(2, 2)):
        return tuple(self.Stage(self.models[index], self.Goal("button", "stage"+str(stage)), cap)
                     for stage, (index, cap) in enumerate(zip(indexes, caps)))

    def create(self, indexes=(0, 1), *, budget=2, caps=(2, 2),
               pending_timeout=100, deadline=1000):
        bindings = tuple(self.binding(index) for index in indexes)
        plan = self.plan(indexes, caps)
        keywords = dict(total_attempts=budget, start_ns=0, deadline_ns=deadline,
                        pending_timeout_ns=pending_timeout, max_age_ns=100)
        native = self.Workflow(plan, stage_backends=bindings, **keywords)
        numeric = self.Workflow(plan, **keywords)
        return native, numeric, bindings

    def frame(self, stage=0, revision=1, observed=10, *, empty=False):
        nodes = () if empty else (
            self.Node("target_"+str(stage), "button", "stage"+str(stage), (10, 20, 91, 93)),)
        return self.Frame(revision, observed, 128, 128, nodes)

    @staticmethod
    def local_counts(bindings):
        return [(b.program_backend.calls, b.point_backend.calls) for b in bindings]

    def counts(self):
        program = sum(p.calls for p, _ in self.instances)
        point = sum(q.calls for _, q in self.instances)
        return {"program_transport_calls": program,
                "actual_program_ffi_returns": program-self.injected["program"],
                "injected_program_returns": self.injected["program"],
                "point_transport_calls": point,
                "actual_point_ffi_returns": point-self.injected["point"],
                "injected_point_returns": self.injected["point"]}

    def projection(self, owner):
        """Normalize fresh identities only after checking their binding relations."""
        snapshot = owner.snapshot()
        result = asdict(snapshot)
        stages = tuple(entry.stage for entry in snapshot.completed)
        if stages != tuple(range(len(stages))):
            raise AssertionError("completed stages are not an ordered prefix")
        sessions = {entry.stage: entry.session_id for entry in snapshot.completed}
        if snapshot.session_id is not None:
            previous = sessions.setdefault(snapshot.stage, snapshot.session_id)
            if previous != snapshot.session_id:
                raise AssertionError("current and completed stage identities disagree")
        if len(set(sessions.values())) != len(sessions):
            raise AssertionError("different stages reused a Session identity")

        def ticket(value, stage, model, session, ordinal):
            if (value["workflow_id"] != snapshot.workflow_id or value["stage"] != stage
                    or value["ordinal"] != ordinal
                    or value["proposal"]["session_id"] != session
                    or value["proposal"]["model_id"] != model):
                raise AssertionError("proposal identity or ordinal relation changed")
            value["workflow_id"] = "workflow"
            value["proposal"]["session_id"] = "stage:"+str(stage)
            value["proposal"]["point_f64_le"] = struct.pack("<2d", *value["proposal"]["point"]).hex()

        used = 0
        for completion in result["completed"]:
            used += completion["attempts"]
            ticket(completion["proposal"], completion["stage"], completion["model_id"],
                   sessions[completion["stage"]], used)
            completion["session_id"] = "stage:"+str(completion["stage"])
        if result["pending"] is not None:
            ticket(result["pending"], snapshot.stage, snapshot.model_id,
                   snapshot.session_id, snapshot.used)
        result["workflow_id"] = "workflow"
        result["session_id"] = None if snapshot.session_id is None else "stage:"+str(snapshot.stage)
        result["status"] = snapshot.status.value
        return result

    def emit(self, kind, **record):
        self.trace.write(json.dumps({"kind": kind, "counts": self.counts(), **record},
                                    sort_keys=True) + "\n")
        self.trace.flush()
