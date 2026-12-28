"""Full-vocabulary dense-field observations; no single-column reconstruction."""
import numpy as np
from evidence import array_record, exact_words, panel_metrics, save_npz


def save_dense_observation(out, name, hidden, old, new, labels, original_writable,
                           field, info, byte_budget, extra=None):
    n = len(hidden)
    if (n < 1 or hidden.dtype != np.float32 or hidden.shape != (n,128)
            or old.dtype != np.float32 or new.dtype != np.float32
            or old.shape != (n,50304) or new.shape != old.shape
            or labels.dtype != np.int64 or labels.shape != (n,)
            or np.any(labels < 0) or np.any(labels >= 50304)
            or not all(np.isfinite(a).all() for a in (hidden,old,new))):
        raise ValueError("complete finite full-vocabulary observation required")
    if info["active"].shape != (n,33) or np.any(info["active"].sum(axis=1)>1):
        raise ValueError("frozen routing dimensions or disjointness differ")
    arrays={"hidden":hidden,"parent_logits":old,"candidate_logits":new,"labels":labels,
            "active":info["active"].astype(np.uint8),"gates":info["gates"],
            "gain":info["gain"],"distance2":info["distances2"]}
    if extra:
        if set(extra)&set(arrays):
            raise ValueError("extra evidence would replace a core array")
        arrays.update(extra)
    metrics=panel_metrics(old,new,labels)
    delta=new.astype(np.float64)-old.astype(np.float64)
    zero=~info["active"].any(axis=1)
    changed=np.any(old.view(np.uint32)!=new.view(np.uint32),axis=1)
    original_delta=delta[:,original_writable]
    metrics.update({
        "full_parent_logits":array_record(old),
        "evidence_scope":"all 50304 parent and candidate logits retained for every row",
        "active_rows":int(np.count_nonzero(~zero)),
        "active_cells":int(np.count_nonzero(info["active"])),
        "zero_gate_rows":int(np.count_nonzero(zero)),
        "zero_gate_bitwise_equal":exact_words(old[zero],new[zero]),
        "changed_rows":int(np.count_nonzero(changed)),
        "changed_inactive_rows":int(np.count_nonzero(changed&zero)),
        "risk_half_mean_squared_full_logits":float(np.sum(delta*delta)/(2*n)),
        "risk_half_mean_squared_original_28_columns":float(np.sum(original_delta*original_delta)/(2*n)),
        "row_effective_oscillation":(delta.max(axis=1)-delta.min(axis=1)).tolist(),
        "maximum_effective_oscillation":float(np.max(delta.max(axis=1)-delta.min(axis=1))),
        "minimum_distance2_over_radius2":float(np.min(info["distances2"]/field.radii2[None,:])),
        "arrays":save_npz(out,name+".npz",arrays,byte_budget)})
    return metrics
