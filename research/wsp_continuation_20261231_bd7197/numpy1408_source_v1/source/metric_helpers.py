"""Five literal functions from the previously frozen consumer; no target called at import."""
import math
from consumer_io import need,finite_hex,ratio,f64_bits

def add(ledger,key,n=1):
    need(type(n) is int and n>=0,"NONNEGATIVE_COUNTER")
    ledger[key]=ledger.get(key,0)+n

def score_once(field,design,score,guard,ledger):
    guard();add(ledger,"original_C_score_entered")
    try:v=score(field,design)
    except BaseException:
        add(ledger,"original_C_score_raised");raise
    add(ledger,"original_C_score_returned")
    need(type(v) is float and math.isfinite(v),"FINITE_ORIGINAL_C_SCORE")
    return dict(score_hex=v.hex(),score_F64_le_hex=f64_bits(v),action=1 if v>0 else -1)

def score_value(item):
    need(type(item) is dict and set(item)=={"score_hex","score_F64_le_hex","action"},"SAVED_SCORE_SCHEMA")
    v=finite_hex(item["score_hex"])
    need(item["score_F64_le_hex"]==f64_bits(v) and type(item["action"]) is int
         and item["action"]==(1 if v>0 else -1),"SAVED_SCORE_ACTION_BYTES")
    return v

def summaries(items,truths):
    need(len(items)==len(truths)>0,"NONEMPTY_ALIGNED_METRIC_SET")
    v=[score_value(x) for x in items];n=len(v)
    correct=sum(x["action"]==y for x,y in zip(items,truths))
    margins=[x*y for x,y in zip(v,truths)]
    return dict(rows=n,correct=correct,wrong=n-correct,accuracy=ratio(correct,n),
                zero_scores=sum(x==0 for x in v),positive_actions=sum(x["action"]==1 for x in items),
                raw_score_min_hex=min(v).hex(),raw_score_max_hex=max(v).hex(),
                raw_score_mean_hex=(math.fsum(v)/n).hex(),
                truth_signed_margin_min_hex=min(margins).hex(),
                truth_signed_margin_max_hex=max(margins).hex(),
                truth_signed_margin_mean_hex=(math.fsum(margins)/n).hex(),
                probabilities_defined=False,proper_scores_computed=False)

def contrast(a,b,truths,*,pairs=False):
    need(len(a)==len(b)==len(truths)>0,"ALIGNED_PAIRED_METHODS")
    aa=[x["action"]==y for x,y in zip(a,truths)]
    bb=[x["action"]==y for x,y in zip(b,truths)]
    repairs=sum(x and not y for x,y in zip(aa,bb))
    regressions=sum(y and not x for x,y in zip(aa,bb))
    out=dict(rows=len(aa),repairs=repairs,regressions=regressions,
       both_correct=sum(x and y for x,y in zip(aa,bb)),both_wrong=sum(not x and not y for x,y in zip(aa,bb)),
       action_changes=sum(x["action"]!=y["action"] for x,y in zip(a,b)),
       exact_correct_delta=repairs-regressions,mean_accuracy_delta=ratio(repairs-regressions,len(aa)),
       current_raw_margin_comparison_is_not_probability_calibration=True)
    if pairs:
        need(len(aa)==32,"SIXTEEN_DEPENDENT_MIRROR_PAIRS")
        nums=[int(aa[2*k])+int(aa[2*k+1])-int(bb[2*k])-int(bb[2*k+1]) for k in range(16)]
        need(sum(nums)==repairs-regressions,"PAIR_RECOUNT_IDENTITY")
        out.update(independent_seed_pairs=16,dependent_flows=32,pair_delta_numerators=nums,
                   pair_delta_denominator=2,confidence_intervals_computed=False,significance_claim=False)
    return out
