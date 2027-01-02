"""Declared finite Cell policy laws, not an owner or an activation capability.

This reference adapter is Python/exact Fraction. It does not deserialize the
Rust owner, authenticate manifests, convert physical units, or execute a model.
"""
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction as F
from hashlib import sha256
import json
import re

from joint_moment_state import MAX_ATOMS, MAX_DIMENSION, MAX_TOTAL_COUNT

MAX_DOCUMENT_BYTES = 65536
MAX_DOCUMENT_TOTAL = 262144


class ObjectiveFamily(Enum):
    CONTRIBUTION_VECTOR = "contribution_vector"
    H36_RECURSIVE = "h36_recursive"
    GLOBAL_TERMINAL_NDU = "global_terminal_ndu"
    GLOBAL_TERMINAL_EMPIRICAL_QUALITY = "global_terminal_empirical_quality"


class CostMode(Enum):
    SUBTRACT_DECLARED_FEES = "subtract_declared_fees"
    EXCLUDED_SIDE_LEDGER = "excluded_side_ledger"


@dataclass(frozen=True)
class CommonContract:
    family: ObjectiveFamily
    cost_mode: CostMode
    input_manifest: bytes
    terminal_manifest: bytes
    cost_manifest: bytes
    unit_manifest: bytes
    cost_components: tuple
    payoff_box: tuple


@dataclass(frozen=True)
class TerminalAtom:
    sample_id: str
    count: int
    terminal: F
    fees: tuple


@dataclass(frozen=True)
class EvaluationError:
    scope: str
    bound: object
    evidence: object


@dataclass(frozen=True)
class FrozenLaw:
    contract: CommonContract
    policy_version: str
    policy_declaration: bytes
    execution_declaration: bytes
    atoms: tuple
    evaluation_error: EvaluationError


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    if type(value) is F:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is tuple or type(value) is list:
        return [canonical(item) for item in value]
    if type(value) is dict:
        return {key: canonical(item) for key, item in value.items()}
    require(value is None or type(value) in (str, int, bool), "bounded canonical value required")
    return value


def identity(value):
    return sha256(json.dumps(canonical(value), sort_keys=True,
                             separators=(",", ":")).encode()).hexdigest()


def document(journal, name, raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_DOCUMENT_BYTES,
            "complete bounded declaration bytes required: " + name)
    require(journal["document_bytes"] + len(raw) <= MAX_DOCUMENT_TOTAL,
            "aggregate declaration byte bound")
    journal["document_bytes"] += len(raw)
    digest = sha256(raw).hexdigest()
    journal["documents"][name] = {"bytes": len(raw), "sha256": digest, "hex": raw.hex()}
    return digest


def admit_contract(work, journal, role, contract):
    require(type(contract) is CommonContract, "exact CommonContract required")
    require(type(contract.family) is ObjectiveFamily and type(contract.cost_mode) is CostMode,
            "explicit objective and cost mode required")
    allowed = {
        ObjectiveFamily.GLOBAL_TERMINAL_NDU: CostMode.SUBTRACT_DECLARED_FEES,
        ObjectiveFamily.GLOBAL_TERMINAL_EMPIRICAL_QUALITY: CostMode.EXCLUDED_SIDE_LEDGER,
    }
    require(contract.family in allowed, "contribution/H36 are not global terminal objectives")
    require(allowed[contract.family] is contract.cost_mode, "objective/cost placement mismatch")
    require(type(contract.cost_components) is tuple and
            1 <= len(contract.cost_components) <= MAX_DIMENSION, "declared cost component bound")
    for label in contract.cost_components:
        require(type(label) is str and re.fullmatch("[a-z][a-z0-9_]{0,63}", label) is not None,
                "canonical cost component required")
    require(len(set(contract.cost_components)) == len(contract.cost_components),
            "duplicate cost component")
    require(type(contract.payoff_box) is tuple and len(contract.payoff_box) == 2,
            "explicit payoff box required")
    for value in contract.payoff_box:
        work.number(value)
    require(-4 <= contract.payoff_box[0] <= contract.payoff_box[1] <= 4,
            "original payoff box domain")
    result = {}
    for name, raw in (("input_law", contract.input_manifest),
                      ("terminal_contract", contract.terminal_manifest),
                      ("cost_contract", contract.cost_manifest), ("units", contract.unit_manifest)):
        result[name] = document(journal, role + "." + name, raw)
    result["cost_contract"] = identity((result["cost_contract"], contract.cost_components,
                                         contract.cost_mode.value))
    result["terminal_contract"] = identity((result["terminal_contract"], contract.family.value,
                                             contract.payoff_box))
    return result


def admit_law(work, journal, role, law):
    require(type(law) is FrozenLaw, "exact FrozenLaw required")
    require(type(law.atoms) is tuple and 1 <= len(law.atoms) <= MAX_ATOMS,
            "original finite atom count bound")
    record = {"rows": [], "total_count": 0, "unknown_cost": False, "moments": None}
    journal["laws"][role] = record
    require(type(law.policy_version) is str and
            re.fullmatch("[A-Za-z0-9_.:-]{1,128}", law.policy_version) is not None,
            "explicit bounded policy version required")
    record["policy_version"] = law.policy_version
    policy = identity((law.policy_version, document(journal, role + ".policy", law.policy_declaration)))
    execution = document(journal, role + ".execution", law.execution_declaration)
    seen = set()
    for index, atom in enumerate(law.atoms):
        row = {"index": index, "complete": False, "fees": []}
        record["rows"].append(row)
        journal["current_atom"] = (role, index)
        require(type(atom) is TerminalAtom, "exact TerminalAtom required")
        require(type(atom.sample_id) is str and
                re.fullmatch("[A-Za-z0-9_.:-]{1,256}", atom.sample_id) is not None,
                "bounded sample identity required")
        require(atom.sample_id not in seen, "duplicate sample identity")
        seen.add(atom.sample_id)
        row["sample_id"] = atom.sample_id
        require(type(atom.count) is int and 0 <= atom.count <= MAX_TOTAL_COUNT,
                "nonnegative bounded count required")
        row["count"] = atom.count
        record["total_count"] += atom.count
        require(record["total_count"] <= MAX_TOTAL_COUNT, "original total count bound")
        work.number(atom.terminal)
        require(-4 <= atom.terminal <= 4, "terminal outside original [-4,4] domain")
        row["terminal"] = atom.terminal
        require(type(atom.fees) is tuple and len(atom.fees) == len(law.contract.cost_components),
                "complete declared fee vector required")
        for fee in atom.fees:
            if fee is None:
                record["unknown_cost"] = True
            else:
                work.number(fee)
                require(0 <= fee <= 4, "nonnegative bounded fee required")
            row["fees"].append(fee)
        row["complete"] = True
    require(record["total_count"] > 0, "positive total count required")
    error = law.evaluation_error
    require(type(error) is EvaluationError, "explicit evaluation error required")
    require(type(error.scope) is str and error.scope == "declared_finite_objective",
            "finite-law error scope required; population anchor is not supplied")
    record["evaluation_error"] = {"bound_type": type(error.bound).__name__,
                                  "scope": error.scope, "bound": None, "evidence": None}
    if error.bound is None:
        require(error.evidence is None, "unknown error must not carry a claimed witness")
    else:
        work.number(error.bound)
        require(error.bound >= 0, "nonnegative evaluation error required")
        record["evaluation_error"]["bound"] = error.bound
        record["evaluation_error"]["evidence"] = document(journal, role + ".error", error.evidence)
    journal["current_atom"] = None
    return {"policy": policy, "execution_law": identity((execution, record["rows"])),
            "input_axis": tuple((row["sample_id"], row["count"]) for row in record["rows"])}


def reduce_law(work, record, contract):
    first = second = F(0)
    record["reduction"] = []
    for row in record["rows"]:
        detail = {"sample_id": row["sample_id"]}
        record["reduction"].append(detail)
        fee = work.total(row["fees"]) if contract.cost_mode is CostMode.SUBTRACT_DECLARED_FEES else F(0)
        detail["fee_in_payoff"] = fee
        value = work.op("sub", row["terminal"], fee)
        detail["net_or_explicit_quality_payoff"] = value
        require(contract.payoff_box[0] <= value <= contract.payoff_box[1], "payoff outside common box")
        p = work.op("div", F(row["count"]), F(record["total_count"]))
        detail["probability"] = p
        first = work.op("add", first, work.op("mul", p, value))
        second = work.op("add", second, work.op("mul", p, work.op("mul", value, value)))
        detail["partial_mean"], detail["partial_second"] = first, second
    variance = work.op("sub", second, work.op("mul", first, first))
    require(variance >= 0, "finite law variance must be nonnegative")
    result = {"mean": first, "second": second, "variance": variance}
    record["moments"] = result
    return result
