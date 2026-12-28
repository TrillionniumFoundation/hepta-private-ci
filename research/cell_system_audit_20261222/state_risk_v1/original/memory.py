"""Two independent protected registers and the equal-slot raw history baseline.

Reference only; actual native calls=0. Audit IDs never affect actions/state.
"""
import numpy as np
HOLD, WRITE, RESET = 0, 1, 2
def _checked(actions,payload,ndim):
    a=np.asarray(actions); p=np.asarray(payload)
    if a.dtype.kind not in "iu" or p.dtype.kind not in "iu":
        raise ValueError("actions/payload require integer arrays before conversion")
    if a.ndim!=ndim or a.shape!=p.shape or not 1<=a.shape[0]<=64:
        raise ValueError("invalid action/payload shape")
    if ndim==2 and not 1<=a.shape[1]<=512:
        raise ValueError("event length must be 1..512")
    if not np.isin(a,[0,1,2]).all() or np.any(p < -2048) or np.any(p > 2048):
        raise ValueError("action/payload outside frozen domain")
    return a,p

COUNTER_NAMES=("update_calls","selected_hold","selected_write","selected_reset",
 "first_write_accepts","first_write_occupied_skips","first_value_assignments",
 "latest_value_assignments","first_flag_assignments","latest_flag_assignments",
 "latest_reset_microcommands","pair_reset_microcommands","audit_id_assignments",
 "trace_value_reads","trace_flag_reads")
def new_pair(batch):
    return {"value":np.zeros((batch,2),dtype=np.int32),
            "valid":np.zeros((batch,2),dtype=np.bool_)}
def update_pair(state,selected_action,payload_code):
    """Only selected action + payload. No event truth, time, or memory target."""
    a,p=_checked(selected_action,payload_code,1)
    w,r=a==WRITE,a==RESET
    first=w & ~state["valid"][:,0]
    state["value"][r,:]=0; state["valid"][r,:]=False
    state["value"][first,0]=p[first]; state["valid"][first,0]=True
    state["value"][w,1]=0; state["valid"][w,1]=False  # latest RESET
    state["value"][w,1]=p[w]; state["valid"][w,1]=True  # latest WRITE
    return first,w,r
def trace_pair(actions,payload_code):
    actions,payload_code=_checked(actions,payload_code,2)
    actions=actions.astype(np.uint8)
    payload_code=payload_code.astype(np.int16)
    b,n=actions.shape
    state=new_pair(b)
    value=np.zeros((b,n,2),dtype=np.int16)
    valid=np.zeros((b,n,2),dtype=np.bool_)
    ids=np.full((b,n,2),-1,dtype=np.int16)
    audit=np.full((b,2),-1,dtype=np.int32)
    counters=np.zeros((b,n,len(COUNTER_NAMES)),dtype=np.int32)
    running=np.zeros((b,len(COUNTER_NAMES)),dtype=np.int32)
    for t in range(n):
        a=actions[:,t]
        first,w,r=update_pair(state,a,payload_code[:,t])
        audit[r,:]=-1; audit[first,0]=t; audit[w,1]=t
        wi=w.astype(np.int32); ri=r.astype(np.int32); fi=first.astype(np.int32)
        delta=np.column_stack((np.ones(b,dtype=np.int32),a==HOLD,w,r,
            first,w & ~first,fi+ri,2*wi+ri,fi+ri,2*wi+ri,w,2*ri,
            fi+wi+2*ri,np.full(b,2),np.full(b,2))).astype(np.int32)
        running+=delta
        value[:,t]=state["value"]; valid[:,t]=state["valid"]
        ids[:,t]=audit; counters[:,t]=running
    return {"value":value,"valid":valid,"provenance":ids,"counters":counters,
        "policy_state_array_bytes_per_episode":10,
        "audit_state_array_bytes_per_episode":8,
        "initial_value_assignments_per_episode":2,
        "initial_flag_assignments_per_episode":2,
        "initial_audit_id_assignments_per_episode":2,
        "actual_batched_transition_python_calls":n,
        "logical_event_updates":b*n,
        "projected_online_policy_state_array_bytes_per_episode":10}
def trace_history2(payload_code):
    """Fixed update every event: older=previous payload; latest=current payload.

    Four observations are available but ignored. No privileged cue/reset. The
    actual vectorized trace cost and projected online shift work are separated.
    """
    raw=np.asarray(payload_code)
    _,raw=_checked(np.zeros(raw.shape,dtype=np.uint8),raw,2)
    p=raw.astype(np.int16); b,n=p.shape
    value=np.zeros((b,n,2),dtype=np.int16); valid=np.ones((b,n,2),dtype=np.bool_)
    ids=np.full((b,n,2),-1,dtype=np.int16)
    value[:,:,1]=p; value[:,1:,0]=p[:,:-1]; valid[:,0,0]=False
    ids[:,:,1]=np.arange(n,dtype=np.int16)
    ids[:,1:,0]=np.arange(n-1,dtype=np.int16)
    counters=np.zeros((b,n,len(COUNTER_NAMES)),dtype=np.int32)
    steps=np.arange(1,n+1,dtype=np.int32)[None,:]
    for name in ("update_calls","first_value_assignments","latest_value_assignments",
                 "first_flag_assignments","latest_flag_assignments"):
        counters[:,:,COUNTER_NAMES.index(name)]=steps
    for name in ("audit_id_assignments","trace_value_reads","trace_flag_reads"):
        counters[:,:,COUNTER_NAMES.index(name)]=2*steps
    return {"value":value,"valid":valid,"provenance":ids,"counters":counters,
        "policy_state_array_bytes_per_episode":0,
        "audit_state_array_bytes_per_episode":0,
        "projected_online_policy_state_array_bytes_per_episode":10,
        "projected_audit_state_array_bytes_per_episode":8,
        "initial_value_assignments_per_episode":2,
        "initial_flag_assignments_per_episode":2,
        "initial_audit_id_assignments_per_episode":2,
        "actual_batched_transition_python_calls":0,
        "logical_event_updates":b*n,
        "history_cursor_bytes":0,"execution":"vectorized trace; online shift cost projected"}
