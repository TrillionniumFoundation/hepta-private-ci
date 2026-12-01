"""Verify one retained scientific world without recomputing features, heads or DP."""
from fractions import Fraction
import hashlib
import math
import struct
import numpy as np
import world_journal as J

from cohort_contract import ARMS
from policy_guards import derive as derive_guards, summary as guard_summary
BOUNDS={"IID":Fraction(1263,500),"OOD":Fraction(3051,1000)}
KEYS={"actions","scores","belief","logits","values","occupancy","raw_gap"}


def tick(work,budget,key,n=1):
    work[key]=work.get(key,0)+n;budget()


def json_value(value):
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,np.generic):return value.item()
    if isinstance(value,dict):return {str(k):json_value(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [json_value(v) for v in value]
    return value


def words(value,dtype="<f8"):
    return np.ascontiguousarray(value,dtype=dtype).tobytes()


def same(a,b):
    return J.canonical(json_value(a))==J.canonical(json_value(b))


def scalar(value):
    if type(value) is not float or not math.isfinite(value):raise ValueError("original finite F64 scalar")
    return struct.pack("<d",value).hex()


def rational(pair):
    if set(pair)!={"numerator","denominator"}:raise ValueError("complete exact rational")
    n,d=pair["numerator"],pair["denominator"]
    if type(n) is not str or type(d) is not str or max(len(n),len(d))>10000:
        raise ValueError("bounded original rational words")
    value=Fraction(int(n),int(d))
    if value.denominator<=0:raise ValueError("positive denominator")
    return value


def verify_world(raw,row,head_pins,work,budget=lambda:None):
    """Source-bound consistency only: no mathematical certificate or provider reexecution."""
    tick(work,budget,"scientific_world_readbacks_attempted")
    restored=J.recover(raw,work,budget);p=restored["checkpoint"]
    if (restored["tail"]!="COMPLETE" or restored["verified_bytes"]!=len(raw) or p is None
            or p["stage"]!="WORLD_COMPLETED" or p["index"]!=row["index"] or p["sequence"]!=43):
        raise ValueError("complete original world checkpoint")
    c,prefix=p["construction"],p["prefix"];result=prefix["result"]
    if (not same(c["schedule"],row) or not same(c["public"],row["public"])
            or prefix["schema"]!="hepta-paired-world-prefix-v1" or prefix["error"] is not None
            or prefix["checkpoint"]["stage"]!="WORLD_COMPLETED"
            or prefix["head_sha256"]!=head_pins or result["head_sha256"]!=head_pins
            or result["schema"]!="hepta-fit53-fixed48-five-arm-paired-world-v1"
            or result["arms"]!=list(ARMS) or result["domain"]!=row["domain"]):
        raise ValueError("original schedule/cohort/complete paired result")
    graph=c["graph"];n=len(graph["states"]);H=c["hidden"];X=c["features"]
    if not 1<=n<=1317 or not same(graph["public"],row["public"]):
        raise ValueError("original complete bounded world")
    graph_raw=J.canonical(graph)
    if (J.canonical(json_value(c["original_build_return"]))!=graph_raw
            or J.canonical(prefix["graph"])!=graph_raw or J.digest(graph_raw)!=result["graph_canonical_sha256"]):
        raise ValueError("original graph return/normalization/result binding")
    if (not isinstance(X,np.ndarray) or X.dtype!=np.dtype("<f8") or X.shape!=(n,85)
            or not np.isfinite(X).all() or not isinstance(H,np.ndarray) or H.dtype!=np.dtype("<f8")
            or H.shape!=(n,49) or not np.isfinite(H).all() or not np.all(H[:,48]==1)
            or words(prefix["hidden"])!=words(H) or J.digest(words(H))!=result["hidden_f64_sha256"]
            or result["contract"]["states"]!=n):
        raise ValueError("complete retained feature/hidden words")
    masks=np.asarray(graph["masks"],dtype=bool)
    if masks.shape!=(n,6):raise ValueError("original full action masks")
    initial=graph["initial"]
    if type(initial) is not int or not 0<=initial<n:raise ValueError("original initial state")
    if (set(prefix["raw"])!=set(ARMS) or set(result["reports"])!=set(ARMS)
            or set(result["raw_array_pins"])!=set(ARMS)
            or not same(prefix["reports"],result["reports"])
            or not same(prefix["differences"],result["differences"])
            or not same(prefix["exact_certificates"],result["exact_certificates"])):
        raise ValueError("all five completed arms and four original certificates")
    utilities={}
    for arm in ARMS:
        tick(work,budget,"retained_arm_checks_attempted")
        arrays=prefix["raw"][arm];report=result["reports"][arm];pins=result["raw_array_pins"][arm]
        if set(arrays)!=KEYS or set(pins)!=KEYS:raise ValueError("all original seven arrays")
        for key in sorted(KEYS):
            arr=arrays[key];dtype="<i8" if key=="actions" else "<f8"
            shape=(n,6) if key=="scores" else (n,4) if key=="logits" else (n,)
            if (not isinstance(arr,np.ndarray) or arr.dtype!=np.dtype(dtype) or arr.shape!=shape
                    or not np.isfinite(arr).all() or J.digest(words(arr,dtype))!=pins[key]):
                raise ValueError("complete original raw dtype/shape/word hash")
            tick(work,budget,"retained_array_bytes_verified",arr.nbytes)
        action=arrays["actions"];occ=arrays["occupancy"]
        tick(work,budget,"saved_score_argmax_rows_attempted",n)
        actual=np.where(masks,arrays["scores"],-np.inf).argmax(1)
        if (not np.array_equal(actual,action) or np.any(occ<0)
                or report["action_sha256"]!=pins["actions"] or report["occupancy_sha256"]!=pins["occupancy"]
                or report["complete_state_count"]!=n or report["reached_state_count"]!=int(np.count_nonzero(occ))
                or scalar(report["utility"])!=scalar(float(arrays["values"][initial]))
                or not -3<=report["utility"]<=2):
            raise ValueError("original hard decisions/value/occupancy observation")
        tick(work,budget,"saved_score_argmax_rows_completed",n)
        utilities[arm]=report["utility"]
        tick(work,budget,"retained_arm_checks_completed")
    if set(result["differences"])!=set(ARMS[1:]) or set(result["exact_certificates"])!=set(ARMS[1:]):
        raise ValueError("four paired observations and four exact certificates")
    differences={}
    for arm in ARMS[1:]:
        d=result["differences"][arm];value=utilities[arm]-utilities["KEEP"]
        certificate=result["exact_certificates"][arm]
        if (scalar(value)!=d["f64_le_hex"] or scalar(d["value"])!=d["f64_le_hex"]
                or not -BOUNDS[row["domain"]]<=Fraction.from_float(value)<=BOUNDS[row["domain"]] or not same(d["exact_initial_delta"],certificate["initial_delta"])
                or rational(d["f64_minus_exact_delta"])!=Fraction.from_float(value)-rational(d["exact_initial_delta"])):
            raise ValueError("the original paired F64 observation differs")
        differences[arm]=d["f64_le_hex"]
        tick(work,budget,"retained_rational_identity_checks")
    comparisons={}
    if set(result["fixed48_descriptive_comparisons"])!={"EDIT","GD128_FULL","GD128_EIGHTH"}:
        raise ValueError("all three prespecified descriptive comparisons")
    for arm in ("EDIT","GD128_FULL","GD128_EIGHTH"):
        d=result["fixed48_descriptive_comparisons"][arm]
        value=utilities["FIXED48"]-utilities[arm]
        exact_delta=rational(result["exact_certificates"]["FIXED48"]["initial_delta"])-rational(
            result["exact_certificates"][arm]["initial_delta"])
        if (scalar(value)!=d["f64_le_hex"] or scalar(d["value"])!=d["f64_le_hex"]
                or not -BOUNDS[row["domain"]]<=Fraction.from_float(value)<=BOUNDS[row["domain"]]
                or rational(d["exact_initial_delta"])!=exact_delta
                or rational(d["f64_minus_exact_delta"])!=Fraction.from_float(value)-exact_delta
                or d["confirmatory_test"] or d["matched_radius_or_training_budget_claim"]):
            raise ValueError("fixed48 descriptive observation")
        comparisons[arm]=d["f64_le_hex"]
        tick(work,budget,"retained_rational_identity_checks")
    guards=derive_guards(result["reports"],result["exact_certificates"])
    if not same(guards,result["oracle_whole_policy_guards"]):
        raise ValueError("whole-policy oracle selector from the same saved PDI and F64 words")
    original=result["original_work_delta"]
    required=dict(readout_forward_calls=5,readout_forward_rows=5*n,complete_policy_DPs=5,
        hidden_forward_calls=0,hidden_forward_rows=0,own_graphs=0,own_optimal_DPs=0)
    if any(type(original[k]) is not int or original[k]!=v for k,v in required.items()):
        raise ValueError("original per-world scientific call accounting")
    tick(work,budget,"original_utility_words_retained",5)
    tick(work,budget,"scientific_world_readbacks_completed")
    return dict(index=row["index"],states=n,world_sha256=J.digest(raw),
        graph_sha256=result["graph_canonical_sha256"],hidden_sha256=result["hidden_f64_sha256"],
        utility_f64_le_hex={a:scalar(v) for a,v in utilities.items()},
        differences_f64_le_hex=differences,fixed48_descriptive_differences_f64_le_hex=comparisons,
        oracle_whole_policy_guards=guard_summary(guards),exact_certificates_sha256=J.digest(J.canonical(result["exact_certificates"])))

