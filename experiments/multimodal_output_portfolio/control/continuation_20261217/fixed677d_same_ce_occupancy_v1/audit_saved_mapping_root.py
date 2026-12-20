"""Independent frozen677d saved-tree/matrix validation, no scientific execution."""
import hashlib, io, json, lzma, zipfile
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
m=json.loads((HERE/"MAPPING.json").read_text())
d=json.loads((HERE/"SAVED_DATA_REVIEW.json").read_text())
floors=json.loads((HERE/"ORIGINAL_FLOORS.json").read_text())
checks=[]
def ck(name, ok):
    if not ok: raise AssertionError(name)
    checks.append({"name":name,"passed":True})
def frac(v): return F(int(v[0]),int(v[1]))
def pair(q): return [str(q.numerator),str(q.denominator)]
def row(kind,terms,rhs=(0,1)):
    return {"kind":kind,"terms":[[i,str(n),str(de)] for i,n,de in terms],"rhs":list(map(str,rhs))}
def rowkey(r):
    return (r["kind"],tuple(sorted((i,frac([n,de])) for i,n,de in r["terms"])),frac(r["rhs"]))
def value(r,u): return sum((frac([n,de])*u[i] for i,n,de in r["terms"]),F())
b=(HERE.parent/"originals_59_failed_prefix.zip.xz").read_bytes()
ck("original_xz",hashlib.sha256(b).hexdigest()=="27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130")
z=lzma.decompress(b)
ck("original_zip",hashlib.sha256(z).hexdigest()=="ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67")
ck("mapping_hash",hashlib.sha256((HERE/"MAPPING.json").read_bytes()).hexdigest()==d["matrix_mapping"]["sha256"])
ck("dimensions",(len(m["variables"]),len(m["equalities"]),len(m["greater_equal_inequalities"]),len(m["leaves"]))==(360,112,392,584))
ck("symbolic_only",m["exponential_coefficients_computed"] is False and m["optimizer_executed"] is False)
ck("prior",frac(m["global_context_probability"])==F(1,8))
ck("original_floor_source",floors["checkpoint_sha256"]=="95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2")
eq,ineq,qual=[],[],[]
u=list(map(frac,m["baseline_occupancy"]))
objectives=[[] for _ in range(360)]
actor_groups=defaultdict(list)
roots,slacks,contexts=[],[],[]
with zipfile.ZipFile(io.BytesIO(z)) as archive:
    for c in range(8):
        raw=archive.read(f"train_candidate/tree_{c:02}.json")
        pin=d["contexts"][c]["tree_pin"]
        ck(f"tree_identity_{c}",len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"])
        t=json.loads(raw); off=c*45
        ck(f"tree_shape_{c}",len(t["policy_nodes"])==9 and len(t["first_branches"])==8 and len(t["leaves"])==73)
        ck(f"context_{c}",t["video_id"]==d["contexts"][c]["video_id"]==floors["rows"][c]["video_id"])
        roots.append(t["initial_public_sha256"])
        eq.append(row("flow",[(off+a,1,1) for a in range(5)],(1,1)))
        for n,node in enumerate(t["policy_nodes"]):
            counts=node["integer_counts"]
            ck(f"legal_{c}_{n}",node["legal_actions"]==list(range(5)))
            ck(f"counts_{c}_{n}",len(counts)==5 and min(counts)>=1 and sum(counts)==16)
            reach=F(1) if n==0 else F(t["policy_nodes"][0]["integer_counts"][(n-1)//2],32)
            for a in range(5):
                i=off+n*5+a
                ck(f"variable_{i}",m["variables"][i]=={"action":a,"context":c,"index":i,"node":n})
                ck(f"actual_occupancy_{i}",u[i]==reach*F(counts[a],16))
                terms=[(i,1,1)]+([] if n==0 else [(off+(n-1)//2,-1,32)])
                ineq.append(row("minmass",terms,(1,16) if n==0 else (0,1)))
            if n: eq.append(row("flow",[(off+(n-1)//2,-1,2)]+[(off+n*5+a,1,1) for a in range(5)]))
            key=(node["state_f32_hex"],node["remaining_refines"],tuple(node["completed_modalities"]))
            actor_groups[key].append([c,n,node["public_history_sha256"]])
        ck(f"text_alias_nodes_{c}",t["policy_nodes"][1]==t["policy_nodes"][2])
        for a in range(5): eq.append(row("alias",[(off+5+a,-1,1),(off+10+a,1,1)]))
        cols=[defaultdict(F) for _ in range(4)]; means=[F() for _ in range(4)]; mass_total=F()
        for l,leaf in enumerate(t["leaves"]):
            ml=m["leaves"][c*73+l]; path=leaf["path"]
            if path==["STOP"]: v,chance=off+4,F(1)
            else:
                a,s=path[:2]; n=1+2*a+int(s==1)
                v=off+n*5+(4 if path[-1]=="STOP" else path[2])
                chance=F(1) if path[-1]=="STOP" else F(1,2)
            ck(f"leaf_mapping_{c}_{l}",ml["context"]==c and ml["leaf"]==l and ml["index"]==c*73+l and ml["path"]==path and ml["variable"]==v and frac(ml["chance"])==chance)
            r=leaf["reward_q32_raw"]
            ck(f"reward_{c}_{l}",ml["reward_q32_raw"]==r and ml["shifted_exponent_numerator_q32"]==r-m["center_q32_raw"] and 0<=r-m["center_q32_raw"]<=2*m["Q"])
            mass=u[v]*chance; mass_total+=mass
            ck(f"probability_{c}_{l}",mass==F(leaf["count"],1024))
            objectives[v].append([c*73+l,*pair(chance/8)])
            for j in range(4):
                q=frac(t["payloads"][leaf["payload_ids"][j]]["quality"])
                ck(f"quality_{c}_{l}_{j}",frac(ml["quality"][j])==q and 0<=q<=1)
                cols[j][v]+=chance*q; means[j]+=mass*q
        ck(f"mass_{c}",mass_total==1)
        kap=list(map(frac,floors["rows"][c]["policy_law_quality_floor"]))
        for j in range(4):
            ck(f"original_floor_{c}_{j}",kap[j]==frac(d["contexts"][c]["floors"][j]))
            ck(f"actual_mean_{c}_{j}",means[j]==frac(d["contexts"][c]["means"][j]))
            slack=means[j]-kap[j]; slacks.append(slack)
            ck(f"floor_margin_{c}_{j}",slack==frac(d["contexts"][c]["margins"][j]) and slack>=0)
            qual.append(row("quality",[(i,q.numerator,q.denominator) for i,q in sorted(cols[j].items()) if q],pair(kap[j])))
        contexts.append({"context":t["video_id"],"root_counts":t["policy_nodes"][0]["integer_counts"],"slacks":[pair(means[j]-kap[j]) for j in range(4)]})
ck("full_equalities",Counter(map(rowkey,eq))==Counter(map(rowkey,m["equalities"])))
ck("full_inequalities",Counter(map(rowkey,ineq+qual))==Counter(map(rowkey,m["greater_equal_inequalities"])))
ck("full_global_objective_columns",objectives==m["objective_terms_by_variable"])
for i,r in enumerate(m["equalities"]): ck(f"baseline_eq_{i}",value(r,u)==frac(r["rhs"]))
for i,r in enumerate(m["greater_equal_inequalities"]): ck(f"baseline_ge_{i}",value(r,u)>=frac(r["rhs"]))
ck("witness_positive",min(u)>0)
ck("margin_pattern",sum(s==0 for s in slacks)==24 and sum(s>0 for s in slacks)==8)
ck("distinct_roots",len(set(roots))==8)
ck("center",min(l["reward_q32_raw"] for l in m["leaves"])==m["center_q32_raw"])
out={"schema":"hepta.same-CE.root-independent-saved-matrix-check.v1","all_passed":True,"check_count":len(checks),"checks":checks,"contexts":contexts,"unique_saved_actor_inputs":len(actor_groups),"same_actor_input_groups":[v for v in actor_groups.values() if len(v)>1],"source_of_primary_trees":"full original failed59 XZ/ZIP; calculated Git member hashes not assumed uploaded","original_negative_records":[{"operation":"normal Git fetch of calculated member hash","outcome":"404; original archive used"},{"operation":"first field inventory probe","outcome":"KeyError nodes; actual field policy_nodes"}],"model_codec_actor_exp_log_optimizer_calls":0,"raw_public_history_reconstruction_repeated":False}
(HERE/"ROOT_SAVED_MATRIX_CHECKS.json").write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
print(json.dumps({"all_passed":True,"checks":len(checks),"unique_saved_actor_inputs":len(actor_groups),"contexts":contexts},separators=(",",":")))
