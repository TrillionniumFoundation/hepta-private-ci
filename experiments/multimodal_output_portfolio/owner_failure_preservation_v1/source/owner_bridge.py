"""Thin trusted admission bridge; every shared resource reservation has one owner."""
from dataclasses import asdict, dataclass

from experiments.multimodal_output_portfolio.forward_process_interface_20261229.budget_types import Cost, Frontier
from state_codec import clone_tree, read_snapshot, tree_digest, write_snapshot


@dataclass(frozen=True)
class CommittedStep:
    record: dict
    emission: object


def require_binding(adapter, binding):
    if asdict(binding) != adapter.binding:
        raise ValueError("owner and adapter immutable bindings differ")


class OwnerProcess:
    def __init__(self, owner, adapter, binding, payload, frontier):
        require_binding(adapter,binding)
        adapter.validate(payload)
        if tree_digest(payload) != frontier.state_digest:
            raise ValueError("payload and external frontier differ")
        self.owner, self.adapter, self.binding = owner, adapter, binding
        self.payload, self.frontier = payload, frontier
        self.physical_history = []
        self.failed = False

    @classmethod
    def register(cls, owner, run_id, process_id, adapter, binding):
        require_binding(adapter,binding)
        payload = adapter.initial_payload()
        frontier = owner.register(run_id,process_id,binding,tree_digest(payload),adapter.allowed_actions)
        return cls(owner,adapter,binding,payload,frontier)

    @classmethod
    def restore(cls, owner, adapter, binding, snapshot_path, snapshot_sha256):
        require_binding(adapter,binding)
        snapshot = read_snapshot(snapshot_path,snapshot_sha256)
        if snapshot["binding"] != asdict(binding):
            raise ValueError("snapshot model/objective/legal/support/resource identities differ")
        adapter.validate(snapshot["payload"])
        old = Frontier(**snapshot["frontier"])
        if tree_digest(snapshot["payload"]) != old.state_digest:
            raise ValueError("snapshot tensor state differs from committed frontier")
        fresh = owner.restore(old,binding)
        return cls(owner,adapter,binding,snapshot["payload"],fresh)

    def step(self, action, raw_input=None, operation_id=None):
        if self.failed or tree_digest(self.payload) != self.frontier.state_digest:
            raise ValueError("failed process or uncommitted local state")
        quoted = self.adapter.quote(action,self.payload)
        if action == "initialize":
            self.adapter.validate_raw_input(raw_input)
        elif raw_input is not None:
            raise ValueError("generation accepts only its own pending emission")
        operation = operation_id or f"{self.frontier.process_id}:{self.payload['action_index']:03d}"
        ticket = self.owner.admit(self.frontier,operation,action,Cost(**quoted))
        before_calls = self.adapter.physical_calls
        try:
            result = self.adapter.execute_admitted(action,self.payload,raw_input)
        except BaseException as primary_error:
            self.failed = True
            # If the worker dies before this block, the persistent owner remains
            # pending. It still cannot restore or automatically refund the ticket.
            failure = dict(operation_id=operation,action=action,outcome="failed",
                reserved_cost=quoted, observed_neural_calls=self.adapter.physical_calls-before_calls,
                actual_complete_cost_confirmed=False, reservation_is_consumption=False,
                primary_error_type=type(primary_error).__name__,
                owner_failure_commit_confirmed=False, failure_record_error_type=None)
            try:
                self.frontier = self.owner.complete(ticket,self.frontier.state_digest,"failed")
                failure['owner_failure_commit_confirmed'] = True
            except BaseException as failure_error:
                failure['failure_record_error_type'] = type(failure_error).__name__
            self.physical_history.append(failure)
            raise
        outcome = "stopped" if result["payload"]["phase"] == "TERMINAL" else "succeeded"
        try:
            completed = self.owner.complete(ticket,result["state_digest"],outcome)
        except BaseException:
            # Do not repeat a completion after an ambiguous database failure.
            # Actual computation is observed; durable commit status is unknown.
            self.failed = True
            self.physical_history.append(dict(operation_id=operation,action=action,
                outcome="commit_unconfirmed",reserved_cost=quoted,observed_cost=result["observed_cost"],
                actual_complete_cost_confirmed=True, owner_commit_confirmed=False))
            raise
        self.payload, self.frontier = result["payload"], completed
        record = dict(process_id=completed.process_id,operation_id=operation,action=action,
            outcome=outcome,quoted_cost=quoted,observed_cost=result["observed_cost"],
            state_digest=result["state_digest"],emission_digest=tree_digest(result["emission"]),
            numerical_kernel_seconds=result["elapsed_seconds"])
        self.physical_history.append(record)
        # Returned tensors are independent copies, accessible only after commit.
        # This is not an acknowledgement of external transport or user delivery.
        return CommittedStep(record,clone_tree(result["emission"]))

    def snapshot(self, path):
        if self.failed or self.payload["phase"] in ("NEW","TERMINAL"):
            raise ValueError("only committed initialized active states may be snapshotted")
        return write_snapshot(path,self.payload,asdict(self.frontier),asdict(self.binding))


def physical_projection(records):
    """Compare semantic actions; management epochs and wall clocks are separate."""
    return [{key:row[key] for key in ("process_id","operation_id","action","outcome", "quoted_cost",
             "observed_cost","state_digest","emission_digest")} for row in records]
