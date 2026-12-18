"""Read-only policy planning on an existing owner; no native/model call or budget allocation."""
from dataclasses import asdict
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import threading

from plan_semantics import CORE_COMMIT, POLICY_SHA256, compile_plan, digest, interpret_native, profile, token_key

CORE_FILES = {
    "policy_math": "e5c733b1cf114f95d9cecc9f6f810c8b9c9c30320d299513598fb974715127b5",
    "observables": "da6c6e8c06082d3c691f72e9042aa830dfa1cf0e3e5ec19cad287030cf8ac8c6",
    "policy": "12b5049e3884e3e3944a06932b3cacfa95a0a9432d8b7553f20ddf7710be4c85",
}
_REGISTRY = sys.__dict__.setdefault("_hepta_frozen_policy_semantics_v1",
                                  {"pid": os.getpid(), "lock": threading.RLock(), "paths": {}})


def _process():
    if os.getpid() != _REGISTRY["pid"]:
        raise RuntimeError("Semantic plans, like path owners, cannot cross a process boundary")


def _current(cursor, checkpoint):
    from adapter import cursor_binding_sha, cursor_state_sha
    from owner import restore_checkpoint
    if cursor_binding_sha(cursor) != checkpoint.binding_sha256:
        raise ValueError("The actual cursor binding differs from the current owner token")
    observed = cursor_state_sha(cursor)
    owner = restore_checkpoint(checkpoint, observed)
    return owner, observed, owner.receipt()


class FrozenPlanner:
    """Aliases attach to one registered policy/risk plan; they do not reset its clock."""
    def __init__(self, policy_path, core_directory):
        _process()
        path, core = Path(policy_path).resolve(), Path(core_directory).resolve()
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != POLICY_SHA256:
            raise ValueError("Only the already fitted and published policy bytes are admitted")
        document = json.loads(payload)
        if document["core_source_commit"] != CORE_COMMIT:
            raise ValueError("The frozen policy's generation source differs")
        for name, expected in CORE_FILES.items():
            source = core/(name+".py")
            if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
                raise ValueError("An exact frozen inference dependency is required")
            if name in sys.modules and Path(sys.modules[name].__file__).resolve() != source:
                raise ValueError("A previously imported inference module has a different origin")
        sys.path.insert(0, str(core))
        modules = {name: importlib.import_module(name) for name in CORE_FILES}
        for name, module in modules.items():
            if Path(module.__file__).resolve() != core/(name+".py"):
                raise ValueError("An inference dependency resolved to an unexpected origin")
        self.policy, self.observables = modules["policy"], modules["observables"]
        self.head0 = self.policy.coefficients(document["head0"], (12, 3))
        self.head1 = self.policy.coefficients(document["head1"], (12, 2))
        if hashlib.sha256(self.head0.tobytes()+self.head1.tobytes()).hexdigest() != document["coefficient_sha256"]:
            raise ValueError("The exact registered float64 coefficient bytes are required")
        self.head0.flags.writeable = self.head1.flags.writeable = False
        self.thread = threading.get_ident()

    def _serial(self):
        _process()
        if threading.get_ident() != self.thread:
            raise RuntimeError("This bounded planner is serial on its creating thread")

    def bind_initial(self, cursor, checkpoint, eta0):
        """Call once after allocation at original noise; this adds no budget or model work."""
        self._serial()
        owner, observed, receipt = _current(cursor, checkpoint)
        context = {"path_id": checkpoint.path_id, "binding_sha256": checkpoint.binding_sha256,
                   "initial_state_sha256": observed, "cap": receipt["cap"],
                   "eta0": eta0, "policy_sha256": POLICY_SHA256}
        if cursor.k != 0:
            raise ValueError("Risk and policy must be bound before the first continuation")
        profile(context, cursor.k, checkpoint, receipt, observed)
        state = cursor.state.detach().cpu().numpy()
        if self.observables.array_sha(state) != cursor.binding["initial_noise_sha256"]:
            raise ValueError("Initial policy binding must use the original noise state")
        if owner.receipt() != receipt:
            raise RuntimeError("The physical owner changed during semantic binding")
        with _REGISTRY["lock"]:
            if checkpoint.path_id in _REGISTRY["paths"]:
                raise RuntimeError("The existing path's risk/policy plan cannot be allocated again")
            _REGISTRY["paths"][checkpoint.path_id] = context
        return digest(context)

    def _context(self, checkpoint):
        with _REGISTRY["lock"]:
            context = _REGISTRY["paths"].get(checkpoint.path_id)
            if context is None or context["binding_sha256"] != checkpoint.binding_sha256:
                raise ValueError("No matching initial semantic plan; restoration cannot create one")
            return dict(context)

    def prepare(self, cursor, checkpoint, initial_noise):
        self._serial()
        owner, observed, receipt = _current(cursor, checkpoint)
        context = self._context(checkpoint)
        remaining, horizon, eta = profile(context, cursor.k, checkpoint, receipt, observed)
        state = cursor.state.detach().cpu().numpy().copy()
        condition = cursor.context.detach().cpu().numpy().copy()
        if (self.observables.array_sha(condition) != cursor.binding["context_sha256"]
                or self.observables.array_sha(initial_noise) != cursor.binding["initial_noise_sha256"]):
            raise ValueError("Policy observations must match the cursor's original context/noise")
        decision = self.policy.decide(cursor.k, state, condition, initial_noise,
                                      remaining, eta, self.head0, self.head1)
        plan = compile_plan(context, cursor.k, checkpoint, receipt, observed, decision)
        _, after_observed, after = _current(cursor, checkpoint)
        if after_observed != observed or after != receipt:
            raise RuntimeError("Current state or shared owner changed during scoring")
        return plan, {"decision": decision, "plan": asdict(plan),
                      "native_calls": 0, "model_calls": 0, "budget_allocated": 0}

    def accept_native(self, cursor, checkpoint, plan, native_id):
        """Check the observed gate output; the unchanged Owned action must then call begin."""
        self._serial()
        owner, observed, receipt = _current(cursor, checkpoint)
        context = self._context(checkpoint)
        remaining, horizon, eta = profile(context, cursor.k, checkpoint, receipt, observed)
        if (digest(context) != plan.context_sha256 or token_key(checkpoint) != plan.checkpoint
                or digest(receipt) != plan.owner_receipt_sha256
                or (cursor.k, remaining, horizon, eta) != (plan.node, plan.remaining, plan.horizon, plan.eta)):
            raise ValueError("A selected plan is stale or belongs to another semantic/physical path")
        command = interpret_native(plan, native_id)
        if owner.receipt() != receipt:
            raise RuntimeError("Selection changed the authoritative physical owner")
        return command
