"""Post-hoc exact decomposition of already saved Fresh128 values.
No Actor, fitting, entropy, world generation or modified policy evaluation.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import argparse,datetime,gzip,hashlib,io,json,os,sys,tarfile,time
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np
NAMES=("STOP","WAIT","READ","REPAIR","SUBMIT0","SUBMIT1")
TERMINAL=(0,4,5)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
def save(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(canonical(x));f.flush();os.fsync(f.fileno())
def frac(x):return F(int(x[0],16),int(x[1],16))
def need(ok,msg):
    if not ok:raise ValueError(msg)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--protocol",required=True,type=Path);ap.add_argument("--expected-sha256",required=True);a=ap.parse_args()
    raw=a.protocol.read_bytes();need(sha(raw)==a.expected_sha256,"protocol digest")
    protocol=json.loads(raw);root=Path(protocol["input_root"]);out=Path(protocol["output_root"])
    need(sha(Path(__file__).read_bytes())==protocol["source_sha256"],"source digest")
    result_raw=(root/"run/RESULT.json").read_bytes();need(sha(result_raw)==protocol["result_sha256"],"result digest")
    result=json.loads(result_raw);need(result["status"]=="COMPLETED" and len(result["world_archives"])==128,"complete source experiment")
    need(sha(canonical(result["world_archives"]))==protocol["world_manifest_sha256"],"archive list digest")
    core=root/"inputs/vendor/fixed_value_core.py";need(sha(core.read_bytes())==protocol["law_parser_sha256"],"law parser digest")
    sys.path.insert(0,str(core.parent));from fixed_value_core import prepare_law
    out.mkdir(parents=True,exist_ok=False);start=time.monotonic();cpu=time.process_time()
    save(out/"STARTED.json",{"protocol_sha256":a.expected_sha256,"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"read_only_saved_scientific_inputs":True})
    def budget():need(time.monotonic()-start<protocol["wall_seconds"],"posthoc wall cap")
    buckets={};counts=Counter();private_rows=[];unchanged_pins=True
    for world in result["world_archives"]:
        budget();p=root/"run"/world["path"];b=p.read_bytes()
        need(len(b)==world["bytes"] and sha(b)==world["sha256"],"archive bytes")
        with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz") as t:
            names=[m.name for m in t.getmembers()]
            expected={"EXACT_VALUE_INDICES.private.npz","EXACT_VALUE_TABLE.private.json.gz","FULL_FORWARD.private.npz","INPUTS.private.json.gz","WORLD_CONTENT_MANIFEST.json","WORLD_RESULT.private.json"}
            need(len(names)==len(expected) and set(names)==expected,"archive extent")
            members={n:t.extractfile(n).read() for n in names}
        m=json.loads(members["WORLD_CONTENT_MANIFEST.json"])
        need(len(m["files"])==5 and {x["path"] for x in m["files"]}==expected-{"WORLD_CONTENT_MANIFEST.json"},"inner manifest extent")
        for pin in m["files"]:need(len(members[pin["path"]])==pin["bytes"] and sha(members[pin["path"]])==pin["sha256"],"inner file identity")
        data=json.loads(gzip.decompress(members["INPUTS.private.json.gz"]))
        report=json.loads(members["WORLD_RESULT.private.json"]);domain=report["split"];n=len(data["states"]);root_idx=data["root"]
        table=json.loads(gzip.decompress(members["EXACT_VALUE_TABLE.private.json.gz"]))["table"];table=[frac(x) for x in table]
        with np.load(io.BytesIO(members["EXACT_VALUE_INDICES.private.npz"]),allow_pickle=False) as vi:
            values={k:[table[int(i)] for i in vi[k]] for k in vi.files}
        with np.load(io.BytesIO(members["FULL_FORWARD.private.npz"]),allow_pickle=False) as fw:
            arrays={k:fw[k].copy() for k in fw.files}
        need(set(values)=={a+"__"+l for a in result["arms"] for l in result["laws"]},"value arm/law extent")
        need(all(len(v)==n for v in values.values()),"value row extent")
        pi0=arrays["parent__actions"].astype(int).tolist();pi1=arrays["repair_full__actions"].astype(int).tolist()
        need(len(pi0)==len(pi1)==n,"action extent")
        masks=data["masks"]
        for i in range(n):
            need(masks[i][pi0[i]] and masks[i][pi1[i]],"legal saved actions")
        # Component separability is checked by identity of stored binary64 words.
        q=lambda a:arrays[a+"__q"]
        bits=lambda x:np.ascontiguousarray(x).view(np.uint64)
        for x,y in [
            (q("repair_full")[:,1:4],q("charge_zero_plus_new_q")[:,1:4]),
            (q("repair_full")[:,[0,4,5]],q("charge_zero_plus_new_belief")[:,[0,4,5]]),
            (q("charge_zero_plus_new_belief")[:,1:4],q("charge_zero")[:,1:4]),
            (q("charge_zero_plus_new_q")[:,[0,4,5]],q("charge_zero")[:,[0,4,5]])]:
            need(np.array_equal(bits(x),bits(y)),"fixed-hidden Q/Belief score separation")
        need(np.array_equal(arrays["prior_frozen_exact__actions"],arrays["prior_frozen_gradient__actions"]),"exact/gradient action identity")
        counts["worlds"]+=1;counts["states"]+=n;counts["world_archives_checked"]+=1
        for lawname in result["laws"]:
            budget();key=domain+"__"+lawname
            if key not in buckets:buckets[key]={"counts":Counter(),"negative_local_by_transition":Counter(),"all_harm_by_transition":Counter(),"all_harm_by_tick":Counter(),"all_harm_by_budget":Counter(),"negative_root_contributions_by_transition":{},"negative_root_contributions_by_tick":{},"negative_root_contributions_by_budget":{},"root_negative_sum":F(0),"root_positive_sum":F(0),"root_signed_contribution_sum":F(0),"root_negative_contribution_sum":F(0),"root_positive_contribution_sum":F(0),"negative_contributions_in_harmed_roots":F(0)}
            agg=buckets[key];c=agg["counts"];c["worlds"]+=1;c["states"]+=n
            law=prepare_law(data["raw_laws"][lawname],data["states"],masks,counts)
            vp=values["parent__"+lawname];vc=values["repair_full__"+lawname];delta=[y-x for x,y in zip(vp,vc)]
            def backup(i,action,v):
                if action in TERMINAL:return law["rewards"][i][action]
                return sum((p*(v[ch]-fee) for p,ch,fee in law["edges"][i][action]),F(0))
            advantages=[];downstreams=[];local_negative_indices=[]
            for i in range(n):
                if i%128==0:budget()
                need(backup(i,pi0[i],vp)==vp[i],"saved parent Bellman equality")
                advantage=backup(i,pi1[i],vp)-vp[i]
                downstream=F(0) if pi1[i] in TERMINAL else sum((p*delta[ch] for p,ch,_ in law["edges"][i][pi1[i]]),F(0))
                need(delta[i]==advantage+downstream,"exact all-state performance-difference identity")
                advantages.append(advantage);downstreams.append(downstream);counts["exact_all_state_decomposition_checks"]+=1
                if pi0[i]==pi1[i]:need(advantage==0,"unchanged action has zero parent advantage")
                if advantage<0:
                    c["local_negative_advantage_states"]+=1;agg["negative_local_by_transition"][NAMES[pi0[i]]+"->"+NAMES[pi1[i]]]+=1
                    local_negative_indices.append(i)
                if delta[i]<0:
                    c["value_harm_states"]+=1;transition=NAMES[pi0[i]]+"->"+NAMES[pi1[i]]
                    agg["all_harm_by_transition"][transition]+=1;agg["all_harm_by_tick"][str(data["states"][i]["tick"])]+=1;agg["all_harm_by_budget"][str(data["states"][i]["budget"])]+=1
                    if advantage<0:c["harm_with_local_negative_advantage"]+=1
                    elif pi0[i]==pi1[i]:c["harm_with_unchanged_action_and_downstream_only"]+=1
                    else:c["harm_with_nonnegative_local_advantage_and_bad_downstream"]+=1
                    if pi1[i] in TERMINAL:c["harm_at_terminal_action"]+=1
                    if data["states"][i]["tick"]==6:c["harm_at_deadline_state"]+=1
                elif delta[i]>0:c["value_improved_states"]+=1
            occ=[F(0)]*n;occ[root_idx]=F(1)
            for i,a1 in enumerate(pi1):
                if occ[i] and a1 not in TERMINAL:
                    for prob,ch,_ in law["edges"][i][a1]:occ[ch]+=occ[i]*prob
            contribution=[x*y for x,y in zip(occ,advantages)];s=sum(contribution,F(0))
            need(s==delta[root_idx],"exact root occupancy performance-difference identity")
            need(frac(report["arms"]["repair_full"]["laws"][lawname]["root_delta_exact"])==delta[root_idx],"original root result")
            neg=sum((x for x in contribution if x<0),F(0));pos=sum((x for x in contribution if x>0),F(0))
            need(neg+pos==s,"root signed contributions")
            agg["root_signed_contribution_sum"]+=s;agg["root_negative_contribution_sum"]+=neg;agg["root_positive_contribution_sum"]+=pos
            c["root_improved_worlds"]+=int(s>0);c["root_harmed_worlds"]+=int(s<0);c["root_unchanged_worlds"]+=int(s==0)
            if s<0:
                agg["root_negative_sum"]+=s;agg["negative_contributions_in_harmed_roots"]+=neg
                c["harmed_root_action_changed"]+=int(pi0[root_idx]!=pi1[root_idx]);c["harmed_root_action_unchanged"]+=int(pi0[root_idx]==pi1[root_idx])
                c["harmed_root_locally_negative"]+=int(advantages[root_idx]<0)
                c["harmed_root_nonnegative_local_and_negative_downstream"]+=int(advantages[root_idx]>=0)
            elif s>0:agg["root_positive_sum"]+=s
            for i,x in enumerate(contribution):
                if x>=0:continue
                for field,label in [
                    ("negative_root_contributions_by_transition",NAMES[pi0[i]]+"->"+NAMES[pi1[i]]),
                    ("negative_root_contributions_by_tick",str(data["states"][i]["tick"])),
                    ("negative_root_contributions_by_budget",str(data["states"][i]["budget"]))]:
                    agg[field][label]=agg[field].get(label,F(0))+x
            for i in range(n):
                if data["states"][i]["tick"]!=6:continue
                need(all(not masks[i][a] for a in (1,2,3)),"no continuation legal at deadline")
                c["deadline_states"]+=1;c["deadline_action_changes"]+=int(pi0[i]!=pi1[i])
                if delta[i]<0:c["deadline_harm_reachable_under_candidate"]+=int(occ[i]>0)
            private_rows.append({"world":world["path"],"law":lawname,"root":root_idx,"root_delta":str(s),"root_local_advantage":str(advantages[root_idx]),"root_downstream":str(downstreams[root_idx]),"root_actions":[pi0[root_idx],pi1[root_idx]],"negative_root_contributions":[{"state":i,"transition":[pi0[i],pi1[i]],"occupancy":str(occ[i]),"parent_advantage":str(advantages[i]),"contribution":str(x)} for i,x in enumerate(contribution) if x<0],"local_negative_state_indices":local_negative_indices})
            counts["root_occupancy_identities"]+=1
        need(sha(p.read_bytes())==world["sha256"],"input archive changed")
    result_summary={}
    def encode(x):
        if isinstance(x,F):return {"exact":str(x),"float":float(x)}
        if isinstance(x,dict):return {str(k):encode(v) for k,v in sorted(x.items())}
        return x
    for key,agg in buckets.items():
        c=agg["counts"];need(c["value_harm_states"]==c["harm_with_local_negative_advantage"]+c["harm_with_unchanged_action_and_downstream_only"]+c["harm_with_nonnegative_local_advantage_and_bad_downstream"],"exhaustive harm split")
        result_summary[key]=encode(agg)
    private_raw=canonical(private_rows);private_gz=gzip.compress(private_raw,mtime=0)
    (out/"EXACT_CAUSAL_ROWS.private.json.gz").write_bytes(private_gz)
    need(gzip.decompress((out/"EXACT_CAUSAL_ROWS.private.json.gz").read_bytes())==private_raw,"private record roundtrip")
    summary={"schema":"fresh128-posthoc-local-and-propagated-loss-v1","status":"COMPLETED","input_result_sha256":protocol["result_sha256"],"source_sha256":protocol["source_sha256"],"protocol_sha256":a.expected_sha256,"posthoc":True,"no_weight_or_method_selection":True,"new_actor_calls":0,"new_worlds":0,"entropy_calls":0,"new_optimization_calls":0,"new_fixed_policy_value_passes":0,"saved_values_validated_by_exact_substitution":True,"counts":dict(counts),"summary":result_summary,"private_rows":{"bytes":len(private_gz),"sha256":sha(private_gz)},"cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-start}
    save(out/"RESULT.json",summary)
    print(json.dumps({"status":summary["status"],"counts":summary["counts"],"summary":{k:{"counts":v["counts"],"negative_local_by_transition":v["negative_local_by_transition"],"all_harm_by_transition":v["all_harm_by_transition"],"negative_root_contributions_by_transition":{a:b["float"] for a,b in v["negative_root_contributions_by_transition"].items()}} for k,v in result_summary.items()},"cpu_seconds":summary["cpu_seconds"],"wall_seconds":summary["wall_seconds"]},sort_keys=True))
if __name__=="__main__":main()
