"""Fixed target-free qualifications, callable only by a separately admitted outer.

No __main__, normal launch, source import side-effect run, target/codec or optimizer.
These probes do NOT claim to supply the four actual task-quality derivatives.
"""
from fractions import Fraction
import hashlib
import numpy as np
from natural400_common import owned
from multi_contract import COLUMNS, SHAPES, STATE_SHAPES, MODES, keep, call
from gain_columns import JointFiveColumns
import full_live_columns
import parameter_columns

ATOL, RTOL = 2.0**-30, 2.0**-20


def _sha(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _zeros():
    return tuple(np.zeros(s, dtype="<f8") for s in SHAPES)


def joint_linear_columns(primitive, tape, *, retain):
    """One positive-gain real forward; 5 PBs, no FD, no new candidate forward."""
    seeds = {}
    components = []
    for m in range(4):
        out, raw = list(_zeros()), list(_zeros())
        out[m].fill(1.0/out[m].size)
        raw[m].fill(1.0/(8.0*raw[m].size))
        state = {k: np.zeros(s, dtype="<f8") for k, s in zip(MODES, STATE_SHAPES)}
        state["boundary"].fill((m+1)/256.0)
        components.append({"forward_identity": tape["identity"],
            "definition_identity": _sha("diagnostic linear raw/output/state probe "+str(m)),
            "output": tuple(owned(v) for v in out), "raw": tuple(owned(v) for v in raw),
            "state": {k: owned(v) for k, v in state.items()}})
    summed = {"forward_identity": tape["identity"],
        "definition_identity": _sha("diagnostic J is the sum of four linear probes"),
        "output": tuple(owned(sum(v["output"][m] for v in components)) for m in range(4)),
        "raw": tuple(owned(sum(v["raw"][m] for v in components)) for m in range(4)),
        "state": {k: owned(sum(v["state"][k] for v in components)) for k in MODES}}
    seeds["J"] = summed
    for name, value in zip(COLUMNS[1:], components):
        seeds[name] = value
    keep(retain, "qualification.joint.fixed_seed_matrix", seeds)
    batch = JointFiveColumns(primitive, tape, retain=retain).pullback(seeds)
    outputs = [x["returned"] for x in batch["columns"]]
    checks = []
    for role in ("gain", "parent_raw", "parent_output", "parent_physical", "parameters", "duration"):
        _linearity(outputs[0][role], [v[role] for v in outputs[1:]], role, checks)
    keep(retain, "qualification.joint.all_linearity_comparisons_before_check", tuple(checks))
    if not all(x["passed"] for x in checks):
        raise ArithmeticError("Fixed same-forward five-column linearity tolerance failed")
    return {"kind": "target_free_boundary_probe_only", "batch": batch, "checks": tuple(checks),
            "hard_quality_or_J_training_gradient_qualified": False}


def _linearity(a, four, path, checks):
    if type(a) is dict:
        for k in a:
            _linearity(a[k], [v[k] for v in four], path+"."+k, checks)
    elif type(a) is tuple:
        for i in range(len(a)):
            _linearity(a[i], [v[i] for v in four], path+"."+str(i), checks)
    else:
        values = np.asarray(a, dtype="<f8")
        total = sum(np.asarray(v, dtype="<f8") for v in four)
        error = float(np.max(np.abs(values-total), initial=0.0))
        scale = float(max(np.max(np.abs(values), initial=0.0),
                          np.max(np.abs(total), initial=0.0)))
        checks.append({"path": path, "actual": owned(values), "sum_four": owned(total),
                       "max_error": error, "scale": scale,
                       "atol": ATOL, "rtol": RTOL, "passed": error <= ATOL+RTOL*scale})


QUALITY_DEFINITIONS = tuple(_sha("diagnostic affine quality, fixed m="+str(m)) for m in range(4))
J_DEFINITION = _sha("diagnostic J scalar mean of four fixed affine output qualities")


def _affine(frame):
    values, gradients = [], []
    for m, a in enumerate(frame.output.rows):
        scale = 256.0 if m == 0 else 1.0
        if np.any(np.abs(a) > scale):
            raise ValueError("Predeclared target-free affine probe box, no clipping")
        value = .5 + float(np.sum(a))/(2.0*scale*a.size)
        grad = list(_zeros()); grad[m].fill(1.0/(2.0*scale*a.size))
        values.append(Fraction.from_float(value))
        gradients.append(tuple(owned(v) for v in grad))
    return tuple(values), tuple(gradients)


def diagnostic_quality_provider(row, key, frame):
    values, gradients = _affine(frame)
    return {"output_identity": frame.output.identity,
        "definition_identities": QUALITY_DEFINITIONS,
        "value_source_identity": _sha("new explicit diagnostic on "+frame.output.identity),
        "kinds": ("declared_smooth_quality",)*4, "values": values,
        "output_gradients": gradients, "hard_gradient": False}


def diagnostic_terminal_provider(row, key, frame):
    values, gradients = _affine(frame)
    return {"kind": "declared_smooth_terminal", "output_identity": frame.output.identity,
        "terminal_definition_identity": J_DEFINITION, "hard_gradient": False,
        "value": sum(values, Fraction(0))/4,
        "output_gradient": tuple(owned(sum(g[m] for g in gradients)/4) for m in range(4))}


def full_n2_once(base, owner, control, rows, fees, adapter, *, retain):
    """Exactly one 8-LINEARIZE/8-VJP N2 objective and all five graph PB columns."""
    keep(retain, "qualification.N2.definition_before_any_objective", {
        "J_definition": J_DEFINITION, "quality_definitions": QUALITY_DEFINITIONS,
        "input_rows": tuple(row["identity"] for row in rows),
        "no_new_target_reads": True, "affine_probe_not_real_task_quality": True,
        "no_optimizer_or_FD": True})
    result = full_live_columns.forward_and_columns(base, owner, rows, fees, adapter,
        diagnostic_terminal_provider, diagnostic_quality_provider,
        terminal_definition_identity=J_DEFINITION,
        quality_definitions=QUALITY_DEFINITIONS, retain=retain)
    matrix = parameter_columns.new11_columns(result, owner, control, retain=retain)
    keep(retain, "qualification.N2.complete_before_check", {"result": result, "matrix": matrix})
    if result["new_native_VJP_calls"] != 8 or matrix["shape"] != (16255,5):
        raise ValueError("Fixed full N2 qualification matrix")
    return {"probe_only": True, "result": result, "matrix": matrix,
            "numerical_gradient_correctness_not_proved_by_finite_arrays": True}


def joint_n2_once(pairs, *, retain):
    """Fixed two real contexts, same owner/base, two different actual packets."""
    if type(pairs) is not tuple or len(pairs) != 2:
        raise ValueError("Exactly the two declared development contexts")
    if any(type(p) is not tuple or len(p) != 2 for p in pairs):
        raise ValueError("Two explicit (primitive, actual_tape) pairs")
    if (pairs[0][0].packet.identity == pairs[1][0].packet.identity
            or pairs[0][1]["owner_identity"] != pairs[1][1]["owner_identity"]
            or pairs[0][1]["base_identity"] != pairs[1][1]["base_identity"]):
        raise ValueError("Distinct contexts and one shared owner/base")
    results = []
    for i, (primitive, tape) in enumerate(pairs):
        def scoped(label, value, row=i):
            return retain("qualification.row%d." % row + label, value)
        returned = joint_linear_columns(primitive, tape, retain=scoped)
        receipt = keep(retain, "qualification.joint_row%d.complete" % i, returned)
        results.append({"row": i, "forward_identity": tape["identity"],
                        "returned": returned, "receipt": receipt})
    result = {"rows": tuple(results), "new_candidate_forwards_in_this_entry": 0,
              "actual_prior_fresh_contexts_required": 2,
              "actual_prior_candidate_forwards_required": 8,
              "candidate_vjp": 40, "readout_vjp": 10, "FD": 0}
    keep(retain, "qualification.joint_N2.complete", result)
    return result
