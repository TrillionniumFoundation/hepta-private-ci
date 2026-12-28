"""Bounded wire records and actual-source pins for the local prefix owner.

This module does not authenticate external observations or grant release rights.
"""
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import native_pair_utility as native
import risk_budget_ledger as risk
import sequential_utility as sequential

Refusal = sequential.Refusal
MAX_INTENT = 32 * 1024
MAX_UNIT = 64 * 1024
MAX_RECEIPT = 2 * 1024 * 1024
MAX_FAILURE = 4096
MAX_DATABASE = 1024 * 1024 * 1024
ATTEMPT_RESERVE = MAX_INTENT + MAX_UNIT + MAX_RECEIPT + 256 * 256 + MAX_FAILURE
PROFILE = "hepta.prefix.v1:one-stream;preclaim;original-seal;full-replay;no-refund;exact-hex-receipt"
PROFILE_SHA256 = sha256(PROFILE.encode()).hexdigest()
SOURCE_NAMES = tuple(sorted((
    "evaluator_prefix.py", "prefix_codec.py", "native_pair_utility.py",
    "risk_budget_ledger.py", "sequential_utility.py",
)))
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class PrefixPlan:
    owner_id: str
    protocol_sha256: str
    source_pins: tuple[tuple[str, str], ...]
    mode: str = "fixture-only-v1"
    chain_reader_pins: tuple[tuple[str, str], ...] = ()
    maximum_trials: int = 4096
    maximum_attempts: int = 4096
    payload_budget: int = 512 * 1024 * 1024
    profile_sha256: str = PROFILE_SHA256


@dataclass(frozen=True)
class Stream:
    stream_id: str
    protocol_sha256: str
    source_owner_id: str


@dataclass(frozen=True)
class Intent:
    attempt_id: str
    call_id: str
    ordinal: int
    request_sha256: str
    plan_sha256: str
    previous_prefix_sha256: str
    source_identities: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class PrefixReadback:
    trial_id: str
    state: str
    committed_units: int
    prefix_sha256: str
    unresolved_attempt_id: str | None
    original_receipt: bytes | None
    historical_diagnostic: sequential.Readback
    current_complete: bool
    local_journal_prefix_verified: bool = field(default=True, init=False)
    statistical_process_continuity_verified: bool = field(default=False, init=False)
    evaluation_execution_authorized: bool = field(default=False, init=False)
    holdout_release_authorized: bool = field(default=False, init=False)
    production_adoption_authorized: bool = field(default=False, init=False)
    production_reward_authorized: bool = field(default=False, init=False)
    full_cost_accounting_verified: bool = field(default=False, init=False)
    source_authenticated: bool = field(default=False, init=False)
    cross_partition_consensus_established: bool = field(default=False, init=False)


def require(condition, message):
    if not condition:
        raise Refusal(message)


def label(value):
    require(type(value) is str and _LABEL.fullmatch(value) is not None, "bounded identity required")


def digest(value):
    require(type(value) is str and _DIGEST.fullmatch(value) is not None
            and value != "0" * 64, "nonzero SHA-256 identity required")


def canonical(value, limit=MAX_UNIT):
    try:
        data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    except (TypeError, ValueError, UnicodeError) as error:
        raise Refusal("canonical bounded JSON required") from error
    require(len(data) <= limit, "canonical payload exceeds frozen limit")
    return data


def decoded(data, limit=MAX_UNIT):
    require(type(data) in (str, bytes), "retained JSON text required")
    raw = data.encode("ascii") if type(data) is str else data
    require(0 < len(raw) <= limit, "retained payload bound")
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise Refusal("malformed retained JSON") from error
    require(canonical(value, limit) == raw, "noncanonical retained JSON")
    return value


def fraction_wire(value):
    value = Fraction(value)
    return [str(value.numerator), str(value.denominator)]


def fraction_read(value):
    require(type(value) is list and len(value) == 2
            and all(type(item) is str and 0 < len(item) <= 41 for item in value),
            "bounded exact fraction required")
    try:
        result = Fraction(int(value[0]), int(value[1]))
    except (ValueError, ZeroDivisionError) as error:
        raise Refusal("invalid fraction") from error
    require(fraction_wire(result) == value
            and max(abs(result.numerator).bit_length(), result.denominator.bit_length()) <= 128,
            "canonical 128-bit fraction required")
    return result


def contract_wire(contract):
    sequential.replay(contract, ())
    value = asdict(contract)
    for name in ("alpha", "minimum_gain"):
        value[name] = fraction_wire(getattr(contract, name))
    value["stakes"] = [fraction_wire(item) for item in contract.stakes]
    for row, axis in zip(value["costs"], contract.costs, strict=True):
        row["maximum"] = fraction_wire(axis.maximum)
        row["utility_per_unit"] = fraction_wire(axis.utility_per_unit)
    return value


def contract_read(value):
    try:
        row = dict(value)
        for name in ("alpha", "minimum_gain"):
            row[name] = fraction_read(row[name])
        row["stakes"] = tuple(fraction_read(item) for item in row["stakes"])
        row["costs"] = tuple(sequential.CostAxis(
            axis["name"], axis["unit"], fraction_read(axis["maximum"]),
            fraction_read(axis["utility_per_unit"])) for axis in row["costs"])
        result = sequential.Contract(**row)
        require(canonical(contract_wire(result)) == canonical(value), "changed contract encoding")
        return result
    except (KeyError, TypeError, AttributeError) as error:
        raise Refusal("closed Contract required") from error


def unit_wire(contract, unit):
    sequential._unit(contract, unit)
    row = asdict(unit)
    row["source_components"] = list(unit.source_components)
    for name in ("parent_quality", "candidate_quality"):
        row[name] = fraction_wire(getattr(unit, name))
    for name in ("parent_costs", "candidate_costs"):
        row[name] = [fraction_wire(item) for item in getattr(unit, name)]
    return row


def unit_read(contract, value):
    try:
        row = dict(value)
        row["source_components"] = tuple(row["source_components"])
        for name in ("parent_quality", "candidate_quality"):
            row[name] = fraction_read(row[name])
        for name in ("parent_costs", "candidate_costs"):
            row[name] = tuple(fraction_read(item) for item in row[name])
        result = sequential.PairedUnit(**row)
        require(unit_wire(contract, result) == value, "changed unit encoding")
        return result
    except (KeyError, TypeError, AttributeError) as error:
        raise Refusal("closed PairedUnit required") from error


def identities(value, *, preclaim=False):
    require(type(value) is tuple and 0 < len(value) <= 256, "bounded identity closure required")
    for item in value:
        require(type(item) is tuple and len(item) == 2 and item[0] in (
            "cluster_id", "source_event_sha256", "outcome_receipt_sha256"),
            "unknown source identity")
        require(type(item[1]) is str and 0 < len(item[1]) <= 128, "bounded source identity required")
        if item[0] != "cluster_id":
            digest(item[1])
        require(not preclaim or item[0] != "outcome_receipt_sha256", "outcome is not a preclaim")
    require(tuple(sorted(set(value))) == value, "canonical identity closure required")
    require(any(kind == "source_event_sha256" for kind, _ in value), "stable source event required")
    return tuple(sorted("native-source:" + sha256(canonical(list(item))).hexdigest() for item in value))


def intent_wire(intent):
    require(type(intent) is Intent, "exact Intent required")
    label(intent.attempt_id)
    label(intent.call_id)
    require(type(intent.ordinal) is int and 1 <= intent.ordinal <= 4096, "bounded next ordinal required")
    for item in (intent.request_sha256, intent.plan_sha256, intent.previous_prefix_sha256):
        digest(item)
    identities(intent.source_identities, preclaim=True)
    row = asdict(intent)
    row["source_identities"] = [list(item) for item in intent.source_identities]
    canonical(row, MAX_INTENT)
    return row


def intent_read(value):
    try:
        row = dict(value)
        row["source_identities"] = tuple(tuple(item) for item in row["source_identities"])
        result = Intent(**row)
        require(intent_wire(result) == value, "changed intent encoding")
        return result
    except (KeyError, TypeError, AttributeError) as error:
        raise Refusal("closed Intent required") from error


def diagnostic_wire(result):
    values = (*result.capitals, result.mixture, result.observed_utility_sum, result.score_bound)
    digits = sum((abs(item.numerator).bit_length() + 3) // 4
                 + (item.denominator.bit_length() + 3) // 4 for item in values)
    require(digits <= MAX_RECEIPT - 4096, "exact derived receipt exceeds frozen resource bound")
    pair = lambda value: {"numerator_hex": format(value.numerator, "x"),
                          "denominator_hex": format(value.denominator, "x")}
    row = asdict(result)
    row["capitals"] = [pair(item) for item in result.capitals]
    for name in ("mixture", "observed_utility_sum", "score_bound"):
        row[name] = pair(getattr(result, name))
    return row


def verify_sources(plan, reader):
    require(type(plan) is PrefixPlan and plan.profile_sha256 == PROFILE_SHA256,
            "actual prefix profile differs")
    root = Path(__file__).resolve().parent
    modules = {
        "evaluator_prefix.py": sys.modules.get("evaluator_prefix"),
        "prefix_codec.py": sys.modules[__name__], "native_pair_utility.py": native,
        "risk_budget_ledger.py": risk, "sequential_utility.py": sequential,
    }
    require(type(plan.source_pins) is tuple
            and all(type(item) is tuple and len(item) == 2 for item in plan.source_pins)
            and tuple(name for name, _ in plan.source_pins) == SOURCE_NAMES, "exact five-source pins required")
    for name, expected in plan.source_pins:
        digest(expected)
        module = modules[name]
        require(module is not None and Path(module.__file__) == root / name, "actual import origin differs")
        path = root / name
        before = path.stat()
        require(not path.is_symlink() and path.is_file() and before.st_nlink == 1
                and 0 < before.st_size <= 2 * 1024 * 1024, "bounded actual source file required")
        data = path.read_bytes()
        after = path.stat()
        signature = lambda state: (state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns, state.st_ctime_ns)
        require(signature(before) == signature(after) and len(data) == before.st_size
                and sha256(data).hexdigest() == expected, "actual source bytes differ")
    if plan.mode == "native-owned-batch-v1":
        native._check_reader(reader, native.ReaderPins(plan.chain_reader_pins))
    else:
        require(plan.mode == "fixture-only-v1" and reader is None and plan.chain_reader_pins == (),
                "fixture owner cannot impersonate native reader")


def owner_payload(plan, risk_binding):
    label(plan.owner_id)
    digest(plan.protocol_sha256)
    digest(risk_binding)
    for value in (plan.maximum_trials, plan.maximum_attempts):
        require(type(value) is int and 1 <= value <= 4096, "bounded owner count required")
    require(type(plan.payload_budget) is int and ATTEMPT_RESERVE <= plan.payload_budget <= 512 * 1024 * 1024,
            "bounded owner payload budget required")
    return canonical({"schema": "hepta-local-prefix-owner-v1", "risk_plan_binding": risk_binding,
                      "plan": asdict(plan)}, MAX_INTENT)
