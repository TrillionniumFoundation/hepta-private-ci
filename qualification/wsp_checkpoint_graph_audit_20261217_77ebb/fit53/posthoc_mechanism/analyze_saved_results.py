"""Posthoc mechanism analysis of already archived model outputs and fixed DAGs.
No Actor import, forward call, parameter editing, seed generation, or model fitting.
All candidate actions, scores and values are read from prior completed experiments.
"""
from pathlib import Path
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
import argparse,collections,datetime,gzip,hashlib,importlib.util,json,math,sys,time
from fractions import Fraction as F
import numpy as np

ACTIONS=("STOP","WAIT","READ","REPAIR","SUBMIT_0","SUBMIT_1")
ARMS=("exact_raw","exact_q_only","exact_belief_only","frozen_value_safe_compensation")
MARGIN_BINS=("single_legal_action","exact_tie","(0,0.001]","(0.001,0.01]","(0.01,0.05]","(0.05,0.1]","(0.1,0.25]","(0.25,1]",">1")
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def save(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n")
def margin_bin(x):
    if x is None:return MARGIN_BINS[0]
    if x==0:return MARGIN_BINS[1]
    for limit,label in zip((.001,.01,.05,.1,.25,1.),MARGIN_BINS[2:8]):
        if x<=limit:return label
    return MARGIN_BINS[-1]
def distribution(xs):
    a=np.array([x for x in xs if x is not None],dtype=float)
    if not len(a):return dict(n=0)
    return dict(n=len(a),minimum=float(a.min()),p10=float(np.quantile(a,.1)),median=float(np.median(a)),p90=float(np.quantile(a,.9)),maximum=float(a.max()),mean=float(a.mean()))
def sign(x):return int(x>0)-int(x<0)
def mean_se(x):
    a=np.asarray(x,float)
    return dict(n=len(a),mean=float(a.mean()),paired_se=float(a.std(ddof=1)/np.sqrt(len(a))) if len(a)>1 else None,minimum=float(a.min()),maximum=float(a.max()),positive=int(np.count_nonzero(a>0)),negative=int(np.count_nonzero(a<0)),zero=int(np.count_nonzero(a==0)))
def stat_cell():
    return dict(states=0,changed_actions=0,negative_states=0,negative_changed_states=0,negative_unchanged_states=0,negative_with_local_adverse_action=0,negative_with_nonadverse_changed_action=0,local_adverse_actions=0,sum_delta_value=0.,root_weighted_advantage=F(0),root_weighted_negative_advantage=F(0),root_weighted_positive_advantage=F(0))
def update(cell,changed,negative,adv,delta,weighted):
    cell["states"]+=1;cell["changed_actions"]+=int(changed);cell["negative_states"]+=int(negative)
    cell["negative_changed_states"]+=int(negative and changed);cell["negative_unchanged_states"]+=int(negative and not changed)
    cell["negative_with_local_adverse_action"]+=int(negative and adv<0)
    cell["negative_with_nonadverse_changed_action"]+=int(negative and changed and adv>=0)
    cell["local_adverse_actions"]+=int(adv<0)
    cell["sum_delta_value"]+=float(delta)
    cell["root_weighted_advantage"]+=weighted
    if weighted<0:cell["root_weighted_negative_advantage"]+=weighted
    elif weighted>0:cell["root_weighted_positive_advantage"]+=weighted
def finalized(cell,worlds):
    result={k:v for k,v in cell.items() if not isinstance(v,F)}
    for k,v in cell.items():
        if isinstance(v,F):result[k+"_mean_per_world"]=float(v/F(worlds))
    result["negative_state_rate"]=cell["negative_states"]/cell["states"]
    result["changed_action_rate"]=cell["changed_actions"]/cell["states"]
    return result
def summarize(records,worlds):
    overall=stat_cell()
    groups={k:collections.defaultdict(stat_cell) for k in ("tick","budget","tick_budget","old_action","new_action","migration","margin_bin","pending","broken")}
    margins=collections.defaultdict(list);root_visited_negative=0
    for r in records:
        changed=r["old"]!=r["new"];negative=r["delta"]<0
        args=(changed,negative,r["adv"],r["delta"],r["weighted"])
        update(overall,*args)
        keys=dict(tick=str(r["tick"]),budget=str(r["budget"]),tick_budget=f'{r["tick"]}:{r["budget"]}',
                  old_action=ACTIONS[r["old"]],new_action=ACTIONS[r["new"]],
                  migration=ACTIONS[r["old"]]+"→"+ACTIONS[r["new"]],
                  margin_bin=margin_bin(r["margin"]),pending=str(r["pending"]),broken=str(r["broken"]))
        for k,v in keys.items():update(groups[k][v],*args)
        margins["all"].append(r["margin"])
        if changed:margins["changed"].append(r["margin"]);margins["changed_parent_to_new_action_gap"].append(r["pair_margin"])
        if negative:margins["negative"].append(r["margin"])
        if changed and negative:margins["changed_and_negative"].append(r["margin"])
        if r["adv"]<0:margins["local_adverse_action"].append(r["margin"])
        if negative and r["occupancy"]>0:root_visited_negative+=1
    out=finalized(overall,worlds)
    out.update(worlds=worlds,negative_states_with_positive_candidate_root_occupancy=root_visited_negative,
               parent_margin_distributions={k:distribution(v) for k,v in margins.items()},
               groups={kind:{key:finalized(value,worlds) for key,value in sorted(rows.items())} for kind,rows in groups.items()})
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--eight-root",type=Path,required=True)
    ap.add_argument("--extension-root",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    start=time.perf_counter();cpu=time.process_time();args.out.mkdir(parents=True,exist_ok=False)
    public=args.out/"public";private=args.out/"private";public.mkdir();private.mkdir()
    spec=importlib.util.spec_from_file_location("fixed_graph_value_core",args.eight_root/"vendor/fixed_value_core.py")
    valuecore=importlib.util.module_from_spec(spec);spec.loader.exec_module(valuecore)
    test=read(args.eight_root/"results/TEST_RESULTS.json")
    extension=read(args.extension_root/"EXTENSION_RESULTS.json")
    worlds=read(args.eight_root/"results/test_worlds.json")
    assert len(worlds)==len(extension["results"])==32
    started=dict(schema="fit53-posthoc-mechanism-analysis-start-v1",created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        source_sha256=sha(Path(__file__)),main_test_results_sha256=sha(args.eight_root/"results/TEST_RESULTS.json"),
        extension_results_sha256=sha(args.extension_root/"EXTENSION_RESULTS.json"),
        original_worlds_sha256=sha(args.eight_root/"results/test_worlds.json"),
        no_parameter_changes=True,no_model_calls=True,no_world_or_seed_generation=True,
        scope="Posthoc analysis after observing results. Does not supply another independent holdout or a new candidate test.",
        parent_margin_bins=MARGIN_BINS,
        exact_recurrences="One parent-policy value backward pass per frozen world and law; parent Q from those values; candidate occupancy uses archived actions. No candidate value re-evaluation or Actor call.")
    save(public/"ANALYSIS_SCOPE.json",started)
    provenance=[];all_records={arm:{law:[] for law in ("learned","independent")} for arm in ARMS}
    world_rows=[];interaction_rows=[];policy_interaction=collections.Counter();counter={}
    reconstruction_error=0.;score_additivity_error=0.;archival_argmax_rows=0
    exact_pd_checks=0
    for wi,row in enumerate(worlds):
        inp=args.eight_root/"results/test"/f"world_{wi:02d}_inputs.json.gz"
        data=json.loads(gzip.decompress(inp.read_bytes()))
        states=data["states"];masks=np.asarray(data["masks"],bool);n=len(states);root=data["root"]
        original_score=read(args.eight_root/"results/test"/f"world_{wi:02d}_frozen_arms_results.json")
        ext=extension["results"][wi]
        f=args.eight_root/original_score["forward_archive"]["path"]
        e=args.extension_root/ext["forward_archive"]["path"]
        assert sha(f)==original_score["forward_archive"]["sha256"]
        assert sha(e)==ext["forward_archive"]["sha256"]
        with np.load(f) as data_npz:original={k:data_npz[k].copy() for k in data_npz.files}
        with np.load(e) as data_npz:added={k:data_npz[k].copy() for k in data_npz.files}
        assert np.array_equal(original["no_edit_actions"],added["no_edit_actions"])
        assert np.array_equal(original["no_edit_q"],added["no_edit_q"])
        sources={arm:(added if arm==ARMS[-1] else original) for arm in ARMS}
        old=original["no_edit_actions"].astype(int);parent_q=original["no_edit_q"]
        actual=np.where(masks,parent_q,-np.inf).argmax(1);assert np.array_equal(actual,old)
        margins=[]
        for i in range(n):
            legal=np.flatnonzero(masks[i])
            others=[a for a in legal if a!=old[i]]
            margins.append(None if not others else float(parent_q[i,old[i]]-max(parent_q[i,a] for a in others)))
            assert margins[-1] is None or margins[-1]>=0
        for arm in ARMS:
            assert np.array_equal(np.where(masks,sources[arm][arm+"_q"],-np.inf).argmax(1),sources[arm][arm+"_actions"])
            archival_argmax_rows+=n
        # The score components are directly separable; argmax and value need not be.
        cq=original["exact_raw_q"];qq=original["exact_q_only_q"];bq=original["exact_belief_only_q"]
        assert np.array_equal(cq[:,1:4],qq[:,1:4])
        assert np.array_equal(cq[:,4:6],bq[:,4:6])
        assert np.array_equal(qq[:,[0,4,5]],parent_q[:,[0,4,5]])
        assert np.array_equal(bq[:,:4],parent_q[:,:4])
        score_additivity_error=max(score_additivity_error,float(np.max(np.abs(cq-qq-bq+parent_q))))
        ca=original["exact_raw_actions"];qa=original["exact_q_only_actions"];ba=original["exact_belief_only_actions"]
        policy_interaction["states"]+=n
        policy_interaction["combined_differs_from_parent"]+=int(np.count_nonzero(ca!=old))
        policy_interaction["combined_differs_from_both_single_arm_actions"]+=int(np.count_nonzero((ca!=qa)&(ca!=ba)))
        policy_interaction["both_single_arms_keep_parent_but_combined_changes"]+=int(np.count_nonzero((qa==old)&(ba==old)&(ca!=old)))
        policy_interaction["combined_same_as_q_only"]+=int(np.count_nonzero(ca==qa))
        policy_interaction["combined_same_as_belief_only"]+=int(np.count_nonzero(ca==ba))
        arrays=dict(tick=np.asarray([s["tick"] for s in states]),budget=np.asarray([s["budget"] for s in states]),
                    parent_actions=old,parent_margin=np.asarray([np.nan if x is None else x for x in margins]),
                    root=np.asarray(root))
        for lawname,raw in data["raw_laws"].items():
            law=valuecore.prepare_law(raw,states,data["masks"],counter)
            base=valuecore.evaluate(law,old.tolist(),counter,64,1000000)
            assert np.array_equal(np.asarray([float(v) for v in base]),original["no_edit_"+lawname+"_values"])
            root_base=F(original_score["laws"]["no_edit"][lawname]["root_utility_exact"])
            assert base[root]==root_base
            parent_q_exact=[]
            for i in range(n):
                values=[]
                for a in range(6):
                    if not masks[i,a]:values.append(None)
                    elif a in (0,4,5):values.append(law["rewards"][i][a])
                    else:values.append(sum((p*(base[ch]-fee) for p,ch,fee in law["edges"][i][a]),F(0)))
                assert values[old[i]]==base[i]
                parent_q_exact.append(values)
            roots={arm:F(original_score["laws"][arm][lawname]["root_utility_exact"]) for arm in ARMS[:3]}
            interaction=roots["exact_raw"]-roots["exact_q_only"]-roots["exact_belief_only"]+root_base
            interaction_rows.append(dict(world_index=wi,world_id=row["public"]["id"],split=row["split"],law=lawname,
                combined_delta=float(roots["exact_raw"]-root_base),q_only_delta=float(roots["exact_q_only"]-root_base),
                belief_only_delta=float(roots["exact_belief_only"]-root_base),interaction=float(interaction),
                interaction_exact=str(interaction),interaction_sign=sign(interaction)))
            for arm in ARMS:
                archive=sources[arm];a=archive[arm+"_actions"].astype(int).tolist();q=archive[arm+"_q"]
                source_score=ext if arm==ARMS[-1] else original_score
                scored=source_score["laws"][arm][lawname]
                v=archive[arm+"_"+lawname+"_values"]
                base_float=original["no_edit_"+lawname+"_values"]
                delta=v-base_float;negative=delta<0
                assert int(np.count_nonzero(negative))==scored["all_state_negative_count"],"Float sign classification mismatches prior exact count; do not silently classify"
                occupancy=[F(0)]*n;occupancy[root]=F(1)
                for i in range(n):
                    if a[i] in (1,2,3):
                        for p,ch,fee in law["edges"][i][a[i]]:occupancy[ch]+=occupancy[i]*p
                adv=[parent_q_exact[i][a[i]]-base[i] for i in range(n)]
                weighted=[occupancy[i]*adv[i] for i in range(n)]
                root_delta=F(scored["root_utility_exact"])-root_base
                assert sum(weighted,F(0))==root_delta
                exact_pd_checks+=1
                local_records=[]
                for i,s in enumerate(states):
                    downstream=0. if a[i] in (0,4,5) else sum(float(p)*float(delta[ch]) for p,ch,fee in law["edges"][i][a[i]])
                    reconstruction_error=max(reconstruction_error,abs(float(delta[i])-float(adv[i])-downstream))
                    r=dict(world=wi,split=row["split"],index=i,tick=s["tick"],budget=s["budget"],
                           pending=s["pending"] is not None,broken=s["broken"],old=int(old[i]),new=a[i],
                           margin=margins[i],pair_margin=float(parent_q[i,old[i]]-parent_q[i,a[i]]),
                           delta=float(delta[i]),adv=adv[i],weighted=weighted[i],occupancy=occupancy[i])
                    local_records.append(r)
                all_records[arm][lawname].extend(local_records)
                prefix=arm+"_"+lawname
                arrays[prefix+"_actions"]=np.asarray(a)
                arrays[prefix+"_delta_values"]=delta
                arrays[prefix+"_parent_advantage"]=np.asarray(list(map(float,adv)))
                arrays[prefix+"_parent_advantage_exact_sign"]=np.asarray(list(map(sign,adv)),np.int8)
                arrays[prefix+"_candidate_root_occupancy"]=np.asarray(list(map(float,occupancy)))
                arrays[prefix+"_weighted_parent_advantage"]=np.asarray(list(map(float,weighted)))
                world_rows.append(dict(world_index=wi,split=row["split"],law=lawname,arm=arm,states=n,
                    root_delta=float(root_delta),root_delta_exact=str(root_delta),
                    changed_actions=int(np.count_nonzero(np.asarray(a)!=old)),
                    negative_states=int(np.count_nonzero(negative)),
                    negative_states_unchanged_action=sum(r["delta"]<0 and r["old"]==r["new"] for r in local_records),
                    negative_states_local_adverse_action=sum(r["delta"]<0 and r["adv"]<0 for r in local_records),
                    negative_states_changed_nonadverse_action=sum(r["delta"]<0 and r["old"]!=r["new"] and r["adv"]>=0 for r in local_records),
                    local_adverse_actions=sum(x<0 for x in adv),
                    root_negative_advantage_contribution=float(sum((w for w in weighted if w<0),F(0))),
                    root_positive_advantage_contribution=float(sum((w for w in weighted if w>0),F(0))),
                    exact_performance_difference_identity=True))
        np.savez_compressed(private/f"world_{wi:02d}_posthoc_arrays.npz",**arrays)
        provenance.append(dict(world_index=wi,split=row["split"],input_path=str(inp),input_sha256=sha(inp),
            original_forward_path=str(f),original_forward_sha256=sha(f),extension_forward_path=str(e),extension_forward_sha256=sha(e)))
        print(json.dumps(dict(posthoc_world=wi,states=n,no_model_calls=True)),flush=True)
    aggregate={}
    interactions={}
    for split in ("iid","ood","mixed"):
        nworlds=32 if split=="mixed" else 16
        aggregate[split]={};interactions[split]={}
        for arm in ARMS:
            aggregate[split][arm]={}
            for lawname in ("learned","independent"):
                rs=[r for r in all_records[arm][lawname] if split=="mixed" or r["split"]==split]
                aggregate[split][arm][lawname]=summarize(rs,nworlds)
        for lawname in ("learned","independent"):
            rs=[r for r in interaction_rows if r["law"]==lawname and (split=="mixed" or r["split"]==split)]
            interactions[split][lawname]={k:mean_se([r[k] for r in rs]) for k in ("combined_delta","q_only_delta","belief_only_delta","interaction")}
    results=dict(schema="fit53-posthoc-mechanism-analysis-v1",scope=started,
        aggregate=aggregate,root_interactions=interactions,root_interaction_worlds=interaction_rows,
        world_summaries=world_rows,policy_interaction=dict(policy_interaction),
        validation=dict(archived_candidate_action_argmax_rows=archival_argmax_rows,
            score_component_isolation_exact=True,score_additivity_max_roundoff=score_additivity_error,
            negative_state_counts_match_original_exact_reports=True,
            exact_root_performance_difference_identities=exact_pd_checks,
            floating_all_state_bellman_decomposition_max_residual=reconstruction_error),
        costs=dict(analysis_cpu_seconds=time.process_time()-cpu,analysis_wall_seconds=time.perf_counter()-start,
            new_actor_calls=0,new_candidate_evaluations=0,new_seed_draws=0,parameter_changes=0,
            offline_parent_value_passes=counter["fresh_value_passes"],
            offline_parent_value_updates=counter["fresh_value_updates"],
            candidate_occupancy_passes=exact_pd_checks,
            note="Counter labels from original fixed_value_core are mapped to offline analysis; these are not new fresh tests."),
        interpretation=dict(
            root_interaction="I=V_QB-V_Q-V_B+V_parent. Exact per-world rational arithmetic; SE is descriptive.",
            local_advantage="Q_parent(s,archived_candidate_action)-V_parent(s); continuation follows parent, not oracle optimal policy.",
            regression_decomposition="deltaV=parent_advantage+expected_child_deltaV; local negative action and downstream propagation are reported separately.",
            occupancy_identity="Root delta=sum_s d_candidate(s)*parent_advantage(s,candidate_action), checked exactly for all 256 world/arm/law cells.",
            state_counts="Unweighted complete reachable-under-any-action enumerated states; not independent samples, not deployment occupancy.",
            safety="Posthoc mechanism evidence only; no significance tests, no new holdout or improved-candidate claim.",
            ninth_identifiability="The stored ninth arm cannot causally separate its W1 deletion from its Q compensation; no unmeasured fresh ablation is synthesized."))
    save(public/"MECHANISM_RESULTS.json",results)
    save(private/"INPUT_PROVENANCE.json",provenance)
    save(public/"ANALYSIS_COMPLETED.json",dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        source_sha256=sha(Path(__file__)),results_sha256=sha(public/"MECHANISM_RESULTS.json"),
        input_worlds=32,states=policy_interaction["states"],new_actor_calls=0,no_weight_changes=True))
    print(json.dumps(dict(complete=True,costs=results["costs"],root_interactions=interactions["mixed"],policy_interaction=dict(policy_interaction)),ensure_ascii=False))
if __name__=="__main__":main()

