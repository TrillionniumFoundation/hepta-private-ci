"""Post hoc exact attribution for the two accepted, fixed P/P+ candidates.
No search, edited checkpoint output, neural forward, policy-value DP, or training.
Two forward path-weight passes explain already stored value differences.
"""
import sys
import time
ENTRY = time.monotonic()
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import traceback
from fractions import Fraction as F

ENTRY_CHILD_USAGE = resource.getrusage(resource.RUSAGE_CHILDREN)
ENTRY_CHILD_CPU = ENTRY_CHILD_USAGE.ru_utime + ENTRY_CHILD_USAGE.ru_stime

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def unique(pairs):
    out = {}
    for k,v in pairs:
        need(k not in out, "duplicate JSON key")
        out[k] = v
    return out

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def exact_word(w):
    e = (w >> 52) & 2047
    need(e != 2047, "finite F64 word")
    m = w & ((1 << 52)-1)
    k = -1074 if e == 0 else e - 1075
    if e: m |= 1 << 52
    if w >> 63: m = -m
    return F(m << k) if k >= 0 else F(m,1 << -k)

def word(x):
    need(type(x) is float and math.isfinite(x), "typed finite F64")
    return struct.unpack("<Q",struct.pack("<d",x))[0]

def exact_float(x):
    return exact_word(word(x))

def ratio(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}

def dyadic(x):
    if not x: return {"coefficient_hex":"0","exponent":0}
    n,d = x.numerator,x.denominator
    need(d & (d-1) == 0, "dyadic result")
    k = (abs(n) & -abs(n)).bit_length()-1
    return {"coefficient_hex":("-" if n<0 else "")+format(abs(n)>>k,"x"),
            "exponent":k-(d.bit_length()-1)}

def unscalar(x):
    need(set(x)=={"coefficient_hex","exponent"}, "exact scalar schema")
    n,k = int(x["coefficient_hex"],16),x["exponent"]
    return F(n << k) if k >= 0 else F(n,1 << -k)

def typed(a,b):
    if type(a) is not type(b): return False
    if type(a) is float: return word(a)==word(b)
    if type(a) is list: return len(a)==len(b) and all(typed(x,y) for x,y in zip(a,b))
    if type(a) is dict: return set(a)==set(b) and all(typed(a[k],b[k]) for k in a)
    return a==b

def stable_read(path, expected):
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(path,flags)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1, "regular unique input")
        chunks=[]
        while True:
            b=os.read(fd,1<<20)
            if not b: break
            chunks.append(b)
        raw=b"".join(chunks)
        after=os.fstat(fd)
        current=os.stat(path,follow_symlinks=False)
        signature=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(signature(before)==signature(after)==signature(current), "changed input")
        need(pin(raw)==expected,"complete input pin")
        return raw, {"path":str(path),"version":list(signature(after)),**pin(raw)}
    finally: os.close(fd)

def save(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    need(len(raw)<=3*(1<<20),"fixed complete report cap")
    with path.open("xb") as f:
        need(f.write(raw)==len(raw),"complete output")
        f.flush();os.fsync(f.fileno())
    need(path.read_bytes()==raw,"complete output readback")
    return pin(raw)

def head(model):
    net=model["network"]
    need(len(net["w2"])==len(net["b2"])==4 and all(len(x)==48 for x in net["w2"]),"fixed 4x49 head")
    return [word(v) for r,b in zip(net["w2"],net["b2"]) for v in [*r,b]]

def timeout(signum,frame):
    raise TimeoutError("fixed posthoc attribution watchdog")

def main():
    need(sys.flags.optimize==0 and len(sys.argv)==3,"frozen unoptimized invocation")
    protocol_path=Path(sys.argv[1])
    protocol_raw=protocol_path.read_bytes()
    need(sha(protocol_raw)==sys.argv[2],"protocol SHA")
    p=parse(protocol_raw)
    need(p["status"]=="FROZEN_POSTHOC_EXISTING_CANDIDATES","frozen scope")
    need(pin(Path(__file__).read_bytes())==p["source"],"exact source pin")
    need(Path(sys.executable).resolve()==Path(p["python"]["path"]),"actual Python")
    need(pin(Path(sys.executable).read_bytes())==p["python"]["pin"],"Python complete pin")
    resource.setrlimit(resource.RLIMIT_CPU,(4,5))
    resource.setrlimit(resource.RLIMIT_AS,(384*(1<<20),384*(1<<20)))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.signal(signal.SIGALRM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(0.001,19-(time.monotonic()-ENTRY)))
    out=protocol_path.parent/"actual_v1"
    out_owned=False
    reserve=out/"RECEIPT_RESERVE.bin"
    reserve_owned=False
    result={"status":"FAILED_RETAINED","complete":False,"protocol_sha256":sha(protocol_raw),
            "new_neural_forward":0,"new_policy_value_DP":0,"new_QR":0,"new_training":0,
            "new_graphs":0,"new_model_files":0,"hypotheses_chosen_after_original_results":True,
            "population_inference":False,"method_quality_or_optimality_claim":False}
    failure=None
    try:
        out.mkdir()
        out_owned=True
        with reserve.open("xb") as f:
            reserve_owned=True
            f.write(hashlib.shake_256(b"hepta.posthoc.q147.attribution").digest(1<<20))
            f.flush();os.fsync(f.fileno())
        blobs={};bindings=[]
        for name,spec in p["inputs"].items():
            b,binding=stable_read(Path(spec["path"]),spec["pin"])
            blobs[name]=b;bindings.append(binding)
        parent=parse(blobs["parent"]);base=head(parent)
        overall=parse(blobs["original_result"])
        need(overall["accepted_candidates"]==2 and overall["protocol_sha256"]==p["original_protocol_sha256"],"bound successful original result")
        radius=sum((exact_word(w)**2 for w in base[:147]),F(0))/4
        data={"scope":{"description":"Post hoc exact attribution of both already accepted fixed candidates",
                       "frozen_scope":p["fixed_scope"],"population_inference":False,
                       "new_neural_forward":0,"new_policy_value_DP":0,"new_QR":0,
                       "new_training":0,"new_model_files":0},"input_bindings":bindings,"worlds":[]}
        work={"coordinate_squared_products":147,"linear_attribution_products":0,
              "common_attribution_products":0,"contrast_attribution_products":0,
              "gap_feature_products":0,"bellman_edge_products":0,
              "path_weight_passes":0,"path_states_inspected":0,"path_edges_propagated":0,
              "gross_terminal_products":0,"fee_edge_products":0,"pdi_products":0}
        for world,count in (("IID_000",803),("IID_001",510)):
            report=parse(blobs[world+"/report"])
            final_raw=bytes.fromhex(report["final_checkpoint_hex"])
            old_result=next(x for x in overall["worlds"] if x["world"]==world)
            need(report["accepted"] is True and sha(final_raw)==report["final_sha256"]==old_result["candidate_sha256"],"exact accepted candidate")
            model=parse(final_raw);edited=head(model)
            protected=copy.deepcopy(model)
            protected["network"]["w2"][:3]=copy.deepcopy(parent["network"]["w2"][:3])
            protected["network"]["b2"][:3]=parent["network"]["b2"][:3]
            need(typed(protected,parent) and edited[147:]==base[147:],"all protected parameters and typed semantics")
            delta=[exact_word(b)-exact_word(a) for a,b in zip(base[:147],edited[:147])]
            common=[sum((delta[a*49+j] for a in range(3)),F(0))/3 for j in range(49)]
            contrast=[[delta[a*49+j]-common[j] for j in range(49)] for a in range(3)]
            d2=sum((x*x for x in delta),F(0))
            c2=3*sum((x*x for x in common),F(0))
            r2=sum((x*x for row in contrast for x in row),F(0))
            work["coordinate_squared_products"]+=147+49+147
            need(d2==c2+r2 and d2==unscalar(old_result["exact_budget"]["distance"]) and d2<=radius,"exact orthogonal norm identity and old budget")
            need(all(sum((contrast[a][j] for a in range(3)),F(0))==0 for j in range(49)),"zero-sum contrast")
            graph=parse(blobs[world+"/graph"])
            hidden=list(struct.iter_unpack("<49Q",blobs[world+"/hidden"]))
            original_actions=list(struct.unpack("<"+"q"*count,blobs[world+"/actions"]))
            scores=list(struct.iter_unpack("<6Q",blobs[world+"/scores"]))
            vals=parse(blobs[world+"/values"])
            before=[unscalar(x) for x in vals["parent"]]
            after=[unscalar(x) for x in vals["candidate"]]
            gate=report["composed"]["transaction"]["gate"]
            pa,ca=gate["parent_actions"],gate["candidate_actions"]
            need(len(graph["states"])==len(hidden)==len(before)==len(after)==len(pa)==len(ca)==count,"full fixed graph extent")
            need(pa==original_actions and all(graph["masks"][i][a] for i,a in enumerate(ca)),"stored policies")
            need(sorted(graph["order"])==list(range(count)),"complete topological order")
            pos={s:i for i,s in enumerate(graph["order"])}
            root=graph["initial"]
            advantages=[]
            for i,a in enumerate(ca):
                if a in (0,4,5):
                    q=exact_float(graph["terminal"][i][a])
                else:
                    q=F(0)
                    for probability,nxt,fee in graph["edges"][i][a-1]:
                        need(pos[nxt]>pos[i],"DAG order")
                        probability_exact=exact_float(probability)
                        need(probability_exact>=0,"nonnegative original selected-edge mass")
                        q+=probability_exact*(before[nxt]-exact_float(fee))
                        work["bellman_edge_products"]+=1
                adv=q-before[i]
                need(adv>=0,"original sufficient family one-step advantage")
                if a==pa[i]:need(adv==0,"unchanged policy Bellman identity")
                advantages.append(adv)
            occupancy=[F(0)]*count;occupancy[root]=F(1)
            gross=fees=F(0)
            for i in graph["order"]:
                work["path_states_inspected"]+=1
                a=ca[i];weight=occupancy[i]
                if a in (0,4,5):
                    gross+=weight*exact_float(graph["terminal"][i][a]);work["gross_terminal_products"]+=1
                else:
                    for probability,nxt,fee in graph["edges"][i][a-1]:
                        probability_exact=exact_float(probability)
                        need(probability_exact>=0,"nonnegative original path weight")
                        weighted=weight*probability_exact
                        occupancy[nxt]+=weighted
                        fees+=weighted*exact_float(fee)
                        work["path_edges_propagated"]+=1;work["fee_edge_products"]+=1
            work["path_weight_passes"]+=1
            attribution=[d*a for d,a in zip(occupancy,advantages)]
            work["pdi_products"]+=count
            gain=after[root]-before[root]
            need(sum(attribution,F(0))==gain==unscalar(old_result["root_gain"]),"exact occupancy-advantage identity")
            need(gross-fees==after[root],"exact root gross minus fees")
            changed=[]
            for i,(a,b) in enumerate(zip(pa,ca)):
                if a==b:continue
                hs=[exact_word(w) for w in hidden[i]]
                increments=[sum((hs[j]*delta[k*49+j] for j in range(49)),F(0)) for k in range(3)]
                cc=sum((hs[j]*common[j] for j in range(49)),F(0))
                rr=[sum((hs[j]*contrast[k][j] for j in range(49)),F(0)) for k in range(3)]
                work["linear_attribution_products"]+=147
                work["common_attribution_products"]+=49
                work["contrast_attribution_products"]+=147
                need(all(increments[k]==cc+rr[k] for k in range(3)),"exact score increment decomposition")
                gap_terms=[hs[j]*((delta[(b-1)*49+j] if b in (1,2,3) else 0)-
                           (delta[(a-1)*49+j] if a in (1,2,3) else 0)) for j in range(49)]
                work["gap_feature_products"]+=49
                gap=sum(gap_terms,F(0))
                expected=(increments[b-1] if b in (1,2,3) else 0)-(increments[a-1] if a in (1,2,3) else 0)
                need(gap==expected,"complete real-affine feature gap decomposition")
                common_gap=cc*(int(b in (1,2,3))-int(a in (1,2,3)))
                changed.append({"state":i,"old_action":a,"new_action":b,
                    "new_minus_old_saved_parent_score":dyadic(exact_word(scores[i][b])-exact_word(scores[i][a])),
                    "old_score_is_RNE_native_but_increment_is_real_affine_not_new_RNE":True,
                    "common_score_increment":ratio(cc),"Q_score_increments":[dyadic(x) for x in increments],
                    "contrast_score_increments":[ratio(x) for x in rr],"new_vs_old_gap_shift":dyadic(gap),
                    "common_part_of_gap_shift":ratio(common_gap),"contrast_part_of_gap_shift":ratio(gap-common_gap),
                    "all49_gap_feature_terms":[dyadic(x) for x in gap_terms],
                    "largest_absolute_feature_indices":sorted(range(49),key=lambda j:(-abs(gap_terms[j]),j))[:8],
                    "baseline_advantage":dyadic(advantages[i]),"new_policy_path_weight":dyadic(occupancy[i]),
                    "root_gain_contribution":dyadic(attribution[i])})
            need(len(changed)==old_result["action_changes"],"all original changed actions")
            need(sum(x>0 for x in attribution)<=len(changed),"only changed actions contribute")
            data["worlds"].append({"world":world,"candidate_sha256":sha(final_raw),
                "original_parent_sha256":sha(blobs["parent"]),"states":count,
                "word_changes_per_Q_row":[sum(base[k*49+j]!=edited[k*49+j] for j in range(49)) for k in range(3)],
                "nonzero_exact_delta_per_Q_row":[sum(delta[k*49+j]!=0 for j in range(49)) for k in range(3)],
                "old_Q147_words":[format(w,"016x") for w in base[:147]],
                "new_Q147_words":[format(w,"016x") for w in edited[:147]],
                "stored_delta":[dyadic(x) for x in delta],
                "squared_norm":dyadic(d2),"original_radius_squared":dyadic(radius),
                "common_squared_energy":ratio(c2),"contrast_squared_energy":ratio(r2),
                "common_energy_share_approximate":float(c2/d2),"contrast_energy_share_approximate":float(r2/d2),
                "common_49":[ratio(x) for x in common],
                "contrast_3x49":[[ratio(x) for x in row] for row in contrast],
                "changed_actions":changed,"full_path_weights":[dyadic(x) for x in occupancy],
                "all_baseline_advantages":[dyadic(x) for x in advantages],
                "all_root_gain_contributions":[dyadic(x) for x in attribution],
                "root_gain":dyadic(gain),"root_gross":dyadic(gross),"root_fees":dyadic(fees),
                "all_value_difference_signs":{"positive":sum(x>y for x,y in zip(after,before)),
                  "negative":sum(x<y for x,y in zip(after,before)),"equal":sum(x==y for x,y in zip(after,before))}})
        need(work["path_weight_passes"]==2 and work["path_states_inspected"]==1313,"exact registered occupancy scope")
        need(work["linear_attribution_products"]==1911 and work["gap_feature_products"]==637,"exact 13x49 attribution scope")
        data["work"]=work
        result["complete_data"]=save(out/"COMPLETE_DATA.json",data)
        result["work"]=work
        result["status"]="PASS_POSTHOC_EXACT_ATTRIBUTION_ONLY"
        result["complete"]=True
        for name,spec in p["inputs"].items():
            again,_=stable_read(Path(spec["path"]),spec["pin"])
            need(again==blobs[name],"all original input bytes unchanged")
    except BaseException:
        failure=traceback.format_exc()
        result.update(complete=False,status="FAILED_RETAINED",failure=failure)
    finally:
        if reserve_owned:
            try:
                reserve.unlink()
                reserve_owned=False
            except BaseException:
                result.update(complete=False,status="FAILED_RESERVE_CLEANUP",cleanup_failure=traceback.format_exc())
    u=resource.getrusage(resource.RUSAGE_SELF);c=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_delta=c.ru_utime+c.ru_stime-ENTRY_CHILD_CPU
    combined_cpu=u.ru_utime+u.ru_stime+max(0.0,child_delta)
    result["cost"]={"self_CPU_seconds":u.ru_utime+u.ru_stime,
                    "child_CPU_at_entry":ENTRY_CHILD_CPU,
                    "child_CPU_delta_seconds":child_delta,"combined_CPU_seconds":combined_cpu,
                    "entry_wall_seconds":time.monotonic()-ENTRY,
                    "scope":"whole process including imports, both exact passes, original-byte checks and full data fsync/readback; final small result/exit excluded"}
    if child_delta<0:
        result.update(complete=False,status="FAILED_CHILD_COST_ACCOUNTING")
    if combined_cpu>4 or result["cost"]["entry_wall_seconds"]>19:
        result.update(complete=False,status="FAILED_COST_GATE")
    if out_owned:
        save(out/"RESULT.json",result)
    signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps(result,sort_keys=True))
    return 0 if result["complete"] and failure is None else 1

if __name__=="__main__":
    try:
        exit_code=main()
    except BaseException:
        u=resource.getrusage(resource.RUSAGE_SELF);c=resource.getrusage(resource.RUSAGE_CHILDREN)
        print(json.dumps({"status":"FAILED_SETUP_OR_UNHANDLED_STDOUT_ONLY","complete":False,
            "failure":traceback.format_exc(),"self_CPU_seconds":u.ru_utime+u.ru_stime,
            "child_CPU_at_entry":ENTRY_CHILD_CPU,
            "child_CPU_delta_seconds":c.ru_utime+c.ru_stime-ENTRY_CHILD_CPU,
            "entry_wall_seconds":time.monotonic()-ENTRY,
            "partial_diagnostic_work_not_assigned_zero":True}),flush=True)
        exit_code=1
    sys.exit(exit_code)

