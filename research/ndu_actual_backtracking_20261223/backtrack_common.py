"""Fixed actual-score aggregation and the prospectively specified acceptance gate."""
from fractions import Fraction as F
import hashlib,json,math,struct
CONTEXTS=tuple(range(8,16))
LABELS=("step_1_32","step_1_128","step_1_512")
FACTORS=(.25,.0625,.015625)
STEPS=(.03125,.0078125,.001953125)
MARGIN=F(1,1000000)
def need(ok,why):
    if not ok: raise ValueError(why)
def identity(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def parse(raw):
    def pairs(rows):
        out={}
        for k,v in rows:
            need(k not in out,"Duplicate JSON key");out[k]=v
        return out
    def bad(token): raise ValueError("Nonfinite JSON number "+token)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def rat(value):
    need(type(value)is list and len(value)==2 and all(type(x)is str and len(x)<=128 for x in value),"Bounded rational pair")
    n,d=map(int,value);need(str(n)==value[0] and str(d)==value[1] and d>0,"Canonical rational integers")
    q=F(n,d);need((q.numerator,q.denominator)==(n,d),"Reduced rational")
    return q
def exact(value):
    if type(value)is F: return [str(value.numerator),str(value.denominator)]
    if isinstance(value,(list,tuple)):return [exact(x) for x in value]
    if isinstance(value,dict):return {k:exact(v) for k,v in value.items()}
    return value
def canonical(value):
    return (json.dumps(exact(value),sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
def put(store,name,value):return store.write(name,canonical(value))
def word(value):
    need(type(value)is float and math.isfinite(value),"Finite binary64 value")
    return {"value":value,"hex_le":struct.pack("<d",value).hex(),"represented_exact":F.from_float(value)}
def ce(rewards,probabilities):
    need(len(rewards)==len(probabilities) and sum(probabilities,F(0))==1 and all(p>0 for p in probabilities),"Complete positive finite probability law")
    need(all(F(-1)<=r<=F(1) for r in rewards),"Original bounded reward profile")
    exponents=[-float(r) for r in rewards];center=max(exponents)
    value=math.fsum(float(p)*math.exp(x-center) for p,x in zip(probabilities,exponents))
    need(math.isfinite(value) and value>0,"Finite stable exponential partition")
    return -(center+math.log(value))
def summarize(records):
    need(type(records)is tuple and len(records)==8,"All eight context scores")
    expected=[];conditional=[];all_rewards=[];all_probabilities=[]
    for context,s in zip(CONTEXTS,records):
        need(s["schema"]=="stateful-f64-actual-post-generation-score-v1" and len(s["leaves"])==73,"Complete original actual score record")
        qmean=[F(0)]*4;gmean=fee=net=valid=nonempty=F(0)
        probabilities=[];rewards=[]
        for index,row in enumerate(s["leaves"]):
            p=rat(row["probability"]);q=tuple(rat(x) for x in row["modal_quality"])
            g=rat(row["joint_quality"]);cost=rat(row["fee"]);r=rat(row["net_reward"])
            need(row["index"]==index and p>0 and (p*1024).denominator==1,"Original count/1024 leaf probability")
            need(len(q)==4 and all(0<=x<=1 for x in q) and g==sum(q,F(0))/8+min(q)/2 and r==g-cost,"Original per-leaf quality and fee algebra")
            need(F.from_float(struct.unpack("<d",bytes.fromhex(row["charge_f64_le_hex"]))[0])==cost,"Original represented fee")
            need(type(row["all_payloads_valid"])is bool and type(row["text_valid_nonempty"])is bool,"Separate validity and nonempty flags")
            for m in range(4):qmean[m]+=p*q[m]
            gmean+=p*g;fee+=p*cost;net+=p*r
            valid+=p*int(row["all_payloads_valid"]);nonempty+=p*int(row["text_valid_nonempty"])
            probabilities.append(p);rewards.append(r)
        need(sum(probabilities,F(0))==1,"Each fixed context has total mass one")
        e={"modal_quality":qmean,"joint_quality":gmean,"fee":fee,"net_reward":net,
           "all_payloads_valid_probability":valid,"text_valid_nonempty_probability":nonempty}
        for key,value in e.items():
            observed=[rat(v) for v in s["expected"][key]] if key=="modal_quality" else rat(s["expected"][key])
            need(observed==value,"Every expected quality/fee/validity matches all73 leaves")
        e["explicit_STOP_probability"]=rat(s["expected"]["explicit_STOP_probability"])
        e["refinement_depth"]=rat(s["expected"]["refinement_depth"])
        expected.append(e);c=ce(rewards,probabilities)
        conditional.append({"context":context,"CE":word(c),"expected":e,"generation_sha256":s["generation_sha256"]})
        all_rewards.extend(rewards);all_probabilities.extend(p/8 for p in probabilities)
    mean={k:([sum(e[k][m] for e in expected)/8 for m in range(4)] if k=="modal_quality" else sum(e[k] for e in expected)/8) for k in expected[0]}
    return {"schema":"actual-backtrack-fixed-eight-aggregate-v1","contexts":list(CONTEXTS),"exact":mean,"conditional":conditional,
            "mean_conditional_CE":word(math.fsum(x["CE"]["value"] for x in conditional)/8),
            "pooled_CE":word(ce(all_rewards,all_probabilities)),"original_codec_metrics":True,
            "paired_contrast_measured":False,"CE_is_stable_F64_not_an_outward_interval":True}
def gate(baseline,candidate):
    a,b=baseline["exact"],candidate["exact"]
    delta_CE=F.from_float(candidate["mean_conditional_CE"]["value"])-F.from_float(baseline["mean_conditional_CE"]["value"])
    checks={"CE_represented_gain_at_least_margin":delta_CE>=MARGIN,
            "joint_G_nondecreasing":b["joint_quality"]>=a["joint_quality"],
            "all_payloads_valid_probability_one":b["all_payloads_valid_probability"]==1,
            "text_valid_nonempty_probability_one":b["text_valid_nonempty_probability"]==1}
    for m,name in enumerate(("text","image","audio","video")):
        checks[name+"_quality_nondecreasing"]=b["modal_quality"][m]>=a["modal_quality"][m]
    return {"passed":all(checks.values()),"checks":checks,"engineering_CE_margin":MARGIN,
            "represented_CE_difference":delta_CE,"joint_G_difference":b["joint_quality"]-a["joint_quality"],
            "modal_quality_differences":[x-y for x,y in zip(b["modal_quality"],a["modal_quality"])],
            "margin_is_not_a_statistical_or_real_rounding_bound":True}
def select(baseline,completed):
    need(type(completed)is tuple and tuple(x["label"] for x in completed)==LABELS and all(x["completed"] is True for x in completed),"All three fixed candidates completed before selection")
    rows=[{"label":row["label"],"step_f64":row["step_f64"],"checkpoint":row["checkpoint"],"gate":gate(baseline,row["aggregate"])} for row in completed]
    chosen=next((x["label"] for x in rows if x["gate"]["passed"]),"before")
    return {"schema":"actual-backtrack-first-passing-selection-v1","all_three_completed":True,"fixed_candidate_order":list(LABELS),"candidates":rows,"selected_label":chosen,
            "selection_rule":"First passing candidate in descending fixed step order; otherwise the exact original before.",
            "selection_status":"pending_external_native_exit_and_complete_original_retention",
            "any_incomplete_run_is_not_none_pass":True,"new_steps_or_directions":False,
            "checkpoint_deployed_or_original_overwritten":False}
