"""Independent saved-only normalized proxy audit. No model or VJP execution.

The caller supplies an admitted bundle.read(relative_name)->bytes and the eight
source-bound codec-decoded training target rows. Only standard-library math is
used. Actual codec quality/count16 evaluation belongs to the separate reader.
"""
import array
import hashlib
import json
import math
import struct
import sys

CONTEXTS=tuple(range(8,16))
LENGTHS=(64,3072,16000,12288)
FILE_CAP=4194304
ATOL=2e-11
RTOL=2e-10

def need(ok,why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def strict_json(raw):
    def unique(pairs):
        value={}
        for key,item in pairs:
            need(key not in value,"Duplicate JSON key")
            value[key]=item
        return value
    def bad(value):
        raise ValueError("Nonfinite JSON "+value)
    def finite_float(value):
        number=float(value)
        need(math.isfinite(number),"Nonfinite JSON decimal "+value)
        return number
    return json.loads(raw,object_pairs_hook=unique,parse_constant=bad,parse_float=finite_float)

def raw_file(bundle,name):
    need(type(name)is str and not name.startswith("/") and
         all(p not in ("",".","..") for p in name.split("/")),"Safe relative reader path")
    raw=bundle.read(name)
    need(type(raw)is bytes and len(raw)<=FILE_CAP,"Complete bounded original file "+name)
    return raw

def json_file(bundle,name):
    return strict_json(raw_file(bundle,name))

class Numbers:
    def __init__(self):
        self.groups={}
    def check(self,group,expected,observed,where):
        need(type(expected) in (int,float) and type(observed) in (int,float)
             and math.isfinite(expected) and math.isfinite(observed),"Finite comparison "+where)
        error=abs(expected-observed)
        bound=ATOL+RTOL*max(abs(expected),abs(observed))
        row=self.groups.setdefault(group,{"comparisons":0,"maximum_absolute_error":0.,
                                         "maximum_error_to_bound_ratio":0.})
        row["comparisons"]+=1
        row["maximum_absolute_error"]=max(row["maximum_absolute_error"],error)
        row["maximum_error_to_bound_ratio"]=max(row["maximum_error_to_bound_ratio"],error/bound)
        need(error<=bound,"Frozen numeric gate: %s expected=%r observed=%r bound=%r"%
             (where,expected,observed,bound))
    def vector(self,group,expected,observed,where):
        need(len(expected)==len(observed),"Vector extent "+where)
        for i,(a,b) in enumerate(zip(expected,observed)):
            self.check(group,a,b,where+"["+str(i)+"]")

def binary_bundle(bundle,name,counters):
    meta=json_file(bundle,name+".layout.json")
    raw=raw_file(bundle,name+".words")
    need(meta.get("schema")=="stateful-joint-binary-arrays-v1"
         and meta.get("bytes")==len(raw) and meta.get("sha256")==sha(raw),
         "Whole binary identity "+name)
    rows=meta.get("arrays")
    need(type(rows)is list and 1<=len(rows)<=1024,"Bounded array layout")
    result={};offset=0
    for row in rows:
        key=row.get("name");shape=row.get("shape");dtype=row.get("dtype")
        need(type(key)is str and key not in result and type(shape)is list and len(shape)<=8
             and all(type(n)is int and n>0 for n in shape)
             and dtype in ("<f4","<f8"),"Declared array dimensions/dtype")
        size=4 if dtype=="<f4" else 8
        count=math.prod(shape)
        length=count*size
        need(type(row.get("offset"))is int and row["offset"]==offset
             and type(row.get("bytes"))is int and row["bytes"]==length
             and offset+length<=len(raw),"Contiguous full array layout")
        part=raw[offset:offset+length]
        need(sha(part)==row.get("sha256"),"Array identity "+key)
        values=array.array("f" if size==4 else "d")
        need(values.itemsize==size,"Native standard-library scalar width")
        values.frombytes(part)
        if sys.byteorder!="little":
            values.byteswap()
        need(row.get("all_finite") is True and all(math.isfinite(x) for x in values),
             "Finite saved numerical words "+key)
        result[key]={"shape":tuple(shape),"dtype":dtype,"values":values}
        offset+=length
        counters["array_records"]+=1
        counters["numerical_words"]+=count
    need(offset==len(raw),"No missing/trailing binary words")
    counters["binary_files"]+=1;counters["binary_bytes"]+=len(raw)
    return result

def values(rows,name,shape,dtype="<f8"):
    need(name in rows and rows[name]["shape"]==tuple(shape)
         and rows[name]["dtype"]==dtype,"Required array "+name)
    return rows[name]["values"]

def lse(items):
    need(len(items)>0 and all(math.isfinite(x) for x in items),"Finite nonempty logsumexp")
    top=max(items)
    return top+math.log(math.fsum(math.exp(x-top) for x in items))

def expected_graph():
    states=[{"key":"root","remaining":2,"macro_steps":4}]
    modes=list(range(4));leaves=[{"cache":[0,1,2,3],"depth":0,"path":[4]}]
    edges=[["root",4,0,None,0]]
    for action in range(4):
        for ei,sign in enumerate((-1,1)):
            key="child_%d_%s"%(action,"minus" if sign==-1 else "plus")
            states.append({"key":key,"remaining":1,"macro_steps":8})
            pid=len(modes);modes.append(action)
            cache=list(range(4));cache[action]=pid
            edges.append(["root",action,ei,key,None])
            edges.append([key,4,0,None,len(leaves)])
            leaves.append({"cache":cache,"depth":1,"path":[action,sign,4]})
            for last in range(4):
                for ej,innovation in enumerate((-1,1)):
                    pid=len(modes);modes.append(last)
                    final=list(cache);final[last]=pid
                    edges.append([key,last,ej,None,len(leaves)])
                    leaves.append({"cache":final,"depth":2,
                                   "path":[action,sign,last,innovation]})
    need((len(states),len(modes),len(leaves),len(edges))==(9,76,73,81),"Fixed topology")
    return states,modes,leaves,edges

def child(path):
    return "child_%d_%s"%(path[0],"minus" if path[1]==-1 else "plus")

def fixed_charge(path,depth):
    emission=(1/64,1/32,1/32,1/16)
    actions=() if depth==0 else tuple(path[:1] if depth==1 else path[::2])
    return float(1/8+sum(emission[a] for a in actions)
                 +(1/32 if depth>=1 else 0)+(1/256 if depth<2 else 0))

def target_panel(bundle,decoded,numbers,counters):
    need(type(decoded) in (list,tuple) and len(decoded)==8,"Eight source-bound target rows")
    tokens=[];normalized={m:[] for m in (1,2,3)}
    for row in decoded:
        need(type(row) in (list,tuple) and len(row)==4,"Four ordered modalities")
        for m,result in enumerate(row):
            need(type(result) in (list,tuple) and len(result)==3
                 and result[0] is True and result[2]=="ok"
                 and type(result[1]) in (list,tuple)
                 and all(type(x)is int for x in result[1]),"Independent valid codec target")
            data=result[1]
            if m==0:
                need(len(data)<=63 and all(0<=x<=255 for x in data),"Text bytes plus EOS")
                bytes(data).decode("utf-8",errors="strict")
                tokens.append(list(data)+[256])
            else:
                lo,hi=(-32768,32767) if m==2 else (0,255)
                need(len(data)==LENGTHS[m] and all(lo<=x<=hi for x in data),"Target integer domain")
                normalized[m].append([x/32768 if m==2 else x/127.5-1 for x in data])
    saved=binary_bundle(bundle,"train/targets/normalized",counters)
    meta=json_file(bundle,"train/targets/METADATA.json")
    need(meta.get("schema")=="stateful-joint-calibrated-targets-v1"
         and meta.get("context_order")==list(CONTEXTS) and meta.get("text_tokens")==tokens
         and meta.get("text_effective_lengths")==[len(t) for t in tokens],
         "Original effective text prefix/EOS metadata")
    zero={0:[math.log(257)]*8}
    scales={0:math.log(257)}
    for m in (1,2,3):
        observed=values(saved,"normalized_mode_"+str(m),(8,LENGTHS[m]))
        flat=[x for row in normalized[m] for x in row]
        numbers.vector("target_normalization",flat,observed,"normalized_mode_"+str(m))
        zero[m]=[math.fsum(x*x for x in row)/len(row) for row in normalized[m]]
        scales[m]=math.fsum(zero[m])/8
        need(scales[m]>0 and math.isfinite(scales[m]),"Strictly positive fixed calibration")
    numbers.vector("calibration",[scales[m] for m in range(4)],
                   values(saved,"scales",(4,)),"scales")
    zero_means={}
    for m in range(4):
        ratios=[x/scales[m] for x in zero[m]]
        q0=[math.exp(-x) for x in ratios]
        for key,expected in (("zero_loss_",zero[m]),("zero_normalized_loss_",ratios),("zero_q_",q0)):
            numbers.vector("calibration",expected,values(saved,key+str(m),(8,)),key+str(m))
        mean=math.fsum(q0)/8;zero_means[str(m)]=mean
        numbers.check("calibration",mean,meta["zero_baseline_q_means"][str(m)],"zero_q_mean")
        need(mean+ATOL>=math.exp(-1),"Fixed-baseline Jensen bound")
    need(set(saved)=={"scales"}|{"normalized_mode_"+str(m) for m in (1,2,3)}|
         {p+str(m) for p in ("zero_loss_","zero_normalized_loss_","zero_q_") for m in range(4)},
         "Complete calibration array namespace")
    return tokens,normalized,scales,zero_means

def native_losses(mode,raw,tokens,normalized):
    if mode==0:
        max_prefix=max(map(len,tokens))
        partition=[lse(raw[k*257:(k+1)*257]) for k in range(max_prefix)]
        return [math.fsum(partition[k]-raw[k*257+label] for k,label in enumerate(row))/len(row)
                for row in tokens]
    need(all(-1<=x<=1 for x in raw),"Original bounded nontext raw heads")
    return [math.fsum((x-y)*(x-y) for x,y in zip(raw,row))/len(raw)
            for row in normalized[mode]]

def check_slots(graph,state_rows,logits,rewards,parameters,numbers):
    destinations={(n,a,e):(next_node,leaf) for n,a,e,next_node,leaf in graph["edges"]}
    expected_slots=[];expected_values=[]
    def add(node,field,value,action=-1,edge=-1):
        expected_slots.append({"node":node,"field":field,"action":action,"edge":edge})
        expected_values.append(value)
    for node in sorted(row["key"] for row in state_rows):
        for field,value in (("c",0.),("gamma",1.),("kappa",1.)):
            add(node,field,value)
        for a in range(5):
            add(node,"policy_logits",logits[node][a],a)
            for e in range(1 if a==4 else 2):
                next_node,leaf=destinations[(node,a,e)]
                add(node,"r",0. if next_node is not None else rewards[leaf],a,e)
                add(node,"beta",1. if next_node is not None else 0.,a,e)
                add(node,"kernel_logits",0.,a,e)
    need(len(expected_slots)==315 and graph.get("recursive_slots")==expected_slots,
         "Complete fixed recursive slot binding")
    numbers.vector("recursive_slot_values",expected_values,parameters,"recursive_parameters")

def context_audit(bundle,prefix,position,tokens,normalized,scales,numbers,counters):
    context=CONTEXTS[position];base=prefix+"/contexts/context_%02d"%context
    graph=json_file(bundle,base+"/graph.json")
    scored_graph=json_file(bundle,base+"/scored_graph.json")
    states,modes,leaves,edges=expected_graph()
    need(graph.get("schema")=="stateful-generated-soft-graph-v1"
         and graph.get("states")==states and graph.get("payload_modes")==modes
         and graph.get("terminals")==leaves and graph.get("edges")==edges
         and graph.get("soft_feedback_not_serialized_codec") is True,"Full source-declared soft graph")
    stripped=dict(scored_graph);stripped.pop("recursive_slots",None)
    need(stripped==graph,"Generation/scoring graph identity")
    heads=binary_bundle(bundle,base+"/raw_heads",counters)
    state=binary_bundle(bundle,base+"/state_arrays",counters)
    scored=binary_bundle(bundle,base+"/scored_arrays",counters)
    need(set(heads)=={"payload_%02d"%i for i in range(76)},"All 76 complete raw heads")
    observed_loss=values(scored,"loss",(76,8));observed_q=values(scored,"q",(76,8))
    observed_corrected=values(scored,"corrected",(76,))
    all_q=[];corrected=[]
    for i,mode in enumerate(modes):
        shape=(64,257) if mode==0 else (LENGTHS[mode],)
        raw=values(heads,"payload_%02d"%i,shape,"<f4")
        losses=native_losses(mode,raw,tokens,normalized)
        need(all(x>=0 and math.isfinite(x) for x in losses),"Nonnegative reconstructed losses")
        qs=[math.exp(-x/scales[mode]) for x in losses]
        score=.25+.75*qs[position]-.25*(math.fsum(qs[j] for j in range(8) if j!=position)/7)
        numbers.vector("head_loss",losses,observed_loss[8*i:8*(i+1)],base+"/loss/"+str(i))
        numbers.vector("head_q",qs,observed_q[8*i:8*(i+1)],base+"/q/"+str(i))
        numbers.check("corrected_quality",score,observed_corrected[i],base+"/corrected/"+str(i))
        need(-ATOL<=score<=1+ATOL,"Corrected quality domain")
        all_q.append(qs);corrected.append(score)
    utilities=[];charges=[];rewards=[];modal=[]
    for leaf in leaves:
        qs=[corrected[i] for i in leaf["cache"]]
        utility=math.fsum(qs)/8+min(qs)/2
        charge=fixed_charge(leaf["path"],leaf["depth"])
        utilities.append(utility);charges.append(charge);rewards.append(utility-charge);modal.append(qs)
    numbers.vector("terminal_quality",utilities,values(scored,"terminal_utilities",(73,)),base+"/G")
    need(list(values(scored,"terminal_charges",(73,)))==charges,"Exact dyadic new path prices")
    numbers.vector("terminal_reward",rewards,values(scored,"terminal_rewards",(73,)),base+"/reward")
    logits={row["key"]:values(state,row["key"]+"/floor_logit",(5,)) for row in states}
    log_policy={}
    for node,ls in logits.items():
        z=lse(ls);log_policy[node]=[x-z for x in ls]
        need(all(1/16-ATOL<=math.exp(x)<=3/4+ATOL for x in log_policy[node]),
             "Continuous floor law probability domain")
    logmass=[]
    for leaf in leaves:
        path=leaf["path"];depth=leaf["depth"]
        if depth==0:
            lm=log_policy["root"][4]
        else:
            lm=log_policy["root"][path[0]]-math.log(2)
            lm+=log_policy[child(path)][4 if depth==1 else path[2]]
            if depth==2:lm-=math.log(2)
        logmass.append(lm)
    mass=[math.exp(x) for x in logmass]
    numbers.check("probability_mass",1.,math.fsum(mass),base+"/total_mass")
    exp_terms=[p-r for p,r in zip(logmass,rewards)]
    root=-lse(exp_terms)
    risk=[math.exp(v+root) for v in exp_terms]
    nodes=[root]
    for row in states[1:]:
        key=row["key"];terms=[]
        for leaf,reward in zip(leaves,rewards):
            if leaf["depth"] and child(leaf["path"])==key:
                action=4 if leaf["depth"]==1 else leaf["path"][2]
                lm=log_policy[key][action]-(math.log(2) if leaf["depth"]==2 else 0.)
                terms.append(lm-reward)
        need(len(terms)==9,"Complete child conditional terminal law")
        nodes.append(-lse(terms))
    for key,expected,shape in (("log_mass",logmass,(73,)),("physical_mass",mass,(73,)),
             ("terminal_risk_mass",risk,(73,)),("node_values",nodes,(9,))):
        numbers.vector("law_and_value",expected,values(scored,key,shape),base+"/"+key)
    for key in ("root","recursive_root_value"):
        numbers.check("law_and_value",root,values(scored,key,())[0],base+"/"+key)
    check_slots(scored_graph,states,logits,rewards,
                values(scored,"recursive_parameters",(315,)),numbers)
    required={"loss","q","corrected","terminal_utilities","terminal_charges","terminal_rewards",
              "recursive_parameters","recursive_root_value","root","node_values","log_mass",
              "physical_mass","terminal_risk_mass"}
    need(set(scored)==required,"Complete scored array namespace")
    matrices=[[math.fsum(p*all_q[leaf["cache"][m]][j] for p,leaf in zip(mass,leaves))
               for j in range(8)] for m in range(4)]
    counters["raw_heads_recomputed"]+=76
    counters["all_target_loss_cells_recomputed"]+=608
    counters["terminal_values_recomputed"]+=73
    return {"context":context,"conditional_CE":root,
            "expected_corrected_modal":[math.fsum(p*q[m] for p,q in zip(mass,modal)) for m in range(4)],
            "expected_G":math.fsum(p*g for p,g in zip(mass,utilities)),
            "expected_fee":math.fsum(p*c for p,c in zip(mass,charges)),
            "expected_reward":math.fsum(p*r for p,r in zip(mass,rewards)),
            "calibrated_raw_head_pairing_rows":matrices}

def phase_audit(bundle,prefix,tokens,normalized,scales,numbers,counters):
    rows=[context_audit(bundle,prefix,i,tokens,normalized,scales,numbers,counters) for i in range(8)]
    vals=[r["conditional_CE"] for r in rows]
    mean=math.fsum(vals)/8
    pooled=-lse([-v for v in vals])+math.log(8)
    obj=json_file(bundle,prefix+"/OBJECTIVES.json")
    need(obj.get("schema")=="stateful-conditional-objectives-v1"
         and obj.get("optimized_aggregation")=="mean of eight conditional CE values"
         and obj.get("pooled_is_readonly_diagnostic") is True
         and obj.get("value_comparison_passed") is True,"Frozen objective identity and value gate")
    summary=json_file(bundle,prefix+"/SUMMARY.json")
    schema=("stateful-one-joint-update-result-v1" if prefix=="train"
            else "stateful-after-fixed-soft-evaluation-v1")
    need(summary.get("schema")==schema and summary.get("completed") is True
         and summary.get("context_order")==list(CONTEXTS) and summary.get("objective")==obj,
         "Final phase summary binds the checked objective")
    for key in ("conditional_recursive","conditional_native"):
        numbers.vector("objective_aggregation",vals,obj[key],prefix+"/"+key)
    for key,expected in (("training_J_mean_conditional",mean),("native_mean_conditional",mean),
                         ("pooled_diagnostic_CE",pooled),("pooled_minus_mean",pooled-mean)):
        numbers.check("objective_aggregation",expected,obj[key],prefix+"/"+key)
    need(pooled<=mean+ATOL,"Finite input Jensen ordering")
    pairing={}
    for m in range(4):
        matrix=[r["calibrated_raw_head_pairing_rows"][m] for r in rows]
        diagonal=math.fsum(matrix[i][i] for i in range(8))/8
        off=math.fsum(matrix[i][j] for i in range(8) for j in range(8) if i!=j)/56
        pairing[str(m)]={"diagonal":diagonal,"off_diagonal":off,"advantage":diagonal-off,
                         "matrix":matrix}
    return {"rows":rows,"training_J_mean_conditional":mean,"pooled_diagnostic_CE":pooled,
            "mean_expected_G":math.fsum(r["expected_G"] for r in rows)/8,
            "mean_expected_fee":math.fsum(r["expected_fee"] for r in rows)/8,
            "calibrated_raw_head_pairing":pairing,"final_summary_objective_linked":True},summary

def audit_proxy(bundle,decoded_targets):
    """Read full retained before/after tensors; no candidate or codec import."""
    numbers=Numbers()
    counters={"binary_files":0,"binary_bytes":0,"array_records":0,"numerical_words":0,
              "raw_heads_recomputed":0,"all_target_loss_cells_recomputed":0,
              "terminal_values_recomputed":0}
    tokens,normalized,scales,zero_means=target_panel(bundle,decoded_targets,numbers,counters)
    before,before_summary=phase_audit(bundle,"train",tokens,normalized,scales,numbers,counters)
    after,after_summary=phase_audit(bundle,"train_after",tokens,normalized,scales,numbers,counters)
    for key,expected in (
        ("before_training_J",before["training_J_mean_conditional"]),
        ("after_minus_before_J",after["training_J_mean_conditional"]-before["training_J_mean_conditional"]),
        ("before_pooled_diagnostic",before["pooled_diagnostic_CE"]),
        ("after_minus_before_pooled_diagnostic",after["pooled_diagnostic_CE"]-before["pooled_diagnostic_CE"])):
        numbers.check("final_summary_differences",expected,after_summary[key],key)
    expected_differences=[b["conditional_CE"]-a["conditional_CE"]
                          for a,b in zip(before["rows"],after["rows"])]
    numbers.vector("final_summary_differences",expected_differences,
                   after_summary["conditional_differences"],"all_eight_after_minus_before")
    need(after_summary.get("new_gradients")==0 and after_summary.get("new_updates")==0
         and after_summary.get("selection") is False and after_summary.get("no_grad") is True
         and after_summary.get("negative_differences_preserved") is True,
         "Fixed after-only evaluation declarations")
    return {"schema":"independent-stateful-normalized-proxy-readback-v1","passed":True,
       "saved_records_only":True,"context_order":list(CONTEXTS),
       "numeric_profile":{"absolute":ATOL,"relative":RTOL,
          "scope":"Standard-library reductions versus saved F64 producer values; fixed engineering gate, not rigorous total-rounding enclosure."},
       "counters":counters,"comparisons":numbers.groups,
       "scales":[scales[m] for m in range(4)],"raw_zero_q_means":zero_means,
       "before":before,"after":after,
       "delta_J":after["training_J_mean_conditional"]-before["training_J_mean_conditional"],
       "delta_pooled":after["pooled_diagnostic_CE"]-before["pooled_diagnostic_CE"],
       "scope":{"all_generated_raw_heads_and_all_target_proxy_scores_recomputed":True,
          "actual_codec_quality_or_count16_evaluated_here":False,
          "model_or_head_or_policy_or_physics_forward_reexecuted":False,
          "gradient_reexecuted":False,"new_targets_read_outside_admitted_decoded_panel":False,
          "nonlinear_physics_or_neural_head_inference_independently_reproduced":False,
          "global_model_optimum_or_semantic_gain_claimed":False}}
