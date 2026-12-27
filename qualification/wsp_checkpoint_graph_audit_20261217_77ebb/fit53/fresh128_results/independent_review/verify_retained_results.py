"""Independent custody/statistic audit of completed Fresh128 files.
No evaluator, Actor, generator, optimizer, science RNG or source-runner imports.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
import argparse,hashlib,json,gzip,io,tarfile,math,time
import numpy as np

ARMS=("parent","repair_full","charge_zero","charge_zero_plus_new_belief",
      "charge_zero_plus_new_q","prior_frozen_exact","prior_frozen_gradient")
LAWS=("independent","learned")
EXPECTED_RESULT="f3b00a9fc5bf584fab96abdb621de413664f5b4473ac3e23892cc8120853f17a"
EXPECTED_PROTOCOL="936b046ef829a258bea8c729490a5a4fb21ed89924d5b8e260c7736dfa69e893"
EXPECTED_AGGREGATES="8c7ea5b4d2ba5794653715c00950d9db2b47e927d5597e3bedd70e054aaf89ab"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(test,message):
    if not test:raise AssertionError(message)
def frac(x):
    need(type(x) is list and len(x)==2,"fraction shape")
    n,d=(int(v,16) for v in x)
    need(d>0,"positive fraction denominator")
    return F(n,d)
def packed(x):return [hex(x.numerator),hex(x.denominator)]
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,required=True);ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args();began=time.monotonic();root=args.root.resolve();run=root/"run"
    result_bytes=(run/"RESULT.json").read_bytes();agg_bytes=(run/"WORLD_AGGREGATES.private.json").read_bytes()
    protocol_bytes=(root/"PROTOCOL_FROZEN.json").read_bytes()
    need(sha(result_bytes)==EXPECTED_RESULT,"fixed final result")
    need(sha(agg_bytes)==EXPECTED_AGGREGATES,"fixed aggregate")
    need(sha(protocol_bytes)==EXPECTED_PROTOCOL,"fixed pre-entropy protocol")
    result=json.loads(result_bytes);aggregates=json.loads(agg_bytes);protocol=json.loads(protocol_bytes)
    need(result["protocol_sha256"]==EXPECTED_PROTOCOL,"result protocol")
    need(result["status"]=="COMPLETED" and len(aggregates)==128,"completed 128 worlds")
    need(tuple(result["arms"])==ARMS and tuple(result["laws"])==LAWS,"frozen seven arms and two laws")
    need(result["source_pins"]==protocol["source_pins"],"source pins in result")
    source_count=0
    for name,expected in protocol["source_pins"].items():
        need(sha((root/name).read_bytes())==expected,"pinned source bytes: "+name);source_count+=1
    prepared_raw=(root/"ARMS_PREPARED.json").read_bytes();prepared=json.loads(prepared_raw)
    need(sha(prepared_raw)==protocol["arms_prepared_sha256"],"frozen arm preparation")
    need(set(prepared["arms"])==set(ARMS),"prepared arm set")
    arm_hashes={}
    for arm in ARMS:
        item=prepared["arms"][arm];b=(root/item["path"]).read_bytes()
        need(len(b)==item["bytes"] and sha(b)==item["sha256"],"frozen arm bytes: "+arm)
        arm_hashes[arm]=item["sha256"]
    need(arm_hashes["repair_full"]==protocol["selected_candidate_gzip_sha256"],"selected full candidate identity")
    ag={(w["split"],w["index"]):w for w in aggregates}
    need(len(ag)==128 and set(ag)=={(d,i) for d in ("iid","ood") for i in range(64)},"exact world index coverage")
    need(len(result["world_archives"])==128,"exact archive count")
    members_checked=0;states=0;value_words=0;archive_bytes=0;forward_rows=0
    roots={(d,a,l):[] for d in ("iid","ood") for a in ARMS for l in LAWS}
    bad_worlds={(d,a):0 for d in ("iid","ood") for a in ARMS}
    state_counts={(d,a,l):[0,0] for d in ("iid","ood") for a in ARMS for l in LAWS}
    action_changes={(d,a):0 for d in ("iid","ood") for a in ARMS}
    seen=set()
    for rec in result["world_archives"]:
        path=run/rec["path"];raw=path.read_bytes()
        need(len(raw)==rec["bytes"] and sha(raw)==rec["sha256"],"archive identity: "+rec["path"])
        archive_bytes+=len(raw)
        with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as tar:
            entries=tar.getmembers();names=[e.name for e in entries]
            need(len(names)==len(set(names)) and all(e.isfile() for e in entries),"regular unique tar members")
            need(all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in names),"bounded tar names")
            need(set(names)=={"EXACT_VALUE_INDICES.private.npz","EXACT_VALUE_TABLE.private.json.gz",
                "FULL_FORWARD.private.npz","INPUTS.private.json.gz","WORLD_CONTENT_MANIFEST.json","WORLD_RESULT.private.json"},"complete per-world six files")
            data={n:tar.extractfile(n).read() for n in names}
        manifest=json.loads(data["WORLD_CONTENT_MANIFEST.json"])["files"]
        need(set(x["path"] for x in manifest)==set(names)-{"WORLD_CONTENT_MANIFEST.json"},"complete member manifest")
        for item in manifest:
            b=data[item["path"]];need(len(b)==item["bytes"] and sha(b)==item["sha256"],"manifest member SHA");members_checked+=1
        w=json.loads(data["WORLD_RESULT.private.json"]);key=(w["split"],w["index"])
        need(key in ag and key not in seen and w==ag[key],"archive-to-aggregate identity")
        seen.add(key);d=key[0];n=w["states"];rt=w["root"]
        need(type(n)is int and n>0 and type(rt)is int and 0<=rt<n,"state/root domain")
        need(set(w["arms"])==set(ARMS) and w["rounding_guard_after_world"]==0,"all arms and rounding readback")
        states+=n
        tabledoc=json.loads(gzip.decompress(data["EXACT_VALUE_TABLE.private.json.gz"]))
        need(tabledoc["schema"]=="interned-exact-fraction-values-v1","lossless rational format")
        table=[frac(x) for x in tabledoc["table"]]
        with np.load(io.BytesIO(data["EXACT_VALUE_INDICES.private.npz"]),allow_pickle=False) as z:
            expected={a+"__"+l for a in ARMS for l in LAWS}
            need(set(z.files)==expected,"complete 14 value vectors")
            vi={k:z[k].copy() for k in z.files}
        for k,row in vi.items():
            need(row.shape==(n,) and row.dtype==np.dtype("uint32") and int(row.max())<len(table),"value-vector bounds")
            value_words+=n
        with np.load(io.BytesIO(data["FULL_FORWARD.private.npz"]),allow_pickle=False) as z:
            legal=z["legal_masks"];need(legal.shape==(n,6) and legal.dtype==np.dtype("bool") and bool(legal.any(axis=1).all()),"saved legal mask")
            parent_actions=z["parent__actions"].copy()
            for a in ARMS:
                q=z[a+"__q"];actions=z[a+"__actions"]
                need(q.shape==(n,6) and bool(np.isfinite(q).all()) and actions.shape==(n,),"complete stored forward")
                need(np.array_equal(np.where(legal,q,-np.inf).argmax(axis=1),actions),"first-max action agrees with already-saved q")
                changed=int(np.count_nonzero(actions!=parent_actions))
                need(changed==w["arms"][a]["changed_actions"],"changed action count")
                action_changes[d,a]+=changed;forward_rows+=n
        R=F(101,40)+F(1,2**48) if d=="iid" else F(61,20)+F(1,2**48)
        for a in ARMS:
            world_failed=False
            need(set(w["arms"][a]["laws"])==set(LAWS),"all laws saved")
            for l in LAWS:
                idx=vi[a+"__"+l];base=vi["parent__"+l]
                av=table[int(idx[rt])];bv=table[int(base[rt])];delta=av-bv
                lw=w["arms"][a]["laws"][l]
                need(av==frac(lw["root_value_exact"]) and delta==frac(lw["root_delta_exact"]),"saved exact root arithmetic")
                need(float(delta)==lw["root_delta"],"root display agrees")
                neg=pos=0
                for ai,bi in zip(idx,base):
                    x,y=table[int(ai)],table[int(bi)]
                    need(F(1)-R<=x<=1,"declared full-value support")
                    neg+=x<y;pos+=x>y
                need(neg==lw["negative_states"] and pos==lw["positive_states"],"exact full-state sign counts")
                roots[d,a,l].append(delta);state_counts[d,a,l][0]+=neg;state_counts[d,a,l][1]+=pos
                world_failed|=neg>0
            need(world_failed==w["arms"][a]["any_law_any_state_regression"],"whole-world failure event")
            bad_worlds[d,a]+=world_failed
    need(len(seen)==128 and states==result["complete_states"]==56097,"complete unique archive coverage/state total")
    need(forward_rows==result["new_actor_calls"]==7*states,"saved forward rows vs reported Actor calls")
    need(value_words==result["value_cost"]["fresh_value_updates"]==14*states,"saved exact values vs reported updates")
    need(result["value_cost"]["fresh_value_passes"]==128*14,"reported complete value passes")
    ln2lo=sum((F(2,(2*j+1)*3**(2*j+1)) for j in range(64)),F(0))
    ln2hi=ln2lo+F(9,4*129*3**129)
    primary=[];descriptive=[]
    for d in ("iid","ood"):
        R=F(101,40)+F(1,2**48) if d=="iid" else F(61,20)+F(1,2**48)
        need(F(protocol["support_radius"][d])==R,"protocol proved support")
        for a in ARMS:
            summary=result["summary"][d]["arms"][a]
            need(bad_worlds[d,a]==summary["any_law_any_state_regression_worlds"],"world failure aggregation")
            need(action_changes[d,a]==summary["changed_actions"],"action aggregation")
            for l in LAWS:
                vals=roots[d,a,l];s=summary["laws"][l];mean=sum(vals,F(0))/64
                signs=(sum(v<0 for v in vals),sum(v==0 for v in vals),sum(v>0 for v in vals))
                need(len(vals)==s["n_worlds"]==64 and mean==frac(s["mean_exact"]) and float(mean)==s["mean"],"world-weighted exact mean")
                need(signs==(s["negative_worlds"],s["zero_worlds"],s["positive_worlds"]),"root sign aggregation")
                need(state_counts[d,a,l]==[s["all_state_negative_count"],s["all_state_positive_count"]],"state sign aggregation")
                if a=="repair_full":
                    predicate=mean>0 and 64*mean**2>14*R**2*ln2hi
                    need(predicate is s["exact_hoeffding_positive"] and frac(s["support_radius_exact"])==R,"exact primary predicate")
                    lcb=frac(s["lcb_dyadic_outer_lower_exact"]);penalty=(mean-lcb)/R;x=F(14,64)*ln2hi;step=F(1,2**60)
                    need(penalty>=0 and penalty*penalty>=x and (penalty-step)**2<x,"tight outward dyadic sqrt")
                    need(F(s["lcb_dyadic_outer_lower"])<=lcb,"outward float display")
                    primary.append({"domain":d,"law":l,"n_worlds":64,"mean":float(mean),"mean_exact":packed(mean),
                        "negative_roots":signs[0],"zero_roots":signs[1],"positive_roots":signs[2],
                        "negative_states_descriptive":state_counts[d,a,l][0],"positive_states_descriptive":state_counts[d,a,l][1],
                        "exact_hoeffding_positive":predicate,"reported_outward_lcb":s["lcb_dyadic_outer_lower"],
                        "any_law_any_state_failure_worlds":bad_worlds[d,a]})
                else:
                    descriptive.append({"domain":d,"arm":a,"law":l,"mean":float(mean),"negative_roots":signs[0],"zero_roots":signs[1],"positive_roots":signs[2]})
        for l in LAWS:
            vals=[x-b-q+w for x,b,q,w in zip(roots[d,"repair_full",l],roots[d,"charge_zero_plus_new_belief",l],roots[d,"charge_zero_plus_new_q",l],roots[d,"charge_zero",l])]
            stored=result["summary"][d]["BxQ_interaction_on_charge_zero_background"][l]
            need(sum(vals,F(0))/64==frac(stored["mean_exact"]),"descriptive interaction exact mean")
            need(sum(v<0 for v in vals)==stored["negative_worlds"] and sum(v>0 for v in vals)==stored["positive_worlds"],"interaction signs")
    gates=[x["exact_hoeffding_positive"] for x in primary]
    need(len(gates)==4 and all(gates)==result["primary_family"]["research_mean_gate_pass"]==False,"four endpoint family result")
    need(result["primary_family"]["alpha_each"]=="1/128" and result["primary_family"]["union_bound"]=="1/32","frozen alpha accounting")
    need(result["native_ndu_admission_or_deployment"] is False and result["selection_or_weight_adjustment_on_holdout"] is False,"no deployment or selection")
    entropy=json.loads((run/"ENTROPY_COMPLETE.json").read_bytes())
    tape=(run/"ENTROPY_TAPE.private.bin").read_bytes()
    need(len(tape)==entropy["bytes"]==131072 and sha(tape)==entropy["sha256"],"retained original entropy identity only")
    need(sha((run/"RESULT.json").read_bytes())==EXPECTED_RESULT and sha((run/"WORLD_AGGREGATES.private.json").read_bytes())==EXPECTED_AGGREGATES,"final files remain unchanged")
    output={"schema":"fit53-fresh128-independent-result-review.v1","ok":True,
        "input_sha256":{"RESULT.json":EXPECTED_RESULT,"WORLD_AGGREGATES.private.json":EXPECTED_AGGREGATES,"PROTOCOL_FROZEN.json":EXPECTED_PROTOCOL,
           "ordered_world_archive_manifest":sha(canonical(result["world_archives"]))},
        "frozen_arm_sha256":arm_hashes,"verified_source_files":source_count,"verified_world_archives":128,
        "verified_archive_bytes":archive_bytes,"verified_inner_file_hashes":members_checked,
        "worlds_per_domain":{"iid":64,"ood":64},"states_descriptive":states,"saved_forward_rows":forward_rows,
        "saved_exact_value_entries":value_words,"complete_arm_law_vectors":128*14,
        "primary_endpoints":primary,"all_four_primary_pass":all(gates),"descriptive_references":descriptive,
        "independent_recomputed":"From retained exact rational value tables/indices and saved q/action arrays; no Actor, DAG evaluation or generator import.",
        "scope":["Sampling unit is one complete world; 56,097 states are descriptive and not IID observations.",
        "Four fixed domain-by-law root endpoints have n=64 each. All four conservative exact Hoeffding predicates fail; observed positive means are not a significant superiority or native NDU admission claim.",
        "Reference exact/gradient arms used different design objectives and budgets; their observed means are descriptive, not a matched training-vs-editing causal claim.",
        "World failure means at least one exact negative state under either law. It is distinct from a negative root and from the primary mean test.",
        "Hash checks verify retained identity/completeness, not entropy independence, market realism, production safety or compiler/numerical correctness.",
        "No new samples, no refitting, no threshold change and no additional scientific comparison."],
        "reviewer_actor_calls":0,"reviewer_dag_evaluations":0,"reviewer_world_generation":0,"reviewer_entropy_calls":0,
        "wall_seconds":time.monotonic()-began,"checker_sha256":sha(Path(__file__).read_bytes())}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x") as out:json.dump(output,out,sort_keys=True,indent=2,allow_nan=False);out.write("\n")
    print(json.dumps({k:output[k] for k in ("ok","verified_world_archives","verified_inner_file_hashes","states_descriptive","saved_forward_rows","saved_exact_value_entries","all_four_primary_pass","wall_seconds")},sort_keys=True))
if __name__=="__main__":main()
