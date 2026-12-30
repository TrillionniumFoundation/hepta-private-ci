"""Bounded learning-trial admission and instrumented invocation contracts."""

from dataclasses import asdict, dataclass
import base64
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cell-policy-evolution"))

from policy_owner import PolicyCellOwner
from hepta_cells.component_types import CellError, Partition, _bounded_json, _hex, _token, digest
from hepta_cells.semantic_component import SemanticComponent


class PendingTrial(CellError):
    """Execution may have happened; only explicit evidence readback can resolve it."""


@dataclass(frozen=True)
class TrialAdmission:
    source_digest: str
    work_digest: str
    request_digest: str
    profile_digest: str
    admission_authority_digest: str
    evaluator_digest: str


def counts(value, meters, *, positive=False):
    if type(value) is not dict or not set(value) <= set(meters):
        raise CellError("work vector names an unknown meter")
    result = {name: value.get(name, 0) for name in sorted(meters)}
    if any(type(n) is not int or not 0 <= n <= 10**9 for n in result.values()) or (positive and not any(result.values())):
        raise CellError("work vector must contain bounded nonnegative integer counts")
    return result


def component_bindings(owner, components, *, admitted=False):
    if type(components) is not dict or not 1 <= len(components) <= 3:
        raise CellError("trial requires one to three actual semantic components")
    bindings, caps = {}, {}
    for name, pair in sorted(components.items()):
        if type(pair) is not tuple or len(pair) != 2:
            raise CellError("component binding requires (Partition, SemanticComponent)")
        part, component = pair
        if type(part) is not Partition or type(component) is not SemanticComponent or name != part.cell_id:
            raise CellError("trial component must be an original exact semantic Cell")
        owner.population_plan.spec(part)
        identity = asdict(component.identity)
        if admitted:
            owner._population.describe(part, component)
            cell = owner._cell(part)
            current = owner.db.execute("SELECT identity FROM population_current WHERE cell_id=?", (name,)).fetchone()
            if current is None or json.loads(current["identity"]) != identity or json.loads(cell["identity"]) != identity:
                raise CellError("trial source is not the admitted active component")
        bindings[name] = {"partition": asdict(part), "identity": identity}
        caps[name] = asdict(component._cell.budget)
    return bindings, caps


def make_envelope(owner, value, components):
    value = json.loads(_bounded_json(value))
    if type(value) is not dict or set(value) != {"allowance_id", "admission_authority_digest", "evaluator_digest", "profiles", "max_trials", "max_readbacks", "max_invocations_per_trial", "meters"}:
        raise CellError("initial trial allowance requires the exact immutable envelope")
    _token(value["allowance_id"])
    for name in ("admission_authority_digest", "evaluator_digest"):
        _hex(value[name])
    if value["evaluator_digest"] != owner._envelope["evaluator_digest"]:
        raise CellError("trial accounting cannot replace the admitted policy evaluator")
    profiles = value["profiles"]
    if type(profiles) is not list or not 1 <= len(profiles) <= 8 or sorted(set(profiles)) != profiles:
        raise CellError("trial profiles require a sorted bounded unique allowlist")
    for profile in profiles:
        _hex(profile)
    for name, upper in (("max_trials", 128), ("max_readbacks", 8), ("max_invocations_per_trial", 65536)):
        if type(value[name]) is not int or not 1 <= value[name] <= upper:
            raise CellError("trial or readback row capacity exceeds its hard bound")
    if type(value["meters"]) is not dict or not 1 <= len(value["meters"]) <= 8:
        raise CellError("trial allowance requires one to eight fixed resource meters")
    for name, meter in value["meters"].items():
        _token(name)
        if type(meter) is not dict or set(meter) != {"identity_digest", "dimensions", "unit", "total_calls", "train_steps_by_cell"}:
            raise CellError("meter fields differ")
        _hex(meter["identity_digest"])
        if meter["unit"] not in ("native_invocation", "host_operation"):
            raise CellError("meter units are invocation counts, not inferred FLOPs or energy")
        dimensions = meter["dimensions"]
        if type(dimensions) is not dict or not 1 <= len(dimensions) <= 8:
            raise CellError("meter dimensions must be explicit and bounded")
        for axis, size in dimensions.items():
            _token(axis)
            if type(size) is not int or not 1 <= size <= 10**6:
                raise CellError("meter dimensions must be positive bounded integers")
        if type(meter["total_calls"]) is not int or not 1 <= meter["total_calls"] <= 10**9:
            raise CellError("total invocation allowance is outside its hard bound")
    _, caps = component_bindings(owner, components, admitted=True)
    for meter in value["meters"].values():
        cost = meter["train_steps_by_cell"]
        if type(cost) is not dict or set(cost) != set(caps) or any(type(n) is not int or not 0 <= n <= caps[name]["max_train_steps"] for name, n in cost.items()):
            raise CellError("every meter must explicitly bind its per-Cell training-step contribution")
    return {"schema": "hepta.learning-trial-envelope.v1", **value, "semantic_caps": caps,
            "principal_id": owner.population_plan.principal_id, "agent_id": owner.population_plan.agent_id}


def training_costs(envelope, vector):
    return {cell: sum(vector[name] * meter["train_steps_by_cell"][cell] for name, meter in envelope["meters"].items())
            for cell in envelope["semantic_caps"]}


def trial_request(owner, trial_id, source, work, maximum, profile, components, learning):
    _token(trial_id)
    _hex(profile)
    source, work, learning = (json.loads(_bounded_json(value)) for value in (source, work, learning))
    if type(work) is not dict or set(work) != {"kind", "inputs_digest", "implementation_digest", "configuration_digest", "output_contract_digest"}:
        raise CellError("trial work description fields differ")
    if work["kind"] not in ("candidate", "search", "evaluation"):
        raise CellError("unsupported bounded learning-trial purpose")
    for name, value in work.items():
        if name != "kind":
            _hex(value)
    allowance = owner._trial_envelope
    if profile not in allowance["profiles"]:
        raise CellError("trial profile is outside the immutable allowlist")
    maximum = counts(maximum, allowance["meters"], positive=True)
    if sum(maximum.values()) > allowance["max_invocations_per_trial"]:
        raise CellError("trial invocation trace exceeds its fixed bounded capacity")
    bindings, caps = component_bindings(owner, components)
    if any(allowance["semantic_caps"].get(name) != cap for name, cap in caps.items()):
        raise CellError("actual SemanticBudget differs from the admitted immutable caps")
    fields = {"batch_items": "max_items", "feature_items": "max_total_items", "train_steps": "max_train_steps",
              "input_bytes_per_batch": "max_input_bytes", "estimated_array_bytes": "max_working_bytes"}
    if type(learning) is not dict or set(learning) != set(bindings):
        raise CellError("every admitted component needs its complete learning declaration")
    for name, values in learning.items():
        if type(values) is not dict or set(values) != set(fields):
            raise CellError("learning declaration fields differ")
        for key, cap in fields.items():
            if type(values[key]) is not int or not 0 <= values[key] <= caps[name][cap]:
                raise CellError("trial exceeds the actual admitted SemanticBudget: " + key)
        if not 1 <= values["batch_items"] <= values["feature_items"]:
            raise CellError("trial must declare its bounded feature exposure")
        if values["train_steps"] and not owner.population_plan.spec(components[name][0]).plastic:
            raise CellError("trial cannot add learning to a frozen Cell")
    reserved_steps = training_costs(allowance, maximum)
    if any(amount > learning.get(name, {}).get("train_steps", 0) for name, amount in reserved_steps.items()):
        raise CellError("meter reservation exceeds the declared admitted training steps")
    semantic_work = {"work": work, "source_artifacts": {name: digest(binding["identity"]) for name, binding in bindings.items()}}
    record = {"schema": "hepta.learning-trial-request.v1", "trial_id": trial_id, "work_digest": digest(semantic_work),
        "work": work, "source": source, "maximum": maximum, "profile_digest": profile,
        "components": bindings, "learning": learning, "training_steps_reserved": reserved_steps,
        "allowance_digest": digest(allowance)}
    return record, digest(record)


class TrialMeter:
    """Trusted-host instrument: counts dispatches, including calls that raise."""

    def __init__(self, catalog, maximum):
        self.catalog = json.loads(_bounded_json(catalog))
        self.maximum = counts(maximum, self.catalog)
        self.issued = dict.fromkeys(self.maximum, 0)
        self.returned_successfully = dict.fromkeys(self.maximum, 0)
        self.sequence = bytearray()

    def sequence_record(self):
        return {"sequence_b64": base64.b64encode(self.sequence).decode(),
                "sequence_sha256": hashlib.sha256(self.sequence).hexdigest()}

    def invoke(self, name, identity_digest, dimensions, implementation, *args, **kwargs):
        meter = self.catalog.get(name)
        if meter is None or meter["identity_digest"] != identity_digest or meter["dimensions"] != dimensions:
            raise CellError("invocation artifact or dimensions differ from the admitted meter")
        if self.issued[name] >= self.maximum[name]:
            raise CellError("declared maximum reached before dispatch")
        code = 3 * sorted(self.catalog).index(name)
        self.sequence.append(code)
        self.issued[name] += 1
        try:
            result = implementation(*args, **kwargs)
        except Exception:
            self.sequence.append(code + 2)
            raise
        self.sequence.append(code + 1)
        self.returned_successfully[name] += 1
        return result


def validate_outcome(value, request_digest, maximum, meters):
    value = json.loads(_bounded_json(value))
    if type(value) is not dict or set(value) != {"request_digest", "status", "issued", "returned_successfully", "result", "error", "wall_ns", "process_cpu_ns", "sequence_b64", "sequence_sha256"}:
        raise CellError("trial outcome fields differ")
    if value["request_digest"] != request_digest or value["status"] not in ("completed", "failed"):
        raise CellError("readback does not establish this trial's terminal outcome")
    for key in ("issued", "returned_successfully"):
        value[key] = counts(value[key], meters)
    if any(value["returned_successfully"][name] > value["issued"][name] or value["issued"][name] > maximum[name] for name in maximum):
        raise CellError("measured invocation counts exceed their reservation")
    try:
        sequence = base64.b64decode(value["sequence_b64"], validate=True)
    except (TypeError, ValueError) as error:
        raise CellError("invalid invocation sequence encoding") from error
    if len(sequence) % 2 or len(sequence) > 2 * sum(maximum.values()) or hashlib.sha256(sequence).hexdigest() != value["sequence_sha256"]:
        raise CellError("terminal outcome lacks a complete bounded invocation sequence")
    issued, returned = dict.fromkeys(maximum, 0), dict.fromkeys(maximum, 0)
    names = sorted(meters)
    for start, end in zip(sequence[::2], sequence[1::2]):
        if start % 3 or start // 3 >= len(names) or end not in (start + 1, start + 2):
            raise CellError("issued invocation lacks its matching return or raised event")
        name = names[start // 3]
        issued[name] += 1
        returned[name] += int(end == start + 1)
    if issued != value["issued"] or returned != value["returned_successfully"]:
        raise CellError("measured counts do not match the continuous invocation sequence")
    for key in ("wall_ns", "process_cpu_ns"):
        if type(value[key]) is not int or not 0 <= value[key] <= 10**18:
            raise CellError("trial timing must be bounded measured nanoseconds")
    if (value["status"] == "completed") != (value["error"] is None):
        raise CellError("terminal status and failure evidence differ")
    return value
