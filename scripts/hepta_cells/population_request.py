"""A bounded JSON request port consuming retained population sessions.

Embedding hosts supply their immutable component loader. The CLI uses the
existing numeric-cue reference artifacts; it is not an Agentd deployment or a
claim of language/tool-task competence. No request can adopt a model or choose
an unbound component. Operation readback never repeats an unknown invocation.
"""

import argparse
import json
from pathlib import Path
import sys

from .component_types import CellError, _bounded_json, _token
from .lifecycle import CellOwner


REQUEST_SCHEMA = "hepta.population-request.v1"
INPUT_SCHEMA = "hepta.population-request-input.v1"


class PopulationRequestPort:
    """Connect bounded caller requests to real version-pinned owner operations."""

    def __init__(self, owner, load_component):
        from .population_session import PopulationSessions

        self.sessions = PopulationSessions(owner, load_component)

    def handle(self, request):
        _bounded_json(request)
        if type(request) is not dict or request.get("schema") != REQUEST_SCHEMA:
            raise CellError("unknown population request schema")
        operation = request.get("operation")
        common = {"schema", "operation", "request_id"}
        extra = {
            "open": {"input", "retrieval_views"},
            "resume": set(),
            "step": {"cell_id", "step_id", "payload"},
            "reconcile": {"cell_id", "step_id"},
        }
        if (
            type(operation) is not str
            or operation not in extra
            or set(request) != common | extra[operation]
        ):
            raise CellError("population request fields differ from the operation")
        if operation in ("step", "reconcile"):
            _token(request["cell_id"])
            _token(request["step_id"])
        if operation == "open":
            session = self.sessions.open(
                request["request_id"],
                {"schema": INPUT_SCHEMA, "input": request["input"]},
                request["retrieval_views"],
            )
        else:
            session = self.sessions.resume(request["request_id"])
        if (
            type(session.payload) is not dict
            or set(session.payload) != {"schema", "input"}
            or session.payload["schema"] != INPUT_SCHEMA
        ):
            raise CellError("session belongs to a different request protocol")
        reply = dict(
            schema="hepta.population-request-reply.v1",
            request_id=request["request_id"],
            operation=operation,
            session_digest=session.snapshot["session_digest"],
        )
        if operation in ("open", "resume"):
            reply.update(snapshot=session.snapshot, input=session.payload)
        elif operation == "step":
            reply["receipt"] = session.step(
                request["cell_id"], request["step_id"], request["payload"]
            )
        else:
            reply["receipt"] = session.reconcile(request["cell_id"], request["step_id"])
        _bounded_json(reply, 4194304)
        return reply


class NumericReferenceArtifacts:
    """Load exact parent/candidate artifacts from the existing numeric study.

    Tags locate retained bytes only. Selection uses the session's identity, never
    the current population or a latest tag. Missing historical bytes are an error.
    New host implementations can supply a different loader to the same port.
    """

    def __init__(self, root):
        self.root = Path(root).resolve()

    def __call__(self, partition, binding):
        from .component_types import digest
        from .deterministic import NumericAlgorithm, RuleVerifier, ToolCell
        from .population_closure import PROTOCOL, WorkflowPort, load_model, semantic
        import numpy as np

        name, run = partition.cell_id, partition.run_id
        if name in ("mem", "pred"):
            for tag in ("parent", "candidate"):
                record_path = self.root / f"{name}-{tag}.json"
                if record_path.is_file():
                    record = json.loads(record_path.read_text())
                    if record["identity"] == binding["identity_digest"]:
                        return load_model(self.root, name, tag, run)
            raise CellError("the session's historical model artifact is unavailable")
        if name == "perc":
            return semantic("perc", np.eye(2), np.zeros(2))
        if name == "ctrl":
            return NumericAlgorithm(
                "dot", digest("frozen sum of MEM/PRED logit margins")
            )
        if name == "verify":
            return RuleVerifier(
                [
                    {"field": "action", "op": "member", "values": [0, 1]},
                    {"field": "action_partition", "op": "required"},
                    {"field": "action_request", "op": "required"},
                ],
                digest("bounded binary local action bound to one operation"),
            )
        if name == "act":
            return ToolCell(
                "closure:act",
                digest("local verified action ledger"),
                WorkflowPort(self.root, "act"),
                digest("act-v1"),
            )
        if name == "learn":
            return ToolCell(
                "closure:learn",
                digest(["candidate-only-workflow", PROTOCOL]),
                WorkflowPort(self.root, "learn"),
                digest("learn-v1"),
            )
        raise CellError("cell is not part of the numeric reference profile")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CellError("duplicate JSON field")
        result[key] = value
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--numeric-reference-root", type=Path, required=True)
    args = parser.parse_args(argv)
    root = args.numeric_reference_root.resolve()
    if not (root / "owner.sqlite").is_file():
        raise CellError("an initialized numeric reference owner is required")
    owner = CellOwner(root / "owner.sqlite")
    port = PopulationRequestPort(owner, NumericReferenceArtifacts(root))
    try:
        while True:
            raw = sys.stdin.buffer.readline(262146)
            if not raw:
                return 0
            try:
                if len(raw) > 262144:
                    raise CellError("request line exceeds the bounded interface")
                request = json.loads(raw, object_pairs_hook=_unique_object)
                reply = dict(ok=True, result=port.handle(request))
            except (CellError, ValueError, OSError) as error:
                reply = dict(
                    ok=False, error=dict(type=type(error).__name__, message=str(error))
                )
            sys.stdout.write(_bounded_json(reply, 4194304) + "\n")
            sys.stdout.flush()
            if len(raw) > 262144:
                return 2
    finally:
        owner.close()


if __name__ == "__main__":
    raise SystemExit(main())
