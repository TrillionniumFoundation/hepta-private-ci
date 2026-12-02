"""Build and exactly audit the single declared action-map linear program."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
import inputs as inp
import plan_math as pm


def save_arrays(path, **arrays):
    with Path(path).open("xb") as handle:
        np.savez_compressed(handle, **arrays)
        handle.flush()
        os.fsync(handle.fileno())


def representation_diagnostic(data, out, check):
    hidden, legal, targets = data["hidden"], data["legal"], data["targets"]
    groups = {}
    conflicts = []
    duplicate_rows = conflicting_rows = conflicting_groups = 0
    for i in range(len(hidden)):
        if i % 1024 == 0:
            check()
        key = hidden[i,:48].tobytes() + np.packbits(legal[i], bitorder="little").tobytes()
        if key not in groups:
            groups[key] = [i, {int(targets[i])}, 1]
        else:
            first, actions, count = groups[key]
            duplicate_rows += 1
            if int(targets[i]) not in actions and len(conflicts) < 8:
                assert data["scores"][i,1:4].tobytes() == data["scores"][first,1:4].tobytes()
                conflicts.append({"first":data["keys"][first],"second":data["keys"][i],
                    "first_target":int(targets[first]),"second_target":int(targets[i]),
                    "hidden48_and_mask_sha256":hashlib.sha256(key).hexdigest(),
                    "exact_hidden_words_and_legal_mask_equal":True,"fixed_Q_words_equal":True})
            actions.add(int(targets[i]))
            groups[key][2] = count + 1
    for _, actions, count in groups.values():
        if len(actions) > 1:
            conflicting_groups += 1
            conflicting_rows += count
    saturation = [{"column":j,"minus_one":int(np.count_nonzero(hidden[:,j] == -1)),
        "plus_one":int(np.count_nonzero(hidden[:,j] == 1)),"minimum":float(hidden[:,j].min()),
        "maximum":float(hidden[:,j].max()),"distinct_F64_words":len(np.unique(hidden[:,j].view("<u8")))}
        for j in range(48)]
    result = {"states":len(hidden),"unique_exact_hidden48_mask_groups":len(groups),
        "duplicate_rows":duplicate_rows,"conflicting_target_groups":conflicting_groups,
        "rows_in_conflicting_groups":conflicting_rows,"witnesses":conflicts,"hidden_saturation":saturation,
        "scope":"Exact conflicts exclude this complete predetermined target map with fixed H and legal masks; no claim that every improving policy or arbitrary original4324 edit is impossible.",
        "new_model_calls":0,"solver_calls":0}
    inp.write_json(out / "REPRESENTATION_DIAGNOSTIC.private.json",result)
    return {k:v for k,v in result.items() if k not in ("witnesses","hidden_saturation")}


def construct(data, original_belief, out, check):
    n = len(data["hidden"])
    max_rows = 2*n + 98
    max_coefficients = 2*n*49 + 196
    coefficients = np.empty(max_coefficients,dtype="<f8")
    columns = np.empty(max_coefficients,dtype="<i4")
    pointers = np.empty(max_rows+1,dtype="<i4")
    rhs = np.empty(max_rows,dtype="<f8")
    state = np.empty(max_rows,dtype="<i4")
    kind = np.empty(max_rows,dtype="u1")
    sign = np.empty(max_rows,dtype="i1")
    threshold_index = np.full(max_rows,-1,dtype="<i4")
    thresholds, cache = [], {}
    r = position = 0
    unrestricted = continuation = terminal = empty_inner = 0
    indices = np.arange(49,dtype="<i4")
    for i in range(n):
        if i % 512 == 0:
            check()
        old, target = int(data["old_actions"][i]), int(data["targets"][i])
        if old in (1,2,3):
            assert target == old
            continuation += 1
            q = float(data["scores"][i,old])
            assert q > 0
            if q >= 1:
                unrestricted += 1
                continue
            signs = (1,-1)
            is_terminal = False
        else:
            assert old in (4,5) and target in (4,5)
            terminal += 1
            q = max([0.0]+[float(data["scores"][i,a]) for a in (1,2,3) if data["legal"][i,a]])
            assert 0 <= q < 1
            signs = (-1 if target == 5 else 1,)
            is_terminal = True
        key = (pm.words([q]),is_terminal)
        if key not in cache:
            bound,(lo,hi) = pm.inner_rhs(q,is_terminal)
            cache[key] = (bound,len(thresholds))
            thresholds.append({"q_word":key[0],"terminal":is_terminal,"lower_grid_integer":str(lo),
                "upper_grid_integer":str(hi),"inward_rhs_word":pm.words([bound])})
        bound, ti = cache[key]
        empty_inner += int(not is_terminal and bound < 0)
        for direction in signs:
            pointers[r] = position
            coefficients[position:position+49] = direction * data["hidden"][i]
            columns[position:position+49] = indices
            rhs[r] = bound
            state[r],kind[r],sign[r],threshold_index[r] = i,int(is_terminal),direction,ti
            position += 49
            r += 1
    action_rows = r
    for j, value in enumerate(original_belief):
        for direction in (1,-1):
            pointers[r] = position
            coefficients[position:position+2] = (direction,-1)
            columns[position:position+2] = (j,49+j)
            rhs[r] = direction*value
            state[r],kind[r],sign[r] = j,2,direction
            position += 2
            r += 1
    pointers[r] = position
    matrix = csr_matrix((coefficients[:position],columns[:position],pointers[:r+1]),shape=(r,98),copy=False)
    rhs,state,kind,sign,threshold_index = (x[:r] for x in (rhs,state,kind,sign,threshold_index))
    lower = np.r_[np.full(49,-8.0),np.zeros(49)].astype("<f8")
    upper = np.r_[np.full(49,8.0),np.full(49,np.inf)].astype("<f8")
    objective = np.r_[np.zeros(49),np.ones(49)].astype("<f8")
    assert r <= 118610 and position <= 5816836
    save_arrays(out / "LP_SUPPLIED.private.npz",coefficients=matrix.data,columns=matrix.indices,
        pointers=matrix.indptr,rhs=rhs,lower=lower,upper=upper,objective=objective,
        state_index=state,row_kind=kind,row_sign=sign,threshold_index=threshold_index,
        original_belief=original_belief)
    inp.write_json(out / "THRESHOLD_ENCLOSURES.private.json",{"grid_bits":pm.BITS,"terms":pm.TERMS,
        "affine_error_exact":str(pm.ERROR_EXACT),"affine_error_upward_word":pm.words([pm.ERROR_UPPER]),
        "margin_exact":str(pm.MARGIN),"thresholds":thresholds})
    summary = {"states":n,"variables":98,"parameter_variables":49,"epigraph_variables":49,
        "rows":r,"action_rows":action_rows,"stored_coefficients":position,
        "continuation_states":continuation,"terminal_states":terminal,"unrestricted_q_ge_one":unrestricted,
        "contracted_empty_continuation_intervals":empty_inner,"unique_thresholds":len(thresholds),
        "exact_supplied_word_archive":True,"new_model_calls":0}
    inp.write_json(out / "CONSTRUCTION.json",summary)
    return matrix,rhs,objective,list(zip(lower,upper)),state,kind,sign,summary


def exact_residuals(data, x, rhs, state, kind, sign, original_belief, out, check):
    weight_ratios = pm.ratios(x[:49])
    logits = []
    for i, hidden in enumerate(data["hidden"]):
        if i % 256 == 0:
            check()
        logits.append(pm.dyadic_dot(hidden,weight_ratios))
    lower, upper = np.empty(len(rhs)), np.empty(len(rhs))
    minimum = None
    violations = action_violations = 0
    witnesses = []
    digest = hashlib.sha256()
    for r in range(len(rhs)):
        if r % 512 == 0:
            check()
        index = int(state[r])
        if kind[r] == 2:
            lhs = int(sign[r])*F(float(x[index])) - F(float(x[49+index]))
        else:
            lhs = int(sign[r])*logits[index]
        residual = F(float(rhs[r]))-lhs
        digest.update((str(residual)+"\n").encode())
        lower[r],upper[r] = pm.directed(residual,False),pm.directed(residual,True)
        if minimum is None or residual < minimum:
            minimum = residual
        if residual < 0:
            violations += 1
            action_violations += int(kind[r] != 2)
            if len(witnesses) < 8:
                witnesses.append({"row":r,"kind":int(kind[r]),"state_or_parameter":index,
                    "residual_exact":str(residual)})
    bound_violations = sum(not(-8 <= F(float(v)) <= 8) for v in x[:49])
    epigraph_nonnegative = all(F(float(v)) >= 0 for v in x[49:])
    exact_l1 = sum((abs(F(float(a))-F(float(b))) for a,b in zip(x[:49],original_belief)),F(0))
    report = {"rows_exactly_audited":len(rhs),"action_row_violations":action_violations,
        "all_row_violations":violations,"coefficient_box_violations":bound_violations,
        "epigraph_nonnegative":epigraph_nonnegative,"minimum_exact_residual":str(minimum),
        "all_ordered_exact_residual_strings_sha256":digest.hexdigest(),"witnesses":witnesses,
        "exact_l1_displacement":str(exact_l1),"exact_inner_feasibility":violations == 0 and bound_violations == 0 and epigraph_nonnegative,
        "exact_optimality_certified":False,"native_action_gate_is_independent":True}
    save_arrays(out / "EXACT_RESIDUALS.private.npz",lower=lower,upper=upper)
    inp.write_json(out / "EXACT_RESIDUAL_AUDIT.private.json",report)
    return report
