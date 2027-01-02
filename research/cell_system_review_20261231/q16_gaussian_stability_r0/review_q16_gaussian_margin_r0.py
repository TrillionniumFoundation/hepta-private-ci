#!/usr/bin/env python3
"""Exact saved-action margins and a conditional Gaussian-to-Q16 implication."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time

K=65536
ACTION_PIN=(1153253,"f4fa43ca6d20f9bf9b8ba8740312b26733e28a62f2c092fee14eba5c04361fb8")
BOUND_PIN=(6463,"dc08dd6d58f9c529a5b586fbf7ef63e7a7c30922370c6ab0cfbb20a17f6641a9")

def sha(b):return hashlib.sha256(b).hexdigest()
def strict(b):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out:raise ValueError("duplicate key")
            out[k]=v
        return out
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def pair(x):return [str(x.numerator),str(x.denominator)]
def frac(p):
    assert type(p) is list and len(p)==2 and all(type(x) is str for x in p)
    f=F(int(p[0]),int(p[1]));assert pair(f)==p
    return f
def hfrac(p):return F(int(p[0],16),int(p[1],16))
def rne(x):
    q,r=divmod(x.numerator,x.denominator)
    return q+int(2*r>x.denominator or (2*r==x.denominator and q%2))
def save(path,data):
    with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    assert path.read_bytes()==data

def main():
    p=argparse.ArgumentParser();p.add_argument("--actions",required=True)
    p.add_argument("--bound",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(30,35));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    signal.alarm(45);started=time.monotonic()
    action_raw=Path(a.actions).read_bytes();bound_raw=Path(a.bound).read_bytes()
    assert (len(action_raw),sha(action_raw))==ACTION_PIN and (len(bound_raw),sha(bound_raw))==BOUND_PIN
    actions,bound=strict(action_raw),strict(bound_raw);assert len(actions)==1705
    assert bound["schema"]=="hepta.d5-gaussian.saved-uniform-next-bound-readout.r0"
    assert bound["native_calls"]==bound["new_observations"]==bound["candidate_calls"]==0
    assert bound["lambda_domain"]=={"denominator":1<<24,"word_low":1<<22,"word_high":3<<22}
    br={r["history_observations_t"]:r for r in bound["rows"]};assert set(br)==set(range(5))
    eps={}
    for depth,r in br.items():
        assert r["native_offset136_row_cursor_t_plus_1"]==depth+1
        v=r["conditional_source_RNE_next_probability_ratio"]
        l,u=hfrac(v["lower"]),hfrac(v["upper"])
        assert 0<l<=1<=u and hfrac(v["relative_error_upper"])==max(1-l,u-1)
        eps[depth]=max(1-l,u-1)
    global_eps=max(eps.values())
    assert global_eps==F(53176125677117479943179517,170141183460469231731687303715884105728)
    records=[];words=set()
    for key,r in sorted(actions.items()):
        word,depth,prefix=r["word"],r["depth"],r["prefix"]
        assert all(type(v) is int for v in (word,depth,prefix)) and (1<<22)<=word<=(3<<22)
        assert 0<=depth<=4 and 0<=prefix<(1<<depth) and key==f"{word}:{depth}:{prefix}"
        words.add(word);z,q,e=frac(r["exact"]),frac(r["quantized"]),frac(r["error"])
        assert -1<z<1 and -1<q<1 and e==abs(z-q) and q==F(rne(K*z),K)
        probability=(z+1)/2
        assert F(rne(2*K*probability)-K,K)==q
        margin=F(1,2*K)-e
        assert margin>0
        local_error=2*eps[depth];global_error=2*global_eps
        assert local_error<margin and global_error<margin
        # Both endpoints lie strictly inside the same nearest-even quantization cell.
        assert rne(K*(z-global_error))==rne(K*z)==rne(K*(z+global_error))
        records.append({"key":key,"word":word,"depth":depth,"prefix":prefix,
            "exact_action":pair(z),"existing_Q16_action":pair(q),
            "distance_to_nearest_half_grid_boundary":pair(margin),
            "conditional_action_error_bound":pair(local_error),
            "global_action_error_bound":pair(global_error),
            "strict_global_slack":pair(margin-global_error),
            "same_Q16_action_if_source_bound_and_exact_bit_converter_hold":True})
    assert len(words)==55
    assert {r["key"] for r in records}=={f"{w}:{t}:{s}" for w in words for t in range(5) for s in range(1<<t)}
    smallest=min(records,key=lambda r:frac(r["distance_to_nearest_half_grid_boundary"]))
    margin=frac(smallest["distance_to_nearest_half_grid_boundary"])
    assert margin==F(911943,76047168962560)
    assert Path(a.actions).read_bytes()==action_raw and Path(a.bound).read_bytes()==bound_raw
    result={"schema":"hepta.d5-gaussian.q16-action-stability.r0","status":"passed_exact_conditional_implication",
        "input_identities":{"original_actions":{"bytes":ACTION_PIN[0],"sha256":ACTION_PIN[1]},
                            "saved_uniform_probability_bound":{"bytes":BOUND_PIN[0],"sha256":BOUND_PIN[1]}},
        "counts":{"saved_actions":1705,"distinct_policy_words":55,"all_prefixes_per_policy":31,
                  "new_samples":0,"fits":0,"candidate_imports":0,"native_calls":0,"owner_adoptions":0},
        "minimum_half_grid_distance":pair(margin),"first_minimum_key":smallest["key"],
        "uniform_probability_error_bound":pair(global_eps),"uniform_action_error_bound":pair(2*global_eps),
        "minimum_strict_slack":pair(margin-2*global_eps),"margin_to_global_error_ratio":pair(margin/(2*global_eps)),
        "conversion_identity":"RNE(2*K*p)-K = RNE(K*(2*p-1)); K=65536 is even, so ties preserve parity",
        "conditional_consequence":"All 1705 Q16 actions, and therefore the same action-defined 32-path fee-only wealth calculations, are unchanged.",
        "conditions":{"source_RNE_and_positive_domain":True,"fixed_model_recipe_and_rule_bounds":True,
            "all_real_policy_payloads_must_match_recipe":True,"prediction_must_be_available_before_action":True,
            "binary64_probability_to_Q16_conversion_must_be_exact":True,
            "host_readout_rounding_included":False,"universal_native_compiler_refinement_claimed":False,
            "native_all_54_learned_models_qualification_completed":False,
            "complete_compute_storage_communication_execution_costs_included":False,
            "offset136_at_t_equals_forecast_after_t":False},
        "records":records,"wall_seconds":time.monotonic()-started}
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    save(Path(a.out),raw);signal.alarm(0)
    print(json.dumps({"status":result["status"],"bytes":len(raw),"sha256":sha(raw),"counts":result["counts"],
        "minimum_half_grid_distance":pair(margin),"minimum_key":smallest["key"],
        "uniform_action_error_bound":pair(2*global_eps),"margin_to_error_ratio_approx":float(margin/(2*global_eps))},sort_keys=True))

if __name__=="__main__":main()
