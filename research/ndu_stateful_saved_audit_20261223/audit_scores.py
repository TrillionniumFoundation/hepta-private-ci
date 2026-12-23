"""Independent original-codec scoring and fixed terminal-equivalent prices."""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import struct
import frozen_audit_codec as codec
from audit_words import (need,fields,same,parse,sha,digest,rational,pair,ce_value,MODES)

PRICE_VALUES=(.125,.03125,(.015625,.03125,.03125,.0625),.00390625)


@dataclass(frozen=True)
class VerifiedScore:
    modal: tuple
    joint: tuple
    fees: tuple
    rewards: tuple
    valid: tuple
    nonempty: tuple
    expected: dict
    ce: dict
    price_text: tuple


def joint_quality(q):
    need(type(q) is tuple and len(q)==4 and all(type(x) is F and 0<=x<=1 for x in q),
         "Four exact original codec qualities")
    return sum(q,F(0))/8+min(q)/2


def charge(leaf):
    initial,transition,emission,stop=PRICE_VALUES
    if leaf.depth==0:
        need(leaf.path==(4,) and leaf.stopped,"Root explicit STOP")
        actions=()
    elif leaf.depth==1:
        need(len(leaf.path)==3 and leaf.path[2]==4 and leaf.stopped,"Child explicit STOP")
        actions=leaf.path[:1]
    else:
        need(leaf.depth==2 and len(leaf.path)==4 and not leaf.stopped,"Budget exhaustion")
        actions=leaf.path[::2]
    # The frozen prices are exact dyadic binary64 values; this preserves the
    # source's operation order and includes only one live continuation fee.
    value=(initial+sum(emission[a] for a in actions)
           +(transition if leaf.depth>=1 else 0)+(stop if leaf.depth<2 else 0))
    need(type(value) is float and math.isfinite(value),"Finite whole represented charge")
    return value,F.from_float(value)


def _number(value):
    return {"kind":"binary64","hex":struct.pack("<d",value).hex(),"exact":pair(F.from_float(value))}


def _mean(tree,values):
    need(len(values)==73,"All terminal values")
    return sum((l.probability*v for l,v in zip(tree.leaves,values)),F(0))


def target_quality(tree,targets):
    need(type(targets) is tuple and len(targets)==4 and all(t[0] is True for t in targets),
         "Four independently decoded original targets")
    q=tuple(codec.quality(mode,d,targets[mode]) for (mode,_),d in zip(tree.payloads,tree.decoded))
    need(len(q)==76 and all(type(v) is F and 0<=v<=1 for v in q),"All exact payload qualities")
    modal=tuple(tuple(q[p] for p in leaf.cache) for leaf in tree.leaves)
    joint=tuple(joint_quality(row) for row in modal)
    return q,modal,joint


def verify_scores(raw,tree,*,target_bytes,targets,expected_price_text=None):
    r=parse(raw)
    fields(r,("schema","generation_sha256","targets","prices","payload_qualities","leaves",
              "expected","calls","scope","Q32_or_CE_value_claimed"),"Exact new actual score schema")
    same(r["schema"],"stateful-f64-actual-post-generation-score-v1","New score schema")
    need(digest(r["generation_sha256"])==tree.generation_sha256,"Score belongs to exact generation bytes")
    need(type(target_bytes) is tuple and len(target_bytes)==4,"Original four target payloads")
    same(r["targets"],[{"mode":MODES[m],"bytes":len(v),"sha256":sha(v)}
                      for m,v in enumerate(target_bytes)],"Original target identity")
    prices=r["prices"]
    fields(prices,("initial","transition","emission","stop","units","description","timing","sum_semantics"),
           "Explicit complete external price contract")
    initial,transition,emission,stop=PRICE_VALUES
    for key,value in (("initial",initial),("transition",transition),("stop",stop)):
        same(prices[key],_number(value),"Frozen price "+key)
    same(prices["emission"],[_number(v) for v in emission],"Four frozen emission prices")
    need(all(type(prices[k]) is str and prices[k].strip() for k in ("units","description")),
         "Declared research price units and assumptions")
    text=(prices["units"],prices["description"])
    if expected_price_text is not None:
        need(text==expected_price_text,"Unchanged external price interpretation")
    same(prices["timing"],"terminal-equivalent; not actual running-cost timing","Price timing")
    same(prices["sum_semantics"],
         "Unmodified FixedPathPrices.charge binary64 additions, then exact Fraction of the resulting word",
         "Whole-charge arithmetic")
    q,modal,joint=target_quality(tree,targets)
    same(r["payload_qualities"],[pair(v) for v in q],"All76 independent exact payload qualities")
    need(type(r["leaves"]) is list and len(r["leaves"])==73,"All73 score records")
    fees=[];rewards=[];valid=[];nonempty=[]
    for i,(leaf,qs,g,record) in enumerate(zip(tree.leaves,modal,joint,r["leaves"])):
        charged,fee=charge(leaf);reward=g-fee
        d=tuple(tree.decoded[p] for p in leaf.cache)
        all_valid=all(x[0] for x in d);text_nonempty=d[0][0] and bool(d[0][1])
        expected={"index":i,"probability":pair(leaf.probability),
            "modal_quality":[pair(v) for v in qs],"joint_quality":pair(g),
            "charge_f64_le_hex":struct.pack("<d",charged).hex(),"fee":pair(fee),
            "net_reward":pair(reward),"all_payloads_valid":all_valid,
            "text_valid_nonempty":text_nonempty}
        same(record,expected,"Complete independently scored terminal")
        fees.append(fee);rewards.append(reward);valid.append(all_valid);nonempty.append(text_nonempty)
    expected={"modal_quality":[pair(_mean(tree,[row[m] for row in modal])) for m in range(4)],
        "joint_quality":pair(_mean(tree,joint)),"fee":pair(_mean(tree,fees)),
        "net_reward":pair(_mean(tree,rewards)),
        "all_payloads_valid_probability":pair(_mean(tree,[F(int(x)) for x in valid])),
        "text_valid_nonempty_probability":pair(_mean(tree,[F(int(x)) for x in nonempty])),
        "explicit_STOP_probability":pair(_mean(tree,[F(int(l.stopped)) for l in tree.leaves])),
        "refinement_depth":pair(_mean(tree,[F(l.depth) for l in tree.leaves]))}
    same(r["expected"],expected,"Every exact aggregate")
    same(r["calls"],{"payload_quality":76,"joint_quality":73,"target_decodes":4,
                    "model_or_head_or_policy_or_phase_reexecuted":0},"Recorded call scope")
    need(type(r["scope"]) is str,"Explicit scope")
    same(r["Q32_or_CE_value_claimed"],False,"No old interval claim inherited")
    ce=ce_value(tuple(rewards),tuple(l.probability for l in tree.leaves))
    return VerifiedScore(modal,joint,tuple(fees),tuple(rewards),tuple(valid),tuple(nonempty),
                         expected,ce,text)


def pairing_row(tree,target_panel):
    need(type(target_panel) is tuple and len(target_panel)==8,"Same fixed eight train targets")
    result=[]
    for targets in target_panel:
        _,modal,joint=target_quality(tree,targets)
        result.append(tuple(_mean(tree,[row[m] for row in modal]) for m in range(4))
                      +(_mean(tree,joint),))
    return tuple(result)


def pairing_summary(rows):
    need(len(rows)==8 and all(len(row)==8 and all(len(cell)==5 for cell in row) for row in rows),
         "Exact two-axis8x8 by five-metric content matrix")
    result={}
    for m,name in enumerate(MODES+("joint",)):
        matrix=tuple(tuple(rows[i][j][m] for j in range(8)) for i in range(8))
        need(all(type(x) is F and 0<=x<=1 for row in matrix for x in row),"Raw bounded content metric")
        diagonal=sum((matrix[i][i] for i in range(8)),F(0))/8
        off=sum((matrix[i][j] for i in range(8) for j in range(8) if i!=j),F(0))/56
        unpaired=sum((x for row in matrix for x in row),F(0))/64
        gap=diagonal-off
        need(diagonal-unpaired==7*gap/8,"Exact finite8 content identity")
        result[name]={"matrix":[[pair(x) for x in row] for row in matrix],
             "D_correct":pair(diagonal),"B_off_diagonal":pair(off),
             "U_independent_including_diagonal":pair(unpaired),"D_minus_B":pair(gap),
             "D_minus_U":pair(diagonal-unpaired)}
    return {"schema":"stateful-actual-original-codec-pairing-v1","metrics":result,
        "cells":320,"leaf_target_pairs":4672,"actor_calls":0,"fees_in_content_matrix":False,
        "joint_min_is_inside_each_terminal_before_expectation":True,
        "score":"Original decoded-byte Levenshtein/SSE and joint mean/min; not normalized exp(-loss/b).",
        "inference_scope":"Same fixed model law and train cohort; no semantic quality or independent-path sample claim."}


def stage_aggregate(scores):
    need(len(scores)==8,"Eight original own-target score laws")
    mean_ce=math.fsum(s.ce["value_f64"] for s in scores)/8
    # Every context's saved topology supplies73 count/1024 masses. The caller
    # passes probabilities explicitly to pooled_ce rather than infer them here.
    return {"mean_eight_conditional_CE_f64":mean_ce,
            "mean_eight_conditional_CE_f64_le_hex":struct.pack("<d",mean_ce).hex(),
            "mean_raw_joint_quality":pair(sum((rational(s.expected["joint_quality"]) for s in scores),F(0))/8),
            "mean_research_fee":pair(sum((rational(s.expected["fee"]) for s in scores),F(0))/8),
            "mean_net_reward":pair(sum((rational(s.expected["net_reward"]) for s in scores),F(0))/8),
            "score_source":"Actual serialized original-codec law, distinct from training proxy.",
            "CE_profile":"kappa=1,c0=c1=0,gamma=beta=1; stable binary64, no strict Q32 interval"}
