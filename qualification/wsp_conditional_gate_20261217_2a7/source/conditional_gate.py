"""Exact conditional gates on exposed graphs; no shared checkpoint claim."""
import argparse,datetime,gzip,hashlib,io,json,os,tarfile,time,traceback,zipfile
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from fixed_value_core import prepare_law,verify_baseline,evaluate
LAWS=("independent","learned")
ARMS=("parent","raw_repair","root_only","terminal_only","continuation_only",
      "independent_only","learned_only","both_one_step","both_backward",
      "both_margin_1over1024","both_margin_1over64")
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x,msg):
    if not x:raise ValueError(msg)
def save(p,x):
    raw=(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    if str(p).endswith(".gz"):raw=gzip.compress(raw,mtime=0)
    with Path(p).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return dict(bytes=len(raw),sha256=sha(raw))
def npz(raw):
    with np.load(io.BytesIO(raw),allow_pickle=False) as f:return {k:f[k].copy() for k in f.files}
def backup(law,V,i,a):
    if a in (0,4,5):return law["rewards"][i][a]
    return sum((p*(V[ch]-fee) for p,ch,fee in law["edges"][i][a]),F(0))
def choose(pi0,pi1,root,advantages,arm):
    selected=pi1.copy()
    for i,a in enumerate(pi1):
        if a==pi0[i]:continue
        if arm=="root_only" and i!=root:continue
        if arm=="terminal_only" and a not in (0,4,5):continue
        if arm=="continuation_only" and a in (0,4,5):continue
        laws=(arm.removesuffix("_only"),) if arm in ("independent_only","learned_only") else LAWS
        margin=F(1,1024) if arm=="both_margin_1over1024" else F(1,64) if arm=="both_margin_1over64" else F(0)
        if any(advantages[name][i]<margin for name in laws):selected[i]=pi0[i]
    return selected
def backward(laws,V0,pi0,pi1,cost):
    n=len(pi0);V={name:[F(0)]*n for name in LAWS};actions=pi1.copy()
    for i in range(n-1,-1,-1):
        q={name:backup(laws[name],V[name],i,pi1[i]) for name in LAWS}
        if any(q[name]<V0[name][i] for name in LAWS):
            actions[i]=pi0[i];q={name:backup(laws[name],V[name],i,pi0[i]) for name in LAWS}
        need(all(q[name]>=V0[name][i] for name in LAWS),"monotone fallback floor")
        for name in LAWS:V[name][i]=q[name];cost["backward_state_law_values"]+=1
    return actions,V
def packed(x):return {"exact":str(x),"float":float(x)}
def run(root,p,out):
    start=time.monotonic();raw=Path(p["input_archive"]).read_bytes()
    need(len(raw)==p["input_bytes"] and sha(raw)==p["input_sha256"],"input ZIP identity")
    cost=Counter();summaries={};world_reports=[];(out/"worlds.private").mkdir(exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        b=z.read("run/RESULT.json");need(sha(b)==p["input_result_sha256"],"original result identity")
        source=json.loads(b);need(source["status"]=="COMPLETED" and len(source["world_archives"])==128,"complete source")
        for wi,item in enumerate(source["world_archives"]):
            need(time.monotonic()-start<p["science_wall_seconds"],"declared wall cap")
            b=z.read("run/"+item["path"]);need(len(b)==item["bytes"] and sha(b)==item["sha256"],"world archive identity")
            with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz") as t:
                names=[m.name for m in t.getmembers()]
                expect={"EXACT_VALUE_INDICES.private.npz","EXACT_VALUE_TABLE.private.json.gz","FULL_FORWARD.private.npz","INPUTS.private.json.gz","WORLD_CONTENT_MANIFEST.json","WORLD_RESULT.private.json"}
                need(len(names)==6 and set(names)==expect,"complete member set")
                members={name:t.extractfile(name).read() for name in names}
            manifest=json.loads(members["WORLD_CONTENT_MANIFEST.json"])
            need(len(manifest["files"])==5 and {x["path"] for x in manifest["files"]}==expect-{"WORLD_CONTENT_MANIFEST.json"},"inner manifest extent")
            for pin in manifest["files"]:
                b=members[pin["path"]];need(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"inner identity")
            data=json.loads(gzip.decompress(members["INPUTS.private.json.gz"]))
            original=json.loads(members["WORLD_RESULT.private.json"]);domain=original["split"]
            n=len(data["states"]);ri=data["root"];fw=npz(members["FULL_FORWARD.private.npz"])
            pi0=fw["parent__actions"].astype(int).tolist();pi1=fw["repair_full__actions"].astype(int).tolist()
            mask=np.asarray(data["masks"],dtype=bool);need(np.array_equal(fw["legal_masks"],mask),"mask binding")
            for arm,acts in (("parent",pi0),("repair_full",pi1)):
                need(np.array_equal(np.where(mask,fw[arm+"__q"],-np.inf).argmax(1),acts),"archived first-max")
            table=json.loads(gzip.decompress(members["EXACT_VALUE_TABLE.private.json.gz"]))["table"]
            table=[F(int(a,16),int(b,16)) for a,b in table]
            old={k:[table[int(i)] for i in v] for k,v in npz(members["EXACT_VALUE_INDICES.private.npz"]).items()}
            laws={};vp={};vr={};adv={}
            for name in LAWS:
                laws[name]=prepare_law(data["raw_laws"][name],data["states"],data["masks"],cost)
                vp[name]=old["parent__"+name];vr[name]=old["repair_full__"+name]
                verify_baseline(laws[name],pi0,vp[name],cost);verify_baseline(laws[name],pi1,vr[name],cost)
                adv[name]=[backup(laws[name],vp[name],i,a)-vp[name][i] for i,a in enumerate(pi1)]
            policies={"parent":pi0,"raw_repair":pi1};values={"parent":vp,"raw_repair":vr}
            for arm in ARMS:
                if arm not in policies and arm!="both_backward":policies[arm]=choose(pi0,pi1,ri,adv,arm)
            policies["both_backward"],backvalues=backward(laws,vp,pi0,pi1,cost)
            need(all(policies["both_one_step"][i]!=pi1[i] or policies["both_backward"][i]==pi1[i] for i in range(n)),"backward retains one-step actions")
            for arm in ARMS:
                if arm in values:continue
                values[arm]={}
                for name in LAWS:
                    values[arm][name]=evaluate(laws[name],policies[arm],cost,2304,1009746)
                    if arm=="both_backward":need(values[arm][name]==backvalues[name],"independent fixed-policy recurrence")
            reports={}
            for arm in ARMS:
                row={"overrides":sum(a!=b for a,b in zip(policies[arm],pi1)),"changed_vs_parent":sum(a!=b for a,b in zip(policies[arm],pi0)),"laws":{}}
                for name in LAWS:
                    delta=[v-b for v,b in zip(values[arm][name],vp[name])];neg=sum(d<0 for d in delta);pos=sum(d>0 for d in delta)
                    key=domain+"__"+name+"__"+arm
                    if key not in summaries:summaries[key]={"worlds":0,"states":0,"negative_states":0,"positive_states":0,"negative_roots":0,"positive_roots":0,"equal_roots":0,"overrides":0,"changed_vs_parent":0,"root_deltas":[],"minimum_state_delta":F(0)}
                    s=summaries[key];s["worlds"]+=1;s["states"]+=n;s["negative_states"]+=neg;s["positive_states"]+=pos
                    s["negative_roots"]+=int(delta[ri]<0);s["positive_roots"]+=int(delta[ri]>0);s["equal_roots"]+=int(delta[ri]==0)
                    s["overrides"]+=row["overrides"];s["changed_vs_parent"]+=row["changed_vs_parent"]
                    s["root_deltas"].append(delta[ri]);s["minimum_state_delta"]=min(s["minimum_state_delta"],min(delta))
                    row["laws"][name]={"negative_states":neg,"positive_states":pos,"root_delta_exact":str(delta[ri]),"minimum_state_delta_exact":str(min(delta))}
                    if arm.startswith("both_") or arm==name+"_only":need(neg==0,"declared known-law floor must hold")
                reports[arm]=row
            private={"input_world":item,"root":ri,"actions":policies,"summary":reports,"values":{a:{l:list(map(str,values[a][l])) for l in LAWS} for a in ARMS if a not in ("parent","raw_repair")}}
            pin=save(out/"worlds.private"/(str(wi).zfill(3)+".json.gz"),private)
            world_reports.append({"world":item["path"],"domain":domain,"states":n,"reports":reports,"private_result":pin})
            cost["worlds"]+=1;cost["states"]+=n
    need(cost["worlds"]==128 and cost["states"]==56097,"all original worlds")
    for s in summaries.values():
        roots=s.pop("root_deltas");mean=sum(roots,F(0))/len(roots);a=np.asarray(list(map(float,roots)))
        s["root_mean_delta"]=packed(mean);s["root_se_descriptive"]=float(a.std(ddof=1)/len(roots)**.5);s["minimum_state_delta"]=packed(s["minimum_state_delta"])
    return {"schema":"hepta.conditional-gate-exposed-dag.v1","status":"COMPLETED","scope":"128 previously exposed known-law worlds; no generalization or deployment claim","new_actor_calls":0,"new_worlds":0,"new_entropy":0,"new_optimization_calls":0,"shared_checkpoint_edited":False,"counters":dict(cost),"arms":ARMS,"summaries":summaries,"world_reports":world_reports,"wall_seconds":time.monotonic()-start}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",required=True);ap.add_argument("--protocol-sha256",required=True);a=ap.parse_args()
    root=Path(a.root).resolve();raw=(root/"PROTOCOL_FROZEN.json").read_bytes();need(sha(raw)==a.protocol_sha256,"protocol identity");p=json.loads(raw)
    need(str(root)==p["fixed_root"],"fixed root")
    for pin in p["source_pins"]:
        b=(root/pin["path"]).read_bytes();need(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"source identity")
    save(root/"SCIENTIFIC_CLAIM.json",dict(protocol_sha256=a.protocol_sha256,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    out=root/"output";out.mkdir(exist_ok=False)
    try:result=run(root,p,out)
    except BaseException as e:result=dict(status="FAILED",error=str(e),traceback=traceback.format_exc())
    result["protocol_sha256"]=a.protocol_sha256;pin=save(out/"RESULT.json",result)
    print(json.dumps(dict(status=result["status"],result=pin,wall_seconds=result.get("wall_seconds"))),flush=True)
if __name__=="__main__":main()
