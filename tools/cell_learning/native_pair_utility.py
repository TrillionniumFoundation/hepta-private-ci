"""Read original native paired archives into whole-batch utility observations.

This read-only adapter requires an independently pinned, owner-loaded Chain
reader. It calls that reader's complete archive replay; a completion JSON alone
is insufficient. Costs cover the measured owned CPU and wall batch only.
"""

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from types import ModuleType

from sequential_utility import Contract, MAX_COMPONENTS, PairedUnit, Readback, Refusal, replay

SCHEMA = "hepta-native-pair-utility-readback-v1"
COST_PROTOCOL = "native-pair-owned-cpu-wall-v1"
COST_SCOPE = "wait4 owned collector PID plus descendants it reaped; excludes caller preparation and GPU"
READER = "dev_native_head_next_use_pair.py"
SOURCE_NAMES = tuple(sorted((
    READER, "dev_native_head_evaluation.py", "dev_owned_evaluation.py",
    "dev_owned_wait4_timeval.py", "w1_owned_process_collector_v1.py",
)))
AXES = {"owned-cpu": "cpu_ns", "owned-wall": "wall_ns"}
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
FALSE_FLAGS = (
    "execution_authenticated", "source_build_authenticated", "outcomes_authenticated",
    "training_lineage_verified", "statistical_independence_established", "independent_user_evidence",
    "native_learning_checkpoint_replayed", "candidate_adoption_authorized", "final_use_authorized",
    "cost_completeness_verified", "hard_cpu_quota_enforced", "learning_reward_authorized",
    "consensus_credit_authorized", "settlement_authorized", "production_activation", "may_dispatch_again",
    "prospective_plan_authenticated", "provenance_authenticated", "independent_components_verified",
    "per_component_costs_measured", "training_costs_measured", "net_usefulness_established",
    "atomic_read_snapshot_verified",
)


@dataclass(frozen=True)
class ReaderPins:
    files: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ArchiveBinding:
    root: str
    admission_sha256: str
    pair_plan_sha256: str
    completion_sha256: str


@dataclass(frozen=True)
class BatchObservation:
    unit: PairedUnit
    completion_sha256: str
    source_identities: tuple[tuple[str, str], ...]
    components_json: bytes
    batch_costs_json: bytes
    declared_source_pair_json: bytes


@dataclass(frozen=True)
class NativeUtilityReadback:
    observations: tuple[BatchObservation, ...]
    diagnostic: Readback
    schema: str = SCHEMA
    cost_scope: str = COST_SCOPE
    full_cost_accounting_verified: bool = False
    training_storage_network_costs_measured: bool = False
    per_component_costs_measured: bool = False
    execution_authenticated: bool = False
    independent_sources_authenticated: bool = False
    prospective_registration_verified: bool = False
    statistical_significance_established: bool = False
    net_usefulness_established: bool = False
    production_reward_authorized: bool = False
    production_activation: bool = False


def _require(condition, message):
    if not condition:
        raise Refusal(message)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(value):
    _require(type(value) is str and DIGEST.fullmatch(value) is not None and value != "0" * 64,
             "nonzero independent SHA-256 pin required")


def _read(path, limit):
    path = Path(path)
    _require(path.is_absolute() and path.resolve(strict=True) == path, "unredirected absolute file required")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        _require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= limit,
                 "bounded nonempty regular input required")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(before.st_size + 1)
        after = os.fstat(fd)
        identity = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
        _require(identity(before) == identity(after) == identity(path.lstat())
                 and len(raw) == before.st_size, "input changed during read")
        return raw
    finally:
        os.close(fd)


def _check_reader(reader, pins):
    _require(type(reader) is ModuleType and reader.__name__ == "dev_native_head_next_use_pair",
             "explicit owner-loaded Chain reader module required")
    _require(type(pins) is ReaderPins and type(pins.files) is tuple
             and all(type(row) is tuple and len(row) == 2 for row in pins.files),
             "immutable independent source pins required")
    _require(tuple(name for name, _ in pins.files) == SOURCE_NAMES, "exact five-file reader closure required")
    path = Path(reader.__file__)
    _require(path.name == READER and path.is_absolute(), "reader origin differs")
    expected_origins = (
        (reader.native, "dev_native_head_evaluation.py"),
        (reader.native.owned, "dev_owned_evaluation.py"),
    )
    for module, name in expected_origins:
        _require(type(module) is ModuleType and Path(module.__file__) == path.with_name(name),
                 "mixed reader import origin refused")
    for name, expected in pins.files:
        _digest(expected)
        _require(sha256(_read(path.with_name(name), 2 * 1024 * 1024)).hexdigest() == expected,
                 "independent reader source pin differs")


def _check_contract(contract):
    replay(contract, ())
    _require(contract.unit_kind == "disjoint-batch", "native costs require one whole disjoint-batch unit")
    _require(contract.parent_sha256 != contract.candidate_sha256, "distinct frozen candidate pair required")
    _require(contract.cost_protocol_id == COST_PROTOCOL, "unsupported incomplete-cost protocol")
    _require(len(contract.costs) == 2 and {axis.name for axis in contract.costs} == set(AXES)
             and all(axis.unit == "ns" for axis in contract.costs),
             "both owned-cpu and owned-wall axes in ns are required")


def _fraction(value):
    _require(type(value) is dict and set(value) == {"numerator", "denominator"},
             "closed exact quality fraction required")
    numerator, denominator = value["numerator"], value["denominator"]
    _require(type(numerator) is int and type(denominator) is int and denominator > 0
             and max(abs(numerator).bit_length(), denominator.bit_length()) <= 128,
             "bounded exact quality fraction required")
    result = Fraction(numerator, denominator)
    _require(result.numerator == numerator and result.denominator == denominator,
             "canonical reduced quality fraction required")
    return result


def _adapt_report(contract, report, admission, completion_pin, ordinal):
    _require(type(report) is dict and report.get("schema") == "trnm-native-head-next-use-pair-readback-v1"
             and report.get("status") == "COMPLETED_LOCAL_PAIRED_NEXT_USE_READBACK",
             "complete original paired readback required")
    _require(all(report.get(name) is False for name in FALSE_FLAGS), "missing or promoted native authority flag")
    _require(report.get("original_decision") == "Selection" and report.get("selected_arm") == "candidate",
             "NoUpdate or absent candidate use is not a frozen-candidate observation")
    for field, head in (("parent_sha256", "parent"), ("candidate_sha256", "candidate")):
        expected = getattr(contract, field)
        _require(admission[head]["head_digest"] == expected, "frozen admission candidate pair changed")
    _require(report["parent_head_digest"] == contract.parent_sha256
             and report["selected_head_digest"] == contract.candidate_sha256,
             "measured candidate pair differs from the frozen contract")
    costs = report["batch_costs"]
    _require(costs["scope"] == COST_SCOPE and costs["unit"] == "nanoseconds"
             and costs["component_allocation"] == "NOT_MEASURED"
             and costs["training_storage_network_costs"] == "NOT_MEASURED",
             "whole-batch incomplete-cost scope differs")
    for arm in ("parent_next_use", "selected_next_use"):
        _require(type(costs[arm]) is dict and set(costs[arm]) == {"cpu_ns", "wall_ns"}
                 and all(type(value) is int and 0 < value < 2**128 for value in costs[arm].values()),
                 "both actual positive CPU and wall batch measurements required")
    summary = report["summary"]
    components = summary["components"]
    _require(type(components) is list and 0 < len(components) <= MAX_COMPONENTS,
             "bounded original provenance components required")
    identities = set()
    for component in components:
        for entry in component["identities"]:
            _require(type(entry) in (list, tuple) and len(entry) == 2
                     and entry[0] in ("cluster_id", "source_event_sha256", "outcome_receipt_sha256")
                     and type(entry[1]) is str and 0 < len(entry[1]) <= 128,
                     "original provenance identity differs")
            identities.add(tuple(entry))
    source_identities = tuple(sorted(identities))
    _require(source_identities, "source identity closure is empty")
    source_tokens = tuple(sorted(
        "native-source:" + sha256(_canonical([field, value])).hexdigest()
        for field, value in source_identities
    ))
    _require(len(source_tokens) <= MAX_COMPONENTS, "source identity closure exceeds the fixed utility bound")
    unit = PairedUnit(
        ordinal=ordinal,
        unit_id="native-pair:" + completion_pin,
        source_components=source_tokens,
        parent_sha256=contract.parent_sha256,
        candidate_sha256=contract.candidate_sha256,
        parent_quality=_fraction(summary["equal_component_parent_correct_rate"]),
        candidate_quality=_fraction(summary["equal_component_selected_correct_rate"]),
        parent_costs=tuple(Fraction(costs["parent_next_use"][AXES[axis.name]]) for axis in contract.costs),
        candidate_costs=tuple(Fraction(costs["selected_next_use"][AXES[axis.name]]) for axis in contract.costs),
    )
    _require(_fraction(summary["equal_component_correct_gain"]) == unit.candidate_quality - unit.parent_quality,
             "paired quality difference differs")
    return BatchObservation(
        unit=unit, completion_sha256=completion_pin, source_identities=source_identities,
        components_json=_canonical(components), batch_costs_json=_canonical(costs),
        declared_source_pair_json=_canonical(report["declared_source_pair"]),
    )


def _read_archive(contract, binding, ordinal, reader, pins):
    _require(type(binding) is ArchiveBinding and type(binding.root) is str, "immutable archive binding required")
    for pin in (binding.admission_sha256, binding.pair_plan_sha256, binding.completion_sha256):
        _digest(pin)
    root = Path(binding.root)
    _require(root.is_absolute() and root.resolve(strict=True) == root, "unredirected absolute archive required")
    raw = _read(root / "PAIR_COMPLETION.json", 16 * 1024 * 1024)
    _require(sha256(raw).hexdigest() == binding.completion_sha256, "independent completion pin differs")
    report = reader.review(root, binding.admission_sha256, binding.pair_plan_sha256)
    _require(_canonical(reader.native.owned.decode(raw)) == _canonical(report), "complete archive replay differs")
    _require(report["reader_source_sha256"] == dict(pins.files)[READER], "completion reader pin differs")
    admission_raw = _read(root / "ADMISSION.json", 16 * 1024 * 1024)
    _require(sha256(admission_raw).hexdigest() == binding.admission_sha256, "independent admission pin differs")
    admission = reader.native.validate_admission(reader.native.owned.decode(admission_raw))
    result = _adapt_report(contract, report, admission, binding.completion_sha256, ordinal)
    _require(_read(root / "PAIR_COMPLETION.json", 16 * 1024 * 1024) == raw, "completion changed during adaptation")
    return result


def read_prefix(contract, bindings, *, reader, reader_pins):
    """Replay every archive, refuse overlapping sources, then evaluate one batch per unit.

    The caller supplies its already frozen Contract and independent source and
    archive pins. No budget, price, alpha, candidate or threshold is inferred
    from outcomes. A malformed tail refuses the complete prefix.
    """
    try:
        _check_contract(contract)
        _require(type(bindings) is tuple and len(bindings) <= contract.maximum_units,
                 "bounded immutable archive prefix required")
        _check_reader(reader, reader_pins)
        observations = []
        sources = set()
        for ordinal, binding in enumerate(bindings, 1):
            observation = _read_archive(contract, binding, ordinal, reader, reader_pins)
            _require(not sources.intersection(observation.unit.source_components),
                     "duplicate or overlapping original source identity across batches")
            sources.update(observation.unit.source_components)
            observations.append(observation)
        _check_reader(reader, reader_pins)
        diagnostic = replay(contract, tuple(item.unit for item in observations))
        return NativeUtilityReadback(tuple(observations), diagnostic)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        if isinstance(error, Refusal):
            raise
        raise Refusal("complete native prefix refused: " + str(error)) from error
