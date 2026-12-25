"""Posthoc fixed iid_45 saved values/actions; no model or value recurrence."""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,hashlib,io,json,os,time,traceback
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[k]="1"
import numpy as np
ROOT="/tmp/wsp2a7-matched161-recovery-v2"
MANIFEST="/tmp/wsp2a7-matched161-complete-snapshot-v1/SCIENTIFIC_OUTPUT_MANIFEST.json"
MANIFEST_SHA="08dfa55d7572556e87145fb3a93a826c857a2729eb6174f171f9b43a6f88c585"
REVIEW="/tmp/wsp2a7-matched161-independent-saved-review-v2/REVIEW.json"
REVIEW_SHA="8b4d3b34d9e3ccce955288b8048c588667283069776480e80cc9618e941b6a6c"
WORLD="iid_45"
LAWS=("independent","learned")
COUNT={"new_Actor":0,"new_DP":0,"new_optimizer":0,"new_solver":0,"new_world":0,"entropy":0,"shared_prefix_graph_walks":0,"saved_argmax":0}
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def exact(v):return {"exact":[hex(v.numerator),hex(v.denominator)],"value":float(v)}
def decode_saved(obj,n):
    table=[F(int(x[0],16),int(x[1],16)) for x in obj["table"]]
    need(set(obj["indices"])==set(LAWS),"law indices")
    out={l:[table[i] for i in obj["indices"][l]] for l in LAWS}
    need(all(len(x)==n for x in out.values()),"complete saved values")
    return out

class Reader:
    def __init__(self):
        self.root=Path(ROOT).resolve();raw=Path(MANIFEST).read_bytes()
        need(sha(raw)==MANIFEST_SHA,"science manifest identity")
        self.rows={x["path"]:x for x in json.loads(raw)["files"]};self.ledger=[]
    def raw(self,rel):
        need(rel in self.rows and not Path(rel).is_absolute() and ".." not in Path(rel).parts,"pinned relative read")
        p=self.root/rel;need(p.resolve().is_relative_to(self.root) and p.is_file(),"contained file")
        a=p.stat();raw=p.read_bytes();b=p.stat();pin=self.rows[rel]
        need((a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),"stable read")
        need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"input identity "+rel)
        self.ledger.append({"path":rel,"bytes":len(raw),"sha256":sha(raw)})
        return raw
    def obj(self,rel):
        raw=self.raw(rel);return json.loads(gzip.decompress(raw) if rel.endswith(".gz") else raw)
    def arrays(self,rel):
        with np.load(io.BytesIO(self.raw(rel)),allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}

def first_prefix(w,law,left,right):
    root=w["root"];parents={root:None};queue=[root];frontier=[];common_terminals=[]
    for i in queue:
        a=int(left[i]);b=int(right[i])
        if a!=b:
            path=[];j=i
            while j is not None:path.append(j);j=parents[j]
            frontier.append({"state":i,"tick":w["states"][i]["tick"],"left_action":a,"right_action":b,"one_positive_prefix":path[::-1]})
            continue
        if a in (0,4,5):common_terminals.append(i);continue
        need(a in (1,2,3),"continuation action")
        children=set()
        for mass,ch,fee in w["raw_laws"][law]["edges"][i][a-1]:
            need(type(ch) is int and i<ch<len(w["states"]) and np.isfinite(mass) and mass>=0,"forward positive-support edge")
            if mass>0:children.add(ch)
        need(children,"nonempty continuation support")
        for ch in sorted(children):
            if ch not in parents:parents[ch]=i;queue.append(ch)
    COUNT["shared_prefix_graph_walks"]+=1
    return {"frontier":frontier,"shared_prefix_states":len(parents),"common_terminal_states":common_terminals,"scope":"All positive-support first divergences; do not traverse after a divergence; one saved-graph path per frontier state"}

def explain(reader):
    index=reader.obj("SANITIZED_WORLD_INDEX.json")
    item=next(x for x in index["worlds"] if x["key"]==WORLD)
    need(item["stratum"]=="new128","exposed DESIGN128 only")
    base="inputs/worlds/"+WORLD+"/"
    w=reader.obj(base+"WORLD.private.json.gz");n=len(w["states"]);root=w["root"]
    need(n==206 and n==item["states"] and root==item["root"],"fixed world identity")
    baseline=reader.obj(base+"VALUES.private.json.gz")
    values={name:{l:list(map(F,baseline[l][key])) for l in LAWS}
            for name,key in (("P","parent"),("R","robust_f32"))}
    migration=reader.arrays("output/migration/"+WORLD+".npz")
    records={"P":{"q":migration["parent_q"],"actions":migration["parent_actions"]},
             "R":{"q":migration["robust_q"],"actions":migration["robust_f32_actions"]}}
    for name,path in (("BP4","output/candidate_04/replay/"),("A3","output/same_platform_directA3/replay/")):
        records[name]=reader.arrays(path+WORLD+".npz")
        values[name]=decode_saved(reader.obj(path+WORLD+".values.private.json.gz"),n)
    for name,r in records.items():
        need(r["q"].shape==(n,6) and r["actions"].shape==(n,) and np.isfinite(r["q"]).all(),"finite full saved q/actions")
        for i in range(n):
            legal=[a for a in range(6) if w["masks"][i][a]]
            need(legal and int(r["actions"][i])==max(legal,key=lambda a:float(r["q"][i,a])),"saved first-legal argmax")
            COUNT["saved_argmax"]+=1
    review_raw=Path(REVIEW).read_bytes();need(sha(review_raw)==REVIEW_SHA,"completed main audit binding")
    prior=next(x for x in json.loads(review_raw)["per_world_BP4_vs_A3"] if x["world"]==WORLD and x["stratum"]=="new128")
    roots={l:{name:exact(v[l][root]) for name,v in values.items()} for l in LAWS}
    laws={}
    for l in LAWS:
        delta=values["BP4"][l][root]-values["A3"][l][root]
        need([hex(delta.numerator),hex(delta.denominator)]==prior["laws"][l]["root_delta"],"main audit exact root delta")
        frontier=first_prefix(w,l,records["BP4"]["actions"],records["A3"]["actions"])
        for row in frontier["frontier"]:
            i=row["state"];row["saved_values"]={name:exact(v[l][i]) for name,v in values.items()}
            row["BP4_saved_q_hex"]=[float(v).hex() for v in records["BP4"]["q"][i]]
            row["A3_saved_q_hex"]=[float(v).hex() for v in records["A3"]["q"][i]]
        laws[l]={"root_values":roots[l],"BP4_minus_A3":exact(delta),
            "parent_robust_root_floor":exact(max(values["P"][l][root],values["R"][l][root])),
            "BP4_ge_floor":values["BP4"][l][root]>=max(values["P"][l][root],values["R"][l][root]),
            "A3_ge_floor":values["A3"][l][root]>=max(values["P"][l][root],values["R"][l][root]),
            "first_shared_prefix_divergences":frontier}
    return {"status":"COMPLETE_SAVED_VALUE_POSTHOC","world":WORLD,"scope":"Exposed DESIGN128; selected after observing the fixed endpoint comparison, not a new performance test",
        "states":n,"root":root,"root_tick":w["states"][root]["tick"],
        "root_actions":{name:int(r["actions"][root]) for name,r in records.items()},
        "root_saved_q_hex":{name:[float(v).hex() for v in r["q"][root]] for name,r in records.items()},
        "laws":laws,"counts":COUNT,"root_only_gate_not_all_state_or_A3_dominance":True,
        "limits":["Indices 0..5 preserve frozen action ordering; no undocumented action-name mapping.",
                  "Positive-support graph traversal explains where already-fixed policies first differ; it is not a causal intervention.",
                  "No strategy is generated and no Bellman value recurrence or network evaluation is run.",
                  "Source/input pins and original main audit remain unchanged; this posthoc is a separate result."]}

def save(out,name,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (out/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {"path":name,"bytes":len(raw),"sha256":sha(raw)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);args=p.parse_args()
    out=Path(args.out).resolve()
    need(not out.is_relative_to(Path(ROOT).resolve()) and not out.is_relative_to(Path(REVIEW).parent.resolve()),"posthoc output must be separate")
    out.mkdir(parents=True,exist_ok=False);start=time.perf_counter();reader=None
    try:
        reader=Reader();result=explain(reader);code=0
    except BaseException as e:
        result={"status":"FAIL","error":repr(e),"traceback":traceback.format_exc(),"counts":COUNT};code=1
    result["wall_seconds"]=time.perf_counter()-start
    result["source_sha256"]=sha(Path(__file__).read_bytes())
    result["main_audit_REVIEW_sha256"]=REVIEW_SHA
    pins=[save(out,"RESULT.json",result)]
    pins.append(save(out,"READ_LEDGER.json",{"files":[] if reader is None else reader.ledger,
        "science_manifest_sha256":MANIFEST_SHA,"completed_main_audit_sha256":REVIEW_SHA}))
    save(out,"OUTPUT_MANIFEST.json",{"files":pins})
    print(json.dumps({"status":result["status"],"wall_seconds":result["wall_seconds"],"counts":COUNT,"files":pins},sort_keys=True),flush=True)
    return code
if __name__=="__main__":raise SystemExit(main())
