"""Exact real-chart geometry for a later PRIVATE compact policy proposal.
No filesystem, cloud launch, model forward, solver or automatic adoption.
This module is not an executable experiment contract.
"""
from fractions import Fraction as F
import hashlib, math, struct
PARAMETERS=827123
CURRENT_SHA="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
ORIGIN_SHA="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
CORE_SHA="6ae7c4acf611cb07c0042fc02e143035b063e71257d60b943192d31c1ad45419"
def need(ok,why):
    if not ok: raise ValueError(why)
def pair(v): return [str(v.numerator),str(v.denominator)]
def rational(v):
    if isinstance(v,F): return v
    if type(v) is int: return F(v)
    need(type(v) is float and math.isfinite(v),"finite represented scalar")
    return F.from_float(v)
def rows(value,width):
    need(len(value)==5 and all(len(r)==width for r in value),"five whole rows")
    return tuple(tuple(rational(v) for v in r) for r in value)
def decode_policy(raw):
    """Original contiguous 110 weights then five biases; NOT row-interleaved."""
    need(type(raw) is bytes and len(raw)==460,"115 original F32 words")
    v=struct.unpack("<115f",raw)
    need(all(math.isfinite(x) and abs(x)<=4 for x in v),"finite original box4")
    return tuple(tuple(F.from_float(v[22*a+j]) for j in range(22))+
                 (F.from_float(v[110+a]),) for a in range(5))
def effective_policy(value):
    """E=(a[16], d=u-v, e=v+sum(c[5])) in exact real arithmetic."""
    return tuple(r[:16]+(r[16]-r[17],r[17]+sum(r[18:23],F(0)))
                 for r in rows(value,23))
def minimum_origin_lift(origin,effective):
    """Unique minimum UNBOXED original-theta0 L2 lift; no F32 guarantee."""
    origin,effective=rows(origin,23),rows(effective,18)
    out=[]
    for o,b,y in zip(origin,effective_policy(origin),effective):
        d,e=y[16]-b[16],y[17]-b[17]
        out.append(y[:16]+(o[16]+(6*d+e)/11,o[17]+(-5*d+e)/11)+
                   tuple(o[j]+(d+2*e)/11 for j in range(18,23)))
    out=tuple(out)
    need(effective_policy(out)==effective,"exact effective chart")
    return out
def minimum_original_policy_distance_squared(origin,effective):
    origin,effective=rows(origin,23),rows(effective,18)
    norm=F(0)
    for b,y in zip(effective_policy(origin),effective):
        d,e=y[16]-b[16],y[17]-b[17]
        norm+=sum(((a-c)**2 for a,c in zip(y[:16],b[:16])),F(0))
        norm+=(6*d*d+2*d*e+2*e*e)/11
    lifted=minimum_origin_lift(origin,effective)
    need(norm==sum(((a-b)**2 for r,o in zip(lifted,origin)
                   for a,b in zip(r,o)),F(0)),"exact radius metric")
    return norm
def exact_lift_report(origin,effective,remaining_squared):
    remaining_squared=rational(remaining_squared)
    need(F(0)<remaining_squared<=F(1,64),"original remaining ball")
    lifted=minimum_origin_lift(origin,effective)
    norm=minimum_original_policy_distance_squared(origin,effective)
    return dict(policy_rows_exact=[[pair(v) for v in r] for r in lifted],
        minimum_original_policy_distance_squared=pair(norm),
        real_radius_lower_bound_pass=norm<=remaining_squared,
        minimum_real_lift_box4_pass=all(abs(v)<=4 for r in lifted for v in r),
        F32_realization_claimed=False,original96_claimed=False,
        Hamilton_cell_claimed=False,global_feasibility_claimed=False)
def f64_lift_for_native_proposal(origin,effective):
    """5x23 row-interleaved F64 proposal; receiver maps back to old byte slots."""
    v=[float(x) for r in minimum_origin_lift(origin,effective) for x in r]
    need(all(math.isfinite(x) for x in v),"finite F64 representation")
    return struct.pack("<115d",*v)

def compact_material(core,current,origin,layout,trees,check=lambda:None):
    """Material only, not evidence admission or a job.
    ROOT must separately bind actual N8 native terminal, RESULT/MANIFEST,
    zero guard and original8 whole-archive pins before any PRIVATE cloud job.
    """
    need(type(current) is bytes and type(origin) is bytes and
         len(current)==len(origin)==4*PARAMETERS and
         hashlib.sha256(current).hexdigest()==CURRENT_SHA and
         hashlib.sha256(origin).hexdigest()==ORIGIN_SHA,"whole fixed checkpoints")
    remaining,current_norm=core.admit_origin_budget(current,origin,layout,check)
    nodes=core.frozen_nodes(trees)
    need(len(nodes)==72,"whole coupled actor graph")
    cb,ob=current[57088:57548],origin[57088:57548]
    cp,op=decode_policy(cb),decode_policy(ob)
    policy_norm=sum(((a-b)**2 for r,o in zip(cp,op) for a,b in zip(r,o)),F(0))
    fixed=F(1,64)-remaining
    need(fixed+policy_norm==current_norm,"full original-radius decomposition")
    groups,out={},[]
    for index,n in enumerate(nodes):
        c,j=n["context"],n["node"]
        need(index==9*c+j and 0<=c<8 and 0<=j<9,"complete actor ordering")
        source=trees[c]["policy_nodes"][j]
        h=bytes.fromhex(source["state_f32_hex"])
        need(len(h)==64 and source["policy_f32_hex"]==n["anchor_words"].hex(),
             "whole authoritative F32 state and actor words")
        group=groups.setdefault((h,n["remaining"]),len(groups))
        out.append(dict(context=c,node=j,feature_group=group,remaining=n["remaining"],
            state_f32_hex=h.hex(),public_history_sha256=n["public_history_sha256"],
            anchor_policy_f32_hex=n["anchor_words"].hex(),
            anchor_counts=list(n["anchor_counts"])))
    return dict(schema="PRIVATE.compact-policy-material-not-a-job.v1",
        current_checkpoint_sha256=CURRENT_SHA,original_theta0_sha256=ORIGIN_SHA,
        reviewed_original_core_sha256=CORE_SHA,
        original_layout=dict(policy_w_byte_offset=57088,policy_b_byte_offset=57528,
            policy_bytes=460,ordering="110 weights row-major then five biases"),
        current_policy_f32_hex=cb.hex(),origin_policy_f32_hex=ob.hex(),
        original_radius_squared=pair(F(1,64)),
        fixed_generator_distance_squared=pair(fixed),
        remaining_policy_ball_squared=pair(remaining),
        actual_current_full_distance_squared=pair(current_norm),
        nodes=out,node_count=72,exact_feature_groups=len(groups),
        structural_effective_columns=18,structural_effective_parameters=90,
        null_parameters_removed_in_real_chart=25,
        full72_node_law_and_multiplicity_must_remain=True,
        raw_numeric_bytes=2*460+72*(64+20),
        data_classification="private-model-derived",
        actual_N8_native_evidence_bound=False,frozen_new_solver_version=None,
        independent_F32_and96_gate_required=True,executable_cloud_job=False)
