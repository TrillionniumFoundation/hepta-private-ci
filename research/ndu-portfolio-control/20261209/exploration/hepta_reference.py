"""Export the three-step minimax sampling law in the existing Hepta policy ABI.
This is an exploration reference, not a trained generation policy or a new NDU prior.
"""
from fractions import Fraction as F
from history_only_controller_v1.policy import (
    ACTIONS, CONTENT_ACTIONS, HORIZON, POLICY_DENOMINATOR, POLICY_BITS,
    FrozenHistoryPolicy, all_histories,
)


def integer_level(child_bound):
    D=POLICY_DENOMINATOR
    assert len(CONTENT_ACTIONS)==5 and HORIZON==3 and POLICY_BITS==48
    x=child_bound*D/(1+5*child_bound)
    candidates={max(1,min((D-1)//5,t)) for t in (x.__floor__(),x.__ceil__())}
    def bound(t):return max(F(D,D-5*t),child_bound*D/t)
    count=min(candidates,key=lambda t:(bound(t),t))
    return {**{a:count for a in CONTENT_ACTIONS},"stop":D-5*count},bound(count)


def build_for_public_input(public_tensor_sha256):
    if not __debug__:raise RuntimeError("use checked policy ABI")
    D=POLICY_DENOMINATOR
    levels={0:({"stop":D},F(1))}
    for d in range(1,HORIZON+1):levels[d]=integer_level(levels[d-1][1])
    rows={}
    for h in all_histories():
        legal=h.legal_actions();d=HORIZON-len(h.word)
        assert tuple(legal)==(ACTIONS if d else ("stop",)) and set(legal)==set(levels[d][0])
        rows[h.key]={"actions":list(legal),"numerators":[levels[d][0][a] for a in legal]}
    payload={"schema":"hepta.general-history-law.integer-policy.v1","bits":POLICY_BITS,"denominator":str(D),"rows":rows}
    provenance={"role":"exploration-only","theorem":"hepta.minimax-trajectory-exploration.v1",
                "objective_kl_prior_changed":False,"terminal_density_bound_exact":str(levels[HORIZON][1])}
    policy=FrozenHistoryPolicy.from_solver_table(public_tensor_sha256,payload,provenance)
    if policy.solver_table()!=payload:raise AssertionError("lossless round-trip failed")
    return policy
