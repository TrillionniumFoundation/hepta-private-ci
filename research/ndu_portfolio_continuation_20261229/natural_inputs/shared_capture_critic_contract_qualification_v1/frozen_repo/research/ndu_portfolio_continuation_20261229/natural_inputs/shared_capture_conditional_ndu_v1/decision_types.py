"""Source-only metadata contracts, not owner tickets or a learned value model."""
from dataclasses import asdict, dataclass
import hashlib
import json
import re

MAX_INTEGER = (1 << 63) - 1
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
KINDS = ("image", "video")


def integer(value, label, maximum=MAX_INTEGER):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(label)
    return value


def digest(value, label):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(label)
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def identity(value):
    return hashlib.sha256(canonical(value)).hexdigest()


@dataclass(frozen=True)
class BindingSet:
    model_generation: str
    objective_digest: str
    resource_profile_digest: str
    support_digest: str
    context_digest: str
    conditional_law_digest: str
    critic_generation: str
    feature_schema_digest: str
    ndu_profile_digest: str
    score_rule_digest: str

    def __post_init__(self):
        for name, value in asdict(self).items():
            digest(value, name)

    def sha256(self):
        return identity(asdict(self))


@dataclass(frozen=True)
class FrontierView:
    process_id: str
    epoch: int
    revision: int
    state_digest: str
    status: str
    pending_operation: str | None = None

    def __post_init__(self):
        if self.process_id not in ("controller", "decision", "image", "video"):
            raise ValueError("explicit four-member composition")
        integer(self.epoch, "epoch")
        integer(self.revision, "revision")
        digest(self.state_digest, "committed payload identity")
        if self.status not in ("active", "stopped") or self.pending_operation is not None:
            raise ValueError("pending or failed state is not a committed observation")


@dataclass(frozen=True)
class MemberView:
    kind: str
    frontier: FrontierView
    phase: str
    action_index: int
    emitted_count: int

    def __post_init__(self):
        if self.kind not in KINDS or type(self.frontier) is not FrontierView:
            raise ValueError("original image or video member")
        if self.frontier.process_id != self.kind:
            raise ValueError("member/frontier mismatch")
        integer(self.action_index, "action index", 8)
        integer(self.emitted_count, "emitted count", 4)
        n, k = self.action_index, self.emitted_count
        if self.kind == "image":
            valid = ((self.phase == "NEW" and (n, k) == (0, 0))
                or (self.phase == "READOUT_READY" and (n, k) == (1, 0))
                or (self.phase == "TERMINAL" and (n, k) in ((1, 0), (2, 0), (2, 1))))
        else:
            valid = ((self.phase == "NEW" and (n, k) == (0, 0))
                or (self.phase == "READOUT_READY" and k < 4 and n == 1 + 2*k)
                or (self.phase == "ADVANCE_READY" and 1 <= k <= 3 and n == 2*k)
                or (self.phase == "TERMINAL" and (
                    (k == 0 and n in (1, 2)) or (k == 4 and n == 8)
                    or (1 <= k <= 3 and n in (2*k + 1, 2*k + 2)))))
        if not valid or (self.phase == "TERMINAL") != (self.frontier.status == "stopped"):
            raise ValueError("phase/progress/status is not an original reachable model state")


@dataclass(frozen=True)
class CommittedView:
    run_id: str
    bindings: BindingSet
    controller: FrontierView
    decision: FrontierView
    members: tuple[MemberView, MemberView]
    remaining: tuple[int, int, int, int]
    used_operations: int
    maximum_operations: int
    retained_bytes: int
    maximum_retained_bytes: int
    completed_stages: int
    maximum_stages: int
    deadline_reached: bool
    future_targets_exposed: bool = False

    def __post_init__(self):
        if type(self.run_id) is not str or re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", self.run_id) is None:
            raise ValueError("run identity")
        if type(self.bindings) is not BindingSet:
            raise ValueError("explicit immutable scientific identities")
        for item, name in ((self.controller, "controller"), (self.decision, "decision")):
            if type(item) is not FrontierView or item.process_id != name:
                raise ValueError("complete registered controller and paid decision member")
        if self.controller.status != "active":
            raise ValueError("closed controller cannot select a new model action")
        if type(self.members) is not tuple or any(type(x) is not MemberView for x in self.members):
            raise ValueError("typed committed members")
        if tuple(x.kind for x in self.members) != KINDS:
            raise ValueError("exact ordered image/video members")
        if type(self.remaining) is not tuple or len(self.remaining) != len(AXES):
            raise ValueError("four-axis remaining reservation")
        for axis, value in zip(AXES, self.remaining):
            integer(value, axis)
        for name in ("used_operations", "maximum_operations", "retained_bytes",
                     "maximum_retained_bytes", "completed_stages", "maximum_stages"):
            integer(getattr(self, name), name)
        if (not 1 <= self.maximum_operations <= 100_000
                or not 1 <= self.maximum_retained_bytes <= 4*1024*1024
                or not 1 <= self.maximum_stages <= 256
                or self.used_operations > self.maximum_operations
                or self.retained_bytes > self.maximum_retained_bytes
                or self.completed_stages > self.maximum_stages):
            raise ValueError("bounded owner/cursor contract")
        if type(self.deadline_reached) is not bool or self.future_targets_exposed is not False:
            raise ValueError("unrevealed future-target filtration")

    def sha256(self):
        return identity(asdict(self))


@dataclass(frozen=True)
class ProposedBatch:
    observation_sha256: str
    bindings_sha256: str
    mode: str
    actions: tuple[tuple[str, str], ...]
    authority: str = "DENY_ALL"

    def __post_init__(self):
        digest(self.observation_sha256, "observed state identity")
        digest(self.bindings_sha256, "scientific binding identity")
        if self.mode not in ("dispatch", "wait", "cleanup") or self.authority != "DENY_ALL":
            raise ValueError("metadata proposal cannot grant execution authority")
        if type(self.actions) is not tuple or len(self.actions) > 3:
            raise ValueError("bounded explicit action batch")
        for row in self.actions:
            if type(row) is not tuple or len(row) != 2 or any(type(x) is not str for x in row):
                raise ValueError("literal member/action pairs")
