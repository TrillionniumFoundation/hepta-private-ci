"""Identity-pinned imports of persisted finite policy weights.

Only alpha-table recompilation equality is replaced. Physical/state tensors,
integer topology, rational costs, source-bound artifact identity, and malformed
input checks remain exact. The independent oracle uses rational arithmetic.
"""

from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from types import MappingProxyType

import numpy as np

from ...dynamics import core as dynamics
from .... import finite_control as fc
from ..budget import budget_policies as bp

SCHEMA = "hepta.hcsn.portable-alpha-import.v1"
ABSOLUTE_COEFFICIENT_ERROR = Fraction(1, 2**40)
MAX_PAYLOAD_BYTES = 786432


def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def _identity(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("a pinned published SHA256 identity is required")
    return value


def _ratio(value):
    return dict(numerator=str(value.numerator),denominator=str(value.denominator))


def _frozen(value,dtype):
    a=np.array(value,dtype=dtype,copy=True)
    return np.frombuffer(a.tobytes(),dtype=a.dtype).reshape(a.shape)


def _read_array(value,reference,require_exact):
    if type(value) is not dict or set(value) != {"dtype","shape","values"}:
        raise ValueError("invalid persisted tensor envelope")
    if (value["dtype"] != reference.dtype.str or type(value["shape"]) is not list
            or any(type(x) is not int for x in value["shape"])
            or value["shape"] != list(reference.shape) or type(value["values"]) is not list
            or len(value["values"]) != reference.size):
        raise ValueError("persisted tensor layout mismatch")
    allowed=(int,float) if reference.dtype.kind == "f" else (int,)
    if any(type(x) not in allowed or not math.isfinite(x) for x in value["values"]):
        raise ValueError("invalid persisted scalar")
    a=_frozen(value["values"],reference.dtype).reshape(reference.shape)
    if require_exact and fc.tensor_digest(a) != fc.tensor_digest(reference):
        raise ValueError("declared non-alpha tensor differs exactly")
    if not np.isfinite(a).all() or np.any(np.abs(a.astype(np.float64)) > 1e7):
        raise ValueError("persisted tensor exceeds finite bounds")
    return a


def _check_alphas(tensors,levels,has_stop):
    """Compare every coefficient with the exact mathematical declared recurrence."""
    if len(levels) != 4:
        raise ValueError("portable operator has exactly levels zero through three")
    def rational(array):
        return [[Fraction.from_float(float(v)) for v in row] for row in array]
    reward=rational(tensors["reward"])
    emission=rational(tensors["emission"])
    transition=[rational(a) for a in tensors["transition"]]
    discount=[Fraction.from_float(float(v)) for v in tensors["discount"]]
    previous=None
    maximum_error=Fraction(0)
    checked=0
    for h,(alpha,actions,children) in enumerate(levels):
        expected=[]
        for row,(action,pair) in enumerate(zip(actions,children)):
            if h == 0 or (has_stop and int(action) == 2):
                targets=(Fraction(0),Fraction(0))
            else:
                a=int(action)
                if a not in (0,1):
                    raise ValueError("invalid finite root action")
                if any(int(i) < 0 or int(i) >= len(previous) for i in pair):
                    raise ValueError("invalid policy child index")
                targets=[]
                for state in (0,1):
                    future=sum(transition[a][state][next_state]*emission[next_state][observation]
                               *previous[int(pair[observation])][next_state]
                               for next_state in (0,1) for observation in (0,1))
                    targets.append(reward[a][state]+discount[a]*future)
            for state in (0,1):
                error=abs(Fraction.from_float(float(alpha[row,state]))-targets[state])
                if error > ABSOLUTE_COEFFICIENT_ERROR:
                    raise ValueError("alpha coefficient exceeds the declared exact-oracle error budget")
                maximum_error=max(maximum_error,error)
                checked+=1
            expected.append(targets)
        previous=expected
    return dict(schema=SCHEMA,oracle="exact Fraction recurrence over stored binary64 law tensors",
                coefficient_comparisons=checked,maximum_absolute_error=float(maximum_error),
                maximum_absolute_error_exact=_ratio(maximum_error),
                coefficient_error_bound_exact=_ratio(ABSOLUTE_COEFFICIENT_ERROR),
                exact_belief_value_error_bound_exact=_ratio(ABSOLUTE_COEFFICIENT_ERROR),
                exact_argmax_policy_regret_bound_exact=_ratio(2*ABSOLUTE_COEFFICIENT_ERROR),
                budget_costs_relaxed=False,physical_tensors_relaxed=False,
                authentication=False,
                inference_scope="coefficient error bound; runtime dot-product and posterior rounding are separate")


def restore_skill(payload, *, expected_identity):
    """Restore an identity-pinned v1 skill while consuming its actual alpha bytes."""
    expected_identity=_identity(expected_identity)
    keys={"spec","generation_id","model_digest","protected_digest","tables",
          "event_weights","prediction_weights"}
    if type(payload) is not dict or set(payload) != keys or len(_canonical(payload)) > MAX_PAYLOAD_BYTES:
        raise ValueError("invalid bounded persisted skill")
    if payload["model_digest"] != expected_identity:
        raise ValueError("artifact differs from its expected published identity")
    baseline=dynamics.compile_skill(payload["spec"],3,payload["generation_id"])
    templates=fc.numeric_tables(baseline.generation)
    if type(payload["tables"]) is not dict or set(payload["tables"]) != set(templates):
        raise ValueError("persisted table inventory mismatch")
    arrays={k:_read_array(payload["tables"][k],v,not k.startswith("alpha_"))
            for k,v in templates.items()}
    tensors=MappingProxyType({k:arrays[k] for k in baseline.generation.tensors})
    levels=tuple((arrays[f"alpha_{h}"],arrays[f"action_{h}"],arrays[f"children_{h}"])
                 for h in range(4))
    validation_report=_check_alphas(tensors,levels,False)
    generation=fc.Generation(payload["generation_id"],None,None,3,tensors,levels)
    # _assemble hashes these loaded alpha arrays; it does not recompile them.
    assembled=dynamics._assemble(generation)
    if assembled.model_digest != expected_identity or assembled.protected_digest != payload["protected_digest"]:
        raise ValueError("persisted source-bound model identity mismatch")
    if assembled.protected_digest != baseline.protected_digest:
        raise ValueError("protected physical tensors changed")
    events=_read_array(payload["event_weights"],assembled.event_weights,True)
    predictions=_read_array(payload["prediction_weights"],assembled.prediction_weights,True)
    result=dynamics.Skill(generation,events,predictions,assembled.model_digest,assembled.protected_digest)
    validation_report.update(artifact_identity=expected_identity,identity_preserved=True,
                       local_recompiled_identity=baseline.model_digest,
                       local_recompiled_bytes_equal=baseline.model_digest == expected_identity)
    return result,validation_report


def _budget_array(value,reference):
    if type(value) is not list:
        raise ValueError("budget arrays must be JSON lists")
    raw=np.asarray(value,dtype=object)
    if raw.shape != reference.shape:
        raise ValueError("budget tensor shape mismatch")
    return _read_array(dict(dtype=reference.dtype.str,shape=list(reference.shape),values=list(raw.flat)),
                       reference,reference.dtype.kind != "f")


def restore_budget(snapshot, generation, *, expected_identity):
    """Restore actual budget alpha coefficients; structural feasibility remains exact."""
    expected_identity=_identity(expected_identity)
    keys={"schema","model_identity","protected_identity","generation_id","horizon","tensors","levels"}
    if type(snapshot) is not dict or set(snapshot) != keys or len(_canonical(snapshot)) > MAX_PAYLOAD_BYTES:
        raise ValueError("invalid bounded budget snapshot")
    reference=bp.compile_budget_policies(generation)
    if type(snapshot["horizon"]) is not int or snapshot["horizon"] != 3:
        raise ValueError("portable budget artifact requires full H3 weights")
    expected_metadata=reference.snapshot()
    for key in ("schema","protected_identity","generation_id","horizon","tensors"):
        if _canonical(snapshot[key]) != _canonical(expected_metadata[key]):
            raise ValueError("budget declaration differs exactly: "+key)
    if snapshot["model_identity"] != expected_identity:
        raise ValueError("budget artifact differs from its expected published identity")
    raw_levels=snapshot["levels"]
    if type(raw_levels) is not list or len(raw_levels) != 4:
        raise ValueError("invalid budget level inventory")
    levels=[]
    for value,template in zip(raw_levels,reference.levels):
        if type(value) is not dict or set(value) != {"alpha","actions","children","costs"}:
            raise ValueError("invalid budget level fields")
        alpha=_budget_array(value["alpha"],template.alpha)
        actions=_budget_array(value["actions"],template.actions)
        children=_budget_array(value["children"],template.children)
        if _canonical(value["costs"]) != _canonical([bp.rational_payload(c) for c in template.costs]):
            raise ValueError("exact worst-branch costs differ")
        levels.append(bp.Level(alpha,actions,children,template.costs))
    validation_report=_check_alphas(reference.tensors,[(x.alpha,x.actions,x.children) for x in levels],True)
    declaration=dict(schema=bp.SCHEMA,horizon=3,source=hashlib.sha256(Path(bp.__file__).read_bytes()).hexdigest(),
        tensors={k:bp._digest(a) for k,a in sorted(reference.tensors.items())},
        weights=[dict(alpha=bp._digest(x.alpha),actions=bp._digest(x.actions),children=bp._digest(x.children),
                      costs=[bp.rational_payload(c) for c in x.costs]) for x in levels])
    actual_identity=hashlib.sha256(_canonical(declaration)).hexdigest()
    if actual_identity != expected_identity:
        raise ValueError("persisted budget coefficient identity mismatch")
    result=bp.BudgetPolicies(reference.generation_id,3,reference.tensors,tuple(levels),
                             expected_identity,reference.protected_identity)
    validation_report.update(artifact_identity=expected_identity,identity_preserved=True,
        local_recompiled_identity=reference.model_identity,
        local_recompiled_bytes_equal=reference.model_identity == expected_identity,
        exact_cost_policy_count=sum(len(x.costs) for x in levels))
    return result,validation_report
