"""Closed direct-pair owner records; scoped diagnostics, never reward authority."""
from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import sys

import evaluator_prefix as legacy
import prefix_codec as old
import risk_budget_ledger as risk
import sequential_utility as sequential

Refusal = sequential.Refusal
MAX_ORIGINAL = 32 * 1024 * 1024
MAX_RPC_INPUT = 64 * 1024 * 1024
MAX_REQUEST = 1024 * 1024
MAX_REPORT = 1024 * 1024
MAX_POSTLUDE = 64 * 1024
MAX_RECEIPT = old.MAX_RECEIPT
MAX_DATABASE = 1024 * 1024 * 1024
ATTEMPT_RESERVE = (MAX_ORIGINAL + 3 * MAX_REQUEST + 2 * MAX_REPORT
                   + MAX_POSTLUDE + MAX_RECEIPT + old.MAX_FAILURE + 1024 * 256)
PROFILE = "hepta.direct-pair-prefix.v1:empty-v1-transfer;same-db;one-claim;original-before-verify;precomparison-cost;deny-all"
PROFILE_SHA256 = sha256(PROFILE.encode()).hexdigest()
SOURCE_NAMES = ("direct_pair_codec.py", "direct_pair_collect.py", "direct_pair_host.py",
                "direct_pair_prefix.py", "direct_pair_process.py", "direct_pair_state.py")
FALSE_FLAGS = (
    "end_to_end_cost_complete", "full_lifecycle_net_utility_established",
    "production_reward_authorized", "production_adoption_authorized",
    "source_independence_established", "prospective_registration_verified",
    "cross_partition_consensus_established",
)
require = old.require
canonical = old.canonical
decoded = old.decoded
label = old.label
digest = old.digest


@dataclass(frozen=True)
class DirectOwnerPlan:
    owner_id: str
    protocol_sha256: str
    source_pins: tuple[tuple[str, str], ...]
    host_binding_sha256: str
    maximum_trials: int = 4096
    maximum_attempts: int = 4096
    payload_budget: int = 512 * 1024 * 1024
    profile_sha256: str = PROFILE_SHA256


@dataclass(frozen=True)
class DirectIntent:
    attempt_id: str
    call_id: str
    ordinal: int
    previous_prefix_sha256: str
    plan_sha256: str
    request_sha256: str
    source_identities: tuple[tuple[str, str], ...]
    task_call_ids: tuple[str, ...]


def source_checks(plan, legacy_plan, reader):
    require(type(plan) is DirectOwnerPlan and plan.profile_sha256 == PROFILE_SHA256,
            "exact direct owner profile required")
    old.verify_sources(legacy_plan, reader)
    require(type(plan.source_pins) is tuple
            and all(type(row) is tuple and len(row) == 2 for row in plan.source_pins)
            and tuple(name for name, _ in plan.source_pins) == SOURCE_NAMES,
            "exact direct source closure required")
    root = Path(__file__).resolve().parent
    for name, expected in plan.source_pins:
        digest(expected)
        module = sys.modules.get(name.removesuffix(".py"))
        require(module is not None and Path(module.__file__) == root / name,
                "actual direct import origin differs")
        path = root / name
        before = path.stat()
        require(not path.is_symlink() and path.is_file() and before.st_nlink == 1
                and 0 < before.st_size <= 2 * 1024 * 1024, "bounded actual direct source required")
        raw = path.read_bytes()
        after = path.stat()
        identity = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
        require(identity(before) == identity(after) and len(raw) == before.st_size
                and sha256(raw).hexdigest() == expected, "actual direct source bytes differ")


def owner_payload(plan, legacy_payload, risk_binding, path_identity):
    label(plan.owner_id)
    for value in (plan.protocol_sha256, plan.host_binding_sha256, risk_binding):
        digest(value)
    for count in (plan.maximum_trials, plan.maximum_attempts):
        require(type(count) is int and 1 <= count <= 4096, "bounded direct owner count")
    require(type(plan.payload_budget) is int
            and ATTEMPT_RESERVE <= plan.payload_budget <= 512 * 1024 * 1024,
            "joint direct payload budget")
    require(type(path_identity) is tuple and len(path_identity) == 2
            and all(type(value) is int and value >= 0 for value in path_identity),
            "actual prefix device/inode identity required")
    return canonical({
        "schema": "hepta-direct-pair-owner-v1", "plan": asdict(plan),
        "legacy_owner_sha256": sha256(legacy_payload).hexdigest(),
        "risk_plan_binding": risk_binding, "prefix_file_identity": list(path_identity),
    }, MAX_REQUEST)


def intent_wire(intent):
    require(type(intent) is DirectIntent, "exact DirectIntent required")
    for value in (intent.attempt_id, intent.call_id):
        label(value)
    for value in (intent.previous_prefix_sha256, intent.plan_sha256, intent.request_sha256):
        digest(value)
    require(type(intent.ordinal) is int and 1 <= intent.ordinal <= 4096, "bounded unit ordinal")
    old.identities(intent.source_identities, preclaim=True)
    require(len(intent.source_identities) <= 255, "reserve one permanent original-outcome token")
    require(type(intent.task_call_ids) is tuple and 2 <= len(intent.task_call_ids) <= 514
            and tuple(sorted(set(intent.task_call_ids))) == intent.task_call_ids,
            "complete canonical batch/task call identities required")
    for call in intent.task_call_ids:
        label(call)
        require(call != intent.call_id, "controller call cannot alias an arm/task call")
    row = asdict(intent)
    row["source_identities"] = [list(value) for value in intent.source_identities]
    row["task_call_ids"] = list(intent.task_call_ids)
    canonical(row, MAX_REQUEST)
    return row


def intent_read(value):
    try:
        row = dict(value)
        row["source_identities"] = tuple(tuple(item) for item in row["source_identities"])
        row["task_call_ids"] = tuple(row["task_call_ids"])
        intent = DirectIntent(**row)
        require(intent_wire(intent) == value, "direct intent encoding differs")
        return intent
    except (KeyError, TypeError, AttributeError) as error:
        raise Refusal("closed direct intent required") from error


def call_tokens(intent):
    return tuple("direct-call:" + sha256(call.encode()).hexdigest()
                 for call in (intent.call_id, *intent.task_call_ids))


def cost_tokens(values):
    require(type(values) is tuple and 1 <= len(values) <= 24
            and tuple(sorted(set(values))) == values, "canonical whole-owner cost receipts required")
    for value in values:
        digest(value)
    return tuple("direct-cost:" + value for value in values)


def fraction(value):
    return old.fraction_read(value)


def scoped_unit(contract, intent, report, original_sha256):
    """Only the actual host's pinned verifier produces this closed report.

    The owner calls that host itself; there is no public seal_fixture/unit escape.
    This parser does not independently authenticate a claimed host or real source.
    """
    require(type(report) is dict and set(report) == {
        "schema", "plan_sha256", "request_sha256", "original_sha256", "host_binding_sha256",
        "verifier_binary_sha256", "verification_receipt_sha256", "typed_original_sha256",
        "observer_response_sha256", "source_current_readback_sha256", "usability",
        "parent_sha256", "candidate_sha256", "source_identities", "cost_receipt_sha256",
        "components", "parent_costs", "candidate_costs", "common_costs",
        "planned_tasks", "observed_pairs", "missing_pairs", "parent_physical", "candidate_physical",
        *FALSE_FLAGS,
    }, "closed actual direct verifier report required")
    require(report["schema"] == "hepta-direct-pair-readback-v1"
            and report["usability"] == "CompleteScopedObservations",
            "complete scoped direct observations required")
    require(all(report[name] is False for name in FALSE_FLAGS), "authority or complete-cost promotion refused")
    for name in ("host_binding_sha256", "verifier_binary_sha256", "verification_receipt_sha256",
                 "typed_original_sha256", "observer_response_sha256", "source_current_readback_sha256"):
        digest(report[name])
    require(report["plan_sha256"] == intent.plan_sha256
            and report["request_sha256"] == intent.request_sha256
            and report["original_sha256"] == original_sha256,
            "original direct request/plan/result differs")
    require(report["parent_sha256"] == contract.parent_sha256
            and report["candidate_sha256"] == contract.candidate_sha256,
            "frozen actual candidate pair differs")
    identities = tuple(tuple(row) for row in report["source_identities"])
    tokens = old.identities(identities)
    require(tuple(row for row in identities if row[0] != "outcome_receipt_sha256") == intent.source_identities
            and any(kind == "outcome_receipt_sha256" for kind, _ in identities),
            "source preclaims or original observation identity differs")
    cost_ids = tuple(report["cost_receipt_sha256"])
    cost_tokens(cost_ids)
    rows = report["components"]
    require(type(rows) is list and 1 <= len(rows) <= 256, "complete direct components required")
    seen, parent, candidate, count = set(), Fraction(0), Fraction(0), 0
    for row in rows:
        require(type(row) is dict and set(row) == {
            "component_sha256", "tasks", "parent_accepted", "candidate_accepted"},
            "closed direct component counts required")
        digest(row["component_sha256"])
        require(row["component_sha256"] not in seen, "duplicate direct component")
        seen.add(row["component_sha256"])
        n, old_count, new_count = row["tasks"], row["parent_accepted"], row["candidate_accepted"]
        require(all(type(value) is int for value in (n, old_count, new_count))
                and 1 <= n <= 256 and 0 <= old_count <= n and 0 <= new_count <= n,
                "bounded exact direct acceptance counts required")
        count += n
        parent += Fraction(old_count, n)
        candidate += Fraction(new_count, n)
    require(type(report["planned_tasks"]) is int and 1 <= count == report["planned_tasks"] <= 256
            and type(report["observed_pairs"]) is int and report["observed_pairs"] == count
            and type(report["missing_pairs"]) is int and report["missing_pairs"] == 0,
            "missing, extra or dropped direct tasks")
    states = {"not_started", "completed", "failed", "timed_out", "cancelled", "indeterminate"}
    for field in ("parent_physical", "candidate_physical"):
        counts = report[field]
        require(type(counts) is dict and set(counts) == states
                and all(type(value) is int and 0 <= value <= count for value in counts.values())
                and sum(counts.values()) == count, "complete physical counts required")
    paired_costs = []
    for field in ("parent_costs", "candidate_costs", "common_costs"):
        values = report[field]
        require(type(values) is list and len(values) == len(contract.costs), "all measured cost axes required")
        amounts = []
        for axis, value in zip(contract.costs, values, strict=True):
            require(type(value) is dict and set(value) == {"name", "unit", "amount"}
                    and value["name"] == axis.name and value["unit"] == axis.unit,
                    "declared cost axis or unit differs")
            amount = fraction(value["amount"])
            require(0 <= amount <= axis.maximum, "cost outside the fixed bound")
            amounts.append(amount)
        paired_costs.append(tuple(amounts))
    return sequential.PairedUnit(
        intent.ordinal, "direct-pair:" + original_sha256, tokens,
        contract.parent_sha256, contract.candidate_sha256,
        parent / len(rows), candidate / len(rows), paired_costs[0], paired_costs[1],
    ), identities, cost_ids
