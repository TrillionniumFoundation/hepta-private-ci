"""Independent saved-output audit. Never imports or calls the candidate or a filter."""
import argparse
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import io
import itertools
import json
import math
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile

RAW_SHA="5c0e53926ba23dfb3aa65ede49e6ec01255175d46193c7f02017330bc60a171a"
RESULT_SHA="cb1b7c15734f09491a10aa26f1646d7be4d568172b9f4bb54b388667c5b5b0ca"
PROTO_SHA="2961fc720c7f8a27ea98cb674c6f48e62369ee8fe62403d2a76b3b61e5772beb"
BASE_SHA="49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525"
CORE_SHA="522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4"
RULE_SHA=("b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1",
"961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1")
Q=1<<24
D=7372800
U=F(1,1<<53)
WORDS=(Q//4,Q//4+1,Q//2-1,Q//2,Q//2+1,3*Q//4-1,3*Q//4)
N=Counter()
START=time.monotonic()
CPU=time.process_time()

def check(ok,name):
    if not ok:raise AssertionError(name)
    N[name]+=1

def digest(b):return hashlib.sha256(b).hexdigest()

def pairs(rows):
    d={}
    for k,v in rows:
        if k in d:raise ValueError("duplicate JSON key")
        d[k]=v
    return d

def parse(b):
    return json.loads(b,object_pairs_hook=pairs,
        parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))

def canonical(j):return (json.dumps(j,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def same(a,b,name):
    check(canonical(a)==canonical(b),name)

def qhex(q):return [format(q.numerator,"x"),format(q.denominator,"x")]

def q(pair):
    check(type(pair) is list and len(pair)==2 and all(type(x)is str for x in pair),"rational_pair_shape")
    a,b=(int(x,16) for x in pair)
    check(b>0 and max(abs(a).bit_length(),b.bit_length())<=131072,"rational_bit_domain")
    value=F(a,b)
    check(qhex(value)==pair,"rational_reduced_canonical")
    return value

def down(x):return F((x.numerator<<128)//x.denominator,1<<128)
def up(x):return F(-((-x.numerator<<128)//x.denominator),1<<128)

def interval(lo,hi):
    return {"lower":qhex(down(lo)),"upper":qhex(up(hi)),
        "relative_error_upper":qhex(up(max(F(),1-lo,hi-1)))}

def real_word(b):
    check(type(b)is int and 0<=b<1<<64 and b>>63==0 and 1<=((b>>52)&2047)<=2046,
        "positive_normal_word")
    return F.from_float(struct.unpack("<d",struct.pack("<Q",b))[0])

def rne(x):return struct.unpack("<Q",struct.pack("<d",float(x)))[0]

def lam_density(l,h):return 2*(1-l)+4*(2*l-1)*h

def rule_rows(obj,axis,nodes,weights):
    same(obj["config"],{"alpha":1,"beta":1,"nodes":33,"root_bits":256,
        "side":"upper" if axis==0 else "lower"},"rule_config")
    check(len(obj["nodes"])==33,"rule_node_count")
    prev=F(1,2) if axis==0 else F()
    result=[]
    for i,row in enumerate(obj["nodes"]):
        lo,hi=map(q,row["root"]);wl,wu=map(q,row["weight"])
        x,w=real_word(nodes[i]),real_word(weights[i])
        check(row["ordinal"]==i+1 and prev<lo<=hi and 0<wl<=wu,"rule_interval_order")
        check(rne(F.from_float(float.fromhex(row["f64_node_hex"])))==nodes[i] and
              rne(F.from_float(float.fromhex(row["f64_weight_hex"])))==weights[i],
              "rule_literal_identity")
        result.append((lo,hi,wl,wu,x,w));prev=hi
    return result

def axis(rows,lam=None,rounded=None,universal=False):
    cl=wl=F(1);cu=wu=F(1)
    for i,(xl,xu,wlo,whi,x,w) in enumerate(rows):
        cl=min(cl,x/xu,(1-x)/(1-xl));cu=max(cu,x/xl,(1-x)/(1-xu))
        if universal:
            possibilities=[w*lam_density(l,x)/(v*lam_density(l,y))
                for l in (F(1,4),F(3,4)) for y in (xl,xu) for v in (wlo,whi)]
            wl=min(wl,min(possibilities)*(1-U));wu=max(wu,max(possibilities)*(1+U))
        elif lam is not None:
            gl,gu=sorted((lam_density(lam,xl),lam_density(lam,xu)))
            wl=min(wl,rounded[i]/(whi*gu));wu=max(wu,rounded[i]/(wlo*gl))
        else:
            wl=min(wl,w/whi);wu=max(wu,w/wlo)
    return (down(cl),up(cu),down(wl),up(wu))

def factors(p,h,t,pp=0,hp=0):
    return (p[2]*h[2]*p[0]**(t+pp)*h[0]**(max(0,t-1)+hp),
            p[3]*h[3]*p[1]**(t+pp)*h[1]**(max(0,t-1)+hp))

def conditional(p,h,t,pp=0,hp=0,future=0):
    nl,nu=factors(p,h,t+future,pp,hp);dl,du=factors(p,h,t)
    return nl/du,nu/dl

def machine(t):
    def pair(a,b):return ((1-U)**a/(1+U)**b,(1+U)**a/(1-U)**b)
    if not t:return {"posterior":pair(2,12),"cumulative":(F(1),F(1)),"before":(F(1),F(1))}
    return {"posterior":pair(7*t+12,7*t+23),"cumulative":pair(7*t+11,13),
        "before":pair(16,12) if t==1 else pair(7*t+22,7*t+16)}

def check_bound(row,p,h,t,W=None):
    check(row["t"]==t,"bound_cursor")
    pl,pu=factors(p,h,t);wl,wu=factors(p,h,0)
    if W is not None:wl=wu=W
    same(row["raw_prior_sum_interval"],[qhex(wl),qhex(wu)],"raw_W_exact")
    ev=(pl/wu,pu/wl) if t else (F(1),F(1))
    same(row["exact_grid_evidence"],interval(*ev),"evidence_outward_bound")
    named={}
    for name,pp,hp,f in (("terminal_sign_posterior",0,0,0),("mean_p",1,0,0),
        ("mean_h",0,1,0),("cross_p_h",1,1,0),("next_forecast",0,0,1)):
        lo,hi=conditional(p,h,t,pp,hp,f)
        obj=interval(lo,hi);obj["numerator_degrees"]=[t+f+pp,max(0,t+f-1)+1+hp]
        check(max(obj["numerator_degrees"])<=65,"degree_65_named_functions")
        named[name]=obj
    same(row["exact_grid_positive_functionals"],named,"named_function_bounds")
    ep,eh,ec=[q(named[k]["relative_error_upper"]) for k in ("mean_p","mean_h","cross_p_h")]
    same(row["exact_grid_covariance_absolute_error_upper"],qhex(up(ec+ep+eh+ep*eh)),"covariance_absolute_bound")
    m=machine(t);lo,hi=conditional(p,h,t)
    expected={
        "stored_terminal_sign_mass_exact_sum":interval(lo*m["posterior"][0],hi*m["posterior"][1]),
        "continuous_comparison_subset":"one terminal sign across all p/h nodes; not arbitrary parameter/grid subsets",
        "external_RNE_cumulative_evidence":interval(ev[0]*m["cumulative"][0],ev[1]*m["cumulative"][1]),
        "finite_grid_state_relative_and_L1":interval(*m["posterior"]),
        "includes_host_readout_rounding":False,"native_executed_here":False,
        "assumes_source_RNE_and_verified_positive_domain":True}
    if t:
        fl,fu=conditional(p,h,t-1,future=1)
        expected["offset136_before_most_recent_observation"]=interval(fl*m["before"][0],fu*m["before"][1])
    else:expected["offset136_before_most_recent_observation"]=interval(F(1),F(1))
    same(row["conditional_source_RNE"],expected,"source_RNE_composed_bounds")
    check(row["next_forecast_after_t_is_not_offset136_at_t"] is True and
        row["native_65th_step_available"] is False and row["continuous_parameter_TV_claim"] is False,
        "bound_scope_flags")

@lru_cache(None)
def integral_power(r,s,upper):
    # Independent monomial expansion, unlike candidate positive binomial-tail integral.
    lo,hi=(F(1,2),F(1)) if upper else (F(),F(1,2))
    return sum(((-1)**j*math.comb(s,j)*(hi**(r+j+1)-lo**(r+j+1))/F(r+j+1)
        for j in range(s+1)),F())

@lru_cache(None)
def p_moment(c,f):return 2*integral_power(c,f,True)

@lru_cache(None)
def h_moment(f,s):
    x=integral_power(f,s,False);y=integral_power(f+1,s,False)
    return 4*x-8*y,8*y

def continuous(table,lam,pp=0,hp=0,sign=False):
    total=F()
    for (f,c,z),n in table.items():
        if sign and z!=1:continue
        a,b=h_moment(f+hp,4-f)
        total+=F(n,2)*p_moment(c+pp,5-c)*((1-lam)*a+lam*b)
    return total

def check_all(archive,entry,outer,controls):
    raw=archive.read_bytes()
    check(len(raw)==4645217 and digest(raw)==RAW_SHA,"original_RAW_identity")
    for obj in (entry,outer):
        check(obj["exit_code_candidate"]==0 and obj["failure"] is None,"original_process_zero")
    status=parse(controls["items"]["run_status03"]["content"][0]["text"])
    check(status["state"]=="succeeded" and status["exit_code"]==0 and
          status["output_complete"] is True and status["output_durable"] is True and
          status["timed_out"] is False,"authoritative_controller_zero")
    streams=parse(controls["items"]["run_read03"]["content"][0]["text"])
    check(streams["stdout"]["eof"] is True and streams["stderr"]["eof"] is True and
          streams["stderr"]["size"]==0,"original_streams_complete")
    provider=parse(streams["stdout"]["text"])
    receipt=provider["cloud_receipt"]
    check(provider["state"]=="succeeded" and provider["submit_attempts"]==1 and
          receipt["exit_code"]==0 and receipt["cloud_execution_stopped"] is True and
          receipt["cloud_process_group_alive"] is False,"authoritative_provider_zero")
    check(provider["artifacts"]["D5_GAUSSIAN_MAPPING_RAW.zip"]["sha256"]==RAW_SHA,"provider_original_RAW_pin")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();check(len(names)==60 and len(set(names))==60 and z.testzip() is None,"ZIP_CRC_namespace")
        idx=parse(z.read("OUTER_MEMBERS.json"));items=idx["files"]
        check(len(items)==59 and set(names)=={r["path"] for r in items}|{"OUTER_MEMBERS.json"},"ZIP_manifest_closed")
        for row in items:
            p=PurePosixPath(row["path"]);check(not p.is_absolute() and ".." not in p.parts,"safe_member_path")
            b=z.read(row["path"]);check(len(b)==row["bytes"] and digest(b)==row["sha256"],"all_original_member_bytes")
        check(idx["primary_success_validated"] is True and not any(PurePosixPath(n).name=="FAILURE.json" for n in names),"original_no_failure")
        proto_raw=z.read("frozen/PROTOCOL_R2.json");proto=parse(proto_raw)
        rraw=z.read("frozen/attempt_r0/RESULT.json");result=parse(rraw)
        check(digest(proto_raw)==PROTO_SHA and digest(rraw)==RESULT_SHA,"protocol_RESULT_identity")
        check(result["status"]=="passed" and result["protocol_sha256"]==PROTO_SHA,"saved_status_protocol")
        closed=parse(z.read("frozen/attempt_r0/CLOSED.json"))
        same(result["frozen_files"],proto["files"],"result_source_identity")
        same(closed["source_before"],closed["source_after"],"source_before_after")
        same(closed["source_after"],proto["files"],"source_protocol_identity")
        for n,v in proto["files"].items():
            b=z.read("frozen/"+n);check(len(b)==v["bytes"] and digest(b)==v["sha256"],"frozen_source_bytes")
        expected_out={"frozen/attempt_r0/"+x["path"] for x in closed["files"]}|{"frozen/attempt_r0/CLOSED.json"}
        check(expected_out=={n for n in names if n.startswith("frozen/attempt_r0/")} and len(expected_out)==16,"scientific_output_closed")
        for row in closed["files"]:
            b=z.read("frozen/attempt_r0/"+row["path"]);check(len(b)==row["bytes"] and digest(b)==row["sha256"],"output_original_bytes")
        base=z.read("frozen/inputs/base_model.bin")
        check(len(base)==1712 and digest(base)==BASE_SHA,"original_full_base")
        words=[struct.unpack_from("<33Q",base,k) for k in (128,392,656,920,1184,1448)]
        values=[[real_word(w) for w in arr] for arr in words]
        p,pc,h,hc,wp,wh=values
        rules=[]
        for axis_index,name in enumerate(("RULE_uniform_upper_n33.json","RULE_uniform_lower_n33.json")):
            b=z.read("frozen/inputs/"+name);check(digest(b)==RULE_SHA[axis_index],"original_rule_hash")
            rules.append(rule_rows(parse(b),axis_index,words[axis_index*2],words[4+axis_index]))
        same(result["lambda_q24_words"],list(WORDS),"seven_lambda_words")
        check(len(result["rule_literal_checks"])==66,"saved_rule_count")
        for rr in result["rule_literal_checks"]:
            a,i=rr["axis"],rr["ordinal"]
            check(rr["node_bits"]==words[2*a][i] and rr["weight_bits"]==words[4+a][i],"saved_rule_literals")
        check(len(result["complement_rounding"])==66,"complement_count")
        for rr in result["complement_rounding"]:
            a,i=rr["axis"],rr["ordinal"];x=values[2*a][i];b=words[2*a+1][i]
            check(rr["bits"]==b==rne(1-x),"complement_RNE")
            check(q(rr["exact_difference"])==real_word(b)-(1-x),"complement_difference")
        for rr in result["universal_lambda_weight_endpoints"]:
            i=rr["ordinal"];l=q(rr["lambda_value"])
            check(l in (F(1,4),F(3,4)) and rr["rounded_word"]==rne(wh[i]*lam_density(l,h[i])),"universal_endpoint_RNE")
        check(len(result["universal_lambda_weight_endpoints"])==66,"universal_endpoint_count")
        pb=axis(rules[0]);hb=axis(rules[1],universal=True)
        check(len(result["universal_positive_bounds"])==65,"all_universal_cursors")
        for t,row in enumerate(result["universal_positive_bounds"]):
            check_bound(row,pb,hb,t)
            m=machine(t)
            for k,bits in (("posterior",43),("cumulative",44),("before",43)):
                lo,hi=m[k]
                check(max(1-lo,hi-1)<F(1,1<<bits),"source_RNE_threshold")
        support=parse(z.read("frozen/inputs/SUPPORT.json"))
        check(support["D5"]==D and len(support["histories"])==32,"original_D5_domain")
        tables=[]
        for j,row in enumerate(support["histories"]):
            xs=tuple(1 if j&(1<<(4-k)) else -1 for k in range(5))
            check(row["history"]==list(xs),"original_observation_order")
            tab=Counter()
            for hidden in itertools.product((-1,1),repeat=5):
                f=sum(a!=b for a,b in zip(hidden,hidden[1:]))
                c=sum(a==b for a,b in zip(xs,hidden))
                tab[f,c,hidden[-1]]+=1
            check(sum(tab.values())==32,"independent_hidden_path_count")
            av,bv=continuous(tab,F()),continuous(tab,F(1))
            check(av==F(row["units"][0],D) and bv==F(row["units"][1],D),"independent_component_integrals")
            expected={"index":j,"history":list(xs),"A_units":row["units"][0],"B_units":row["units"][1],"hidden_paths":32}
            same(result["original_component_law"][j],expected,"saved_original_components")
            tables.append(tab)
        expected_maps=[{"cursor":t,"lexicographic_word":j,
            "native_history_word":sum(((j>>(t-1-k))&1)<<k for k in range(t))}
            for t in range(6) for j in range(1<<t)]
        same(result["history_bit_mappings"],expected_maps,"history_bit_mapping_all")
        P={(c,pp):sum((w*x**(c+pp)*(1-x)**(5-c) for w,x in zip(wp,p)),F())
            for c in range(6) for pp in (0,1)}
        max_errors={k:F() for k in ("probability","latent_plus","mean_p","mean_h","cross_p_h","prefix","next_observation")}
        model_records=[]
        check(len(result["models"])==len(result["specific_T5_bounds"])==7,"seven_saved_models")
        check(len(result["T5_positive_functionals"])==224 and len(result["prefix_evidences"])==441 and len(result["conditional_observation_edges"])==434,"complete_saved_record_counts")
        allrows={(r["lambda_word"],r["history_index"]):r for r in result["T5_positive_functionals"]}
        prefixrows={(r["lambda_word"],r["cursor"],r["prefix"]):r for r in result["prefix_evidences"]}
        edgerows={(r["lambda_word"],r["cursor"],r["prefix"],r["observation"]):r for r in result["conditional_observation_edges"]}
        check(len(allrows)==224 and len(prefixrows)==441 and len(edgerows)==434,"unique_saved_record_identities")
        for m,word in enumerate(WORDS):
            l=F(word,Q);name="model_lambda_q24_"+str(word)+".bin"
            mb=z.read("frozen/attempt_r0/"+name)
            desc=parse(z.read("frozen/attempt_r0/"+name+".json"))
            check(len(mb)==1712 and mb[:32]==base[:32] and mb[64:1448]==base[64:1448],"five_arrays_fixed")
            new_words=struct.unpack_from("<33Q",mb,1448);weights=[real_word(v) for v in new_words]
            for i,newword in enumerate(new_words):
                check(newword==rne(wh[i]*lam_density(l,h[i])),"all_new_weight_RNE")
            zero=bytearray(mb);zero[32:64]=b"\0"*32
            tag=hashlib.sha256(b"hepta.d5-hazard.fresh-gaussian-model.r0\0"+
                b"d5-hazard-uniform33-fresh-seed-r0\0"+struct.pack("<Q",word)+
                bytes.fromhex(BASE_SHA)+bytes.fromhex(CORE_SHA)+bytes(zero)).digest()
            check(mb[32:64]==tag,"full_payload_recipe_tag")
            wanted={"schema":"hepta.d5-gaussian.new-model-descriptor.r0",
                "profile":"d5-hazard-uniform33-fresh-seed-r0","lambda_q24_word":word,
                "lambda_denominator":Q,"model_bytes":1712,"full_model_sha256":digest(mb),
                "opaque_model_tag_hex":tag.hex(),"base_full_model_sha256":BASE_SHA,
                "core_source_sha256":CORE_SHA,"basis_rule_sha256":list(RULE_SHA),
                "weight_recipe":"RN64_exact_fraction(base_wh * rho_lambda(h_literal) / 2)",
                "float_weights_renormalized":False,"requested_initial_cursor":0,
                "native_history_bit_order":"first_observation_is_least_significant_bit",
                "new_task_seed_only":True,"owner_authority_granted":False,
                "native_execution_qualified_by_constructor":False}
            same(desc,wanted,"typed_descriptor_full")
            same(result["models"][m],desc,"result_descriptor_full")
            if word==Q//2:check(mb[128:]==base[128:] and mb[32:64]!=base[32:64],"uniform_body_new_tag")
            W=sum(wp,F())*sum(weights,F());specific=axis(rules[1],lam=l,rounded=weights)
            check_bound(result["specific_T5_bounds"][m],pb,specific,5,W)
            H={(f,hp):sum((w*x**(f+hp)*(1-x)**(4-f) for w,x in zip(weights,h)),F())
                for f in range(5) for hp in (0,1)}
            def grid(tab,pp=0,hp=0,sign=False):
                return sum((F(n,2)*P[c,pp]*H[f,hp] for (f,c,s),n in tab.items() if not sign or s==1),F())/W
            ep=[];gp=[]
            for j,tab in enumerate(tables):
                row=allrows[word,j];a=continuous(tab,l);b=grid(tab)
                check(q(row["exact_probability"])==a and q(row["exact_grid_probability"])==b,"exact_full_word_saved_values")
                check(q(row["probability_ratio"])==b/a,"saved_full_word_ratio")
                lo,hi=factors(pb,specific,5)
                check(lo/W<=b/a<=hi/W,"full_word_ratio_bound")
                ep.append(a);gp.append(b);max_errors["probability"]=max(max_errors["probability"],abs(a-b))
                for key,pp,hp,sign in (("latent_plus",0,0,True),("mean_p",1,0,False),("mean_h",0,1,False),("cross_p_h",1,1,False)):
                    er=continuous(tab,l,pp,hp,sign)/a;gr=grid(tab,pp,hp,sign)/b
                    frow=row["positive_functionals"][key]
                    check(q(frow["exact"])==er and q(frow["exact_grid"])==gr and q(frow["ratio"])==gr/er,
                        "exact_named_function_saved_values")
                    lo,hi=conditional(pb,specific,5,pp,hp)
                    check(lo<=gr/er<=hi,"named_positive_ratio_bound")
                    max_errors[key]=max(max_errors[key],abs(er-gr))
            check(sum(ep,F())==sum(gp,F())==1,"both_full_word_laws_normalized")
            e={(t,j):sum(ep[j<<(5-t):(j+1)<<(5-t)],F()) for t in range(6) for j in range(1<<t)}
            g={(t,j):sum(gp[j<<(5-t):(j+1)<<(5-t)],F()) for t in range(6) for j in range(1<<t)}
            for (t,j),ev in e.items():
                pr=prefixrows[word,t,j];gv=g[t,j]
                check(q(pr["exact"])==ev and q(pr["exact_grid"])==gv,"all_prefix_sums")
                max_errors["prefix"]=max(max_errors["prefix"],abs(ev-gv))
                if t<5:
                    for bit in (0,1):
                        ar=e[t+1,2*j+bit]/ev;br=g[t+1,2*j+bit]/gv
                        rr=edgerows[word,t,j,bit]
                        check(q(rr["exact"])==ar and q(rr["exact_grid"])==br,"all_causal_next_ratios")
                        lo,hi=conditional(pb,specific,t,future=1)
                        check(lo<=br/ar<=hi,"next_ratio_bound")
                        max_errors["next_observation"]=max(max_errors["next_observation"],abs(ar-br))
            model_records.append({"lambda_q24_word":word,"full_model_sha256":digest(mb),"opaque_model_tag_hex":tag.hex(),"raw_weight_sum":qhex(W)})
        expected_rejections=(["lambda_domain_"+str(i) for i in range(10)]+["full_base_identity_"+str(i) for i in range(4)]+
            ["full_payload_byte_"+str(i) for i in (0,8,16,24,32,64,96,128,392,656,920,1184,1448,1711)]+
            ["descriptor_"+k for k in ("lambda_q24_word","full_model_sha256","owner_authority_granted","requested_initial_cursor")]+
            ["descriptor_exact_type_"+k for k in ("new_task_seed_only","owner_authority_granted","lambda_q24_word")]+
            ["degree65_"+k for k in ("p_power","h_power","future")]+["history_domain_"+str(i) for i in range(4)])
        same(result["rejections"],[{"name":n,"exception_type":"ValueError"} for n in expected_rejections],"saved_42_rejections_no_rerun")
        same(result["counts"],proto["expected_counts"],"all_frozen_counts")
        check(result["additional_exact_source_RNE_threshold_comparisons"]==195,"additional_threshold_count")
        check(result["scope"]["candidate_model_construction"] is True and all(result["scope"][k] is False for k in
            ("native_float_recurrence_executed","owner_adoption","new_task_authority","real_task_gain_claim",
             "old_worker_qualification_inherited","parameter_space_total_variation_claim")),"scientific_scope")
        return {"schema":"hepta.d5-gaussian.saved-independent-review.r0","status":"passed",
            "original_archive":{"bytes":len(raw),"sha256":digest(raw)},"original_RESULT":{"bytes":len(rraw),"sha256":digest(rraw)},
            "original_protocol_sha256":PROTO_SHA,"original_counts":result["counts"],"models":model_records,
            "observed_max_absolute_errors":{k:{"upper_dyadic128":qhex(up(v)),"display_approx":float(v)} for k,v in max_errors.items()},
            "universal_T5":result["universal_positive_bounds"][5],"universal_T64":result["universal_positive_bounds"][64],
            "original_execution":{"controller_exit":0,"provider_exit":0,"provider_stopped":True,"provider_group_alive":False,
                "entry_exit":entry["exit_code_candidate"],"outer_exit":outer["exit_code_candidate"],
                "candidate_process_exit":outer["child"]["returncode"],"driver_entered":outer["qualification"]["driver_entered"],
                "driver_returned":outer["qualification"]["driver_returned"],"provider_elapsed_seconds":receipt["finished_at"]-receipt["started_at"],
                "CPU_before_result_seconds":result["CPU_before_result_seconds"],
                "elapsed_before_result_seconds":result["elapsed_before_result_seconds"],"max_RSS_KiB":result["max_RSS_KiB"]},
            "scope":{"candidate_imports":0,"candidate_calls":0,"new_models_constructed":0,"filter_steps":0,
                "native_calls":0,"new_observations":0,"fitting_calls":0,
                "independent_fixed_polynomial_integrals_and_existing_payload_RNE_checked":True,
                "source_RNE_bound_is_conditional_not_native_qualification":True,
                "rejection_records_read_without_reexecuting_rejections":True,
                "original_rule_root_isolation_auditor_reexecuted":False,
                "no_parameter_TV_or_arbitrary_subset_bound":True},
            "checks":dict(N),"total_checks":sum(N.values())}

def write(path,b):
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    check(path.read_bytes()==b,"readback_written_review")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--archive",required=True)
    ap.add_argument("--entry",required=True)
    ap.add_argument("--outer",required=True)
    ap.add_argument("--controls",required=True)
    ap.add_argument("--output",required=True)
    a=ap.parse_args();out=Path(a.output);out.mkdir(mode=0o700)
    resource.setrlimit(resource.RLIMIT_CPU,(40,45))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    signal.signal(signal.SIGALRM,lambda s,f:(_ for _ in ()).throw(TimeoutError("60 second audit budget")))
    signal.alarm(60)
    code=Path(__file__).read_bytes()
    before={str(p):digest(p.read_bytes()) for p in map(Path,(a.archive,a.entry,a.outer,a.controls))}
    try:
        result=check_all(Path(a.archive),parse(Path(a.entry).read_bytes()),parse(Path(a.outer).read_bytes()),parse(Path(a.controls).read_bytes()))
        check(before=={str(p):digest(p.read_bytes()) for p in map(Path,(a.archive,a.entry,a.outer,a.controls))},"all_inputs_unchanged")
        check(Path(__file__).read_bytes()==code,"reader_source_unchanged")
        result["reader_sha256"]=digest(code)
        result["review_CPU_seconds_before_result"]=time.process_time()-CPU
        result["review_wall_seconds_before_result"]=time.monotonic()-START
        result["checks"]=dict(N);result["total_checks"]=sum(N.values())
        write(out/"SAVED_REVIEW_RESULT_R0.json",canonical(result))
        b=(out/"SAVED_REVIEW_RESULT_R0.json").read_bytes()
        write(out/"CLOSED.json",canonical({"result":{"bytes":len(b),"sha256":digest(b)},"reader_sha256":digest(code),"inputs_before":before,"inputs_after":before,"actual_outer_zero_required":True}))
        fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
        check(time.monotonic()-START<60 and time.process_time()-CPU<40,"final_audit_budget")
        signal.alarm(0)
        print(json.dumps({"status":"passed","total_checks":result["total_checks"],"RESULT":{"bytes":len(b),"sha256":digest(b)},"scope":result["scope"]},sort_keys=True))
    except BaseException as e:
        if not (out/"FAILURE.json").exists():write(out/"FAILURE.json",canonical({"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc(),"checks":dict(N)}))
        raise

if __name__=="__main__":main()
