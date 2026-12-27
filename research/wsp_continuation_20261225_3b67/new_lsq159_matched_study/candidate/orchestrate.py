"""Explicit independently approved phases; never runs the next phase automatically."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import gzip
import io
import json
import time
from common import (require, read, wire, identity, write_new, numeric_profile,
                    DIRECT, ADAM, POLICIES, exact_norm2, duration, safe_relative)

class Outputs:
    def __init__(self,root,maximum):
        self.root=Path(root)
        self.root.mkdir(exist_ok=False)
        self.maximum,self.used,self.files=maximum,0,{}
    def put(self,name,raw):
        safe_relative(name)
        limit=self.maximum if name in ("RESULT.json","SEALED.json") else self.maximum-(4<<20)
        require(name not in self.files and self.used+len(raw)<=limit,"PHASE_OUTPUT_BUDGET")
        pin=write_new(self.root/name,raw)
        self.files[name]=pin
        self.used+=len(raw)
        return pin
    def json(self,name,value):
        return self.put(name,wire(value))

def arrays(np,**values):
    target=io.BytesIO()
    np.savez(target,**values)
    return target.getvalue()

def context(np,package,a):
    from loader import load_learned,load_actor
    interfaces=load_learned(np,package/"assets/learned",a["learned_sources"],a["generator"])
    actor=load_actor(np,interfaces,package/"assets/checkpoint.json.gz",a["checkpoint"],
                     a["checkpoint_decoded"])
    return interfaces,actor

def phase_input_check(package,a,evaluation=False):
    pins={**{"assets/learned/"+k:v for k,v in a["learned_sources"].items()},
          "assets/learned/generator.json":a["generator"],
          "assets/checkpoint.json.gz":a["checkpoint"]}
    if evaluation:
        pins.update({"assets/evaluation/"+k:v for k,v in a["evaluation_sources"].items()})
    for name,pin in pins.items():
        read(package/name,pin)
    return pins

def saved_proposals(root,phase,pin):
    raw=read(Path(root)/phase/"PROPOSALS.private.json",pin)
    rows=json.loads(raw)
    require(type(rows) is list,"PRIOR_PROPOSALS")
    return rows

def train(np,package,runroot,p,out,a,profile):
    from graph import learned_world
    from exact import features,restricted_teacher
    from gram import StreamingGram
    from sampler import sample
    interfaces,actor=context(np,package,a)
    rows,sampling=sample(np,interfaces,"train",p["namespace"],
                        [("iid",i) for i in range(p["train_worlds"])],out.put)
    proposal_pin=out.json("PROPOSALS.private.json",rows)
    out.json("SAMPLING.json",sampling)
    counts=Counter()
    builder=StreamingGram(np,p["train_worlds"],p["fit_constraints"]["ridge"])
    eta=F(p["risk_eta"])
    diagnostics=[]
    for number,record in enumerate(rows):
        start=time.monotonic(),time.process_time()
        world,law,post,aug,hidden,parent,e6=learned_world(np,record["public"],interfaces,actor,counts)
        require(counts["augmented_states"]<=p["train_worlds"]*32768,"TOTAL_TRAIN_AUGMENTED_CAP")
        physical,phi=features(np,hidden,world["states"],aug["keys"],eta)
        counts["feature53_rows"] += len(phi)
        require(counts["feature53_rows"]<=p["train_worlds"]*32768,"TOTAL_TRAIN_FEATURE_CAP")
        aug["eta"]=eta
        targets,mask,actions,diag=restricted_teacher(np,law,post,aug,phi,parent,counts,capture_values=(number==0))
        builder.update(phi,targets,mask)
        prefix=f"worlds/{number:04d}"
        raw=wire(world)
        require(len(raw)<=16<<20,"RAW_TRAIN_WORLD_LIMIT")
        world_pin=out.put(prefix+".json.gz",gzip.compress(raw,mtime=0))
        array_pin=out.put(prefix+".npz",arrays(np,hidden49=hidden,parent4=parent,
            e6_actions=e6,physical_index=physical,phi53=phi,
            target_residual3=targets,legal_target_mask=mask))
        keys_pin=out.json(prefix+".fees.json",[[i,str(fee)] for i,fee in aug["keys"]])
        diag.update(world=number,source_proposal=identity(wire(record)),
                    world_file=world_pin,array_file=array_pin,fee_keys=keys_pin,
                    preparation_time=duration(start))
        out.json(prefix+".teacher.json",diag)
        if (number+1)%16==0:
            print(json.dumps({"phase":"train","worlds_complete":number+1,"output_bytes":out.used}),flush=True)
        diagnostics.append({k:diag[k] for k in (
            "world","lost_terminal_freedom_root_gap","max_exact_residual_to_f64_error",
            "restricted_teacher_actions_changed_by_residual_F64_rounding","nodes","target_words","preparation_time")})
    binding={"fit_constraints":p["fit_constraints"],"risk_eta":p["risk_eta"],
             "source_manifest":p["source_manifest"],"checkpoint":a["checkpoint"],
             "TRAIN_proposals":proposal_pin,"numeric_profile":profile,
             "teacher":"actual-fixed-terminal restricted oracle; common inclusive-call cost"}
    require(len(wire(binding))<=32768 and out.used+131072<=out.maximum-(4<<20),
            "GRAM_OUTPUT_RESERVE")
    builder.finish(out.root/"GRAM",binding)
    for name in ("G.f64le","b.f64le","c.f64le","GRAM.json"):
        raw=read(out.root/"GRAM"/name)
        require(out.used+len(raw)<=out.maximum,"GRAM_PHASE_BYTES")
        out.files["GRAM/"+name]=identity(raw);out.used+=len(raw)
    gram_pin=out.files["GRAM/GRAM.json"]
    for arm in (DIRECT,ADAM):
        out.json(arm+".FIT_REQUEST.private.json",{
            "schema":"hepta.learned-lsq159.fit-request.v1","arm":arm,
            "gram_directory":str((out.root/"GRAM").resolve()),
            "gram_manifest":gram_pin,"constraints":p["fit_constraints"],
            "numeric_profile":profile,"output_bytes":32<<20})
    return {"counts":dict(counts),"shared_preparation":True,"worlds":len(rows),
            "GRAM":gram_pin,"proposal":proposal_pin,"teacher_diagnostics":diagnostics,
            "model_backward_calls":0,"independent_law_files_opened":0,
            "complete_policy_PMFs":0,"common_primitive_audit":interfaces.checked_audit,
            "fit_workers_receive_only_sealed_G_b_c_and_constraint_packet":True}

def load_fit(np,root,arm,expected_result,gram_pin,constraints,expected_profile):
    location=Path(root)/("fit_direct" if arm==DIRECT else "fit_adam")
    raw=read(location/"RESULT.json",expected_result)
    result=json.loads(raw)
    require(result["completed"] is True and result["arm"]==arm and result["gram"]==gram_pin
            and result["certificate"]["exact_feasible"] is True
            and result["numeric_profile"]==expected_profile,"COMPLETE_MATCHED_FIT")
    read(location/"SPD_CERTIFICATE.json",result["SPD_certificate"],32<<20)
    b=read(location/"parameters.f64le",result["parameter"])
    require(len(b)==1272,"PARAMETER_EXTENT")
    d=np.frombuffer(b,dtype="<f8").reshape(3,53).copy()
    require(exact_norm2(np,d)<=F(constraints["radius"])**2,"FIT_EXACT_RADIUS_RECHECK")
    return d,result["parameter"],raw

def selection(np,package,runroot,p,out,a,profile,bindings):
    from sampler import sample
    from selection import SelectionStatistics,menu_key,SCALES
    from lazy_eval import ReachableWorld
    from exact import encode_pmf
    endpoints,endpoint_pins={},{}
    for arm in (DIRECT,ADAM):
        d,pin,_=load_fit(np,runroot,arm,bindings["fit_results"][arm],
                         bindings["gram_manifest"],p["fit_constraints"],profile)
        endpoints[arm],endpoint_pins[arm]=d,pin
    stats=SelectionStatistics(package/"statistics_assets",p["selection_worlds"],endpoint_pins)
    parameters={}
    menu_pins={}
    for arm in (DIRECT,ADAM):
        for i,scale in enumerate(SCALES):
            key=menu_key(arm,i)
            if key in menu_pins:
                continue
            d=(np.zeros((3,53),dtype="<f8") if scale==0
               else np.asarray(endpoints[arm]*float(scale),dtype="<f8"))
            require(exact_norm2(np,d)<=F(p["fit_constraints"]["radius"])**2,"MENU_RADIUS")
            menu_pins[key]=out.put("menus/"+key+".f64le",d.tobytes(order="C"))
            if key!="zero159":
                parameters[key]=d
    menu_seal=out.json("MENUS_FROZEN.json",{
        "endpoint_pins":endpoint_pins,"menus":menu_pins,"scales":list(map(str,SCALES)),
        "fixed_risk_eta":p["risk_eta"],"selection_data_not_acquired_yet":True})
    train_rows=saved_proposals(runroot,"train",bindings["train_proposals"])
    known=frozenset(r["signature_sha256"] for r in train_rows)
    interfaces,actor=context(np,package,a)
    records,sampling=sample(np,interfaces,"selection",p["namespace"],
          [("iid",i) for i in range(p["selection_worlds"])],out.put,known)
    proposal_pin=out.json("PROPOSALS.private.json",records)
    out.json("SAMPLING.json",sampling)
    counts=Counter()
    for number,record in enumerate(records):
        world=ReachableWorld(np,record["public"],interfaces,actor,parameters,F(p["risk_eta"]))
        require(set(world.oracles)=={"learned"},"SELECTION_LEARNED_ONLY")
        ds={label:world.evaluate("learned",label) for label in stats.labels}
        raw=wire({"proposal":identity(wire(record)),
                  "learned":{k:encode_pmf(v) for k,v in ds.items()},
                  "counts":dict(world.counts),"shared_computation_CPU_phases":dict(world.phases)})
        require(len(raw)<=1<<20,"SELECTION_WORLD_SERIALIZATION_LIMIT")
        out.put(f"worlds/{number:04d}.json",raw)
        stats.update(ds)
        if (number+1)%8==0:
            print(json.dumps({"phase":"selection","worlds_complete":number+1,"output_bytes":out.used}),flush=True)
        counts.update(world.counts)
        require(counts["unique_augmented_states"]<=p["selection_worlds"]*32768
                and counts["unique_physical_states"]<=p["selection_worlds"]*5461
                and counts["complete_conditional_PMFs"]<=p["selection_worlds"]*10,
                "TOTAL_SELECTION_WORK_BUDGET")
    summary=stats.report()
    summary_pin=out.json("SELECTION_SUMMARY.json",summary)
    candidate_pins={}
    for arm,choice in summary["choices"].items():
        raw=read(out.root/"menus"/(choice["label"]+".f64le"),menu_pins[choice["label"]])
        candidate_pins[arm]=out.put("candidates/"+arm+".f64le",raw)
    seal={"schema":"hepta.learned-lsq159.final-candidates.v1","stage":"candidates_frozen",
          "selection_law":"learned","candidates":candidate_pins,"risk_eta":p["risk_eta"],
          "E6_checkpoint":a["checkpoint"],"source_manifest":p["source_manifest"],
          "constraints":p["fit_constraints"],"numeric_profile":profile,
          "TRAIN_proposals":bindings["train_proposals"],"selection_proposals":proposal_pin,
          "fit_results":bindings["fit_results"],"menu_seal":menu_seal,
          "selection_summary":summary_pin,"TEST_not_acquired":True,
          "policy_class":"fixed E6 encoder, three 53-coordinate residual continuation rows, fixed terminal decoder",
          "production_adoption":False}
    candidate_manifest=out.json("CANDIDATES_FROZEN.json",seal)
    return {"counts":dict(counts),"selection_summary":summary_pin,
            "candidate_manifest":candidate_manifest,"candidates":candidate_pins,
            "proposal":proposal_pin,"fixed_old_independent_law_not_loaded":True,
            "population_qualification":False,"production_adoption":False}

def test(np,package,runroot,p,out,a,profile,bindings):
    from sampler import sample
    from loader import load_independent_tables
    from lazy_eval import ReachableWorld
    from pair_gate import PairedPopulationStatistics
    from describe import EmpiricalMixtures
    from exact import encode_pmf
    selection_root=Path(runroot)/"selection"
    frozen_raw=read(selection_root/"CANDIDATES_FROZEN.json",bindings["candidate_manifest"])
    frozen=json.loads(frozen_raw)
    require(frozen["stage"]=="candidates_frozen" and frozen["selection_law"]=="learned"
            and frozen["numeric_profile"]==profile and frozen["risk_eta"]==p["risk_eta"]
            and frozen["source_manifest"]==p["source_manifest"]
            and frozen["E6_checkpoint"]==a["checkpoint"],"COMPLETE_FINAL_CANDIDATE_BINDING")
    parameters={}
    for arm in (DIRECT,ADAM):
        raw=read(selection_root/"candidates"/(arm+".f64le"),frozen["candidates"][arm])
        require(len(raw)==1272,"FINAL_CANDIDATE_EXTENT")
        d=np.frombuffer(raw,dtype="<f8").reshape(3,53).copy()
        require(exact_norm2(np,d)<=F(p["fit_constraints"]["radius"])**2,"FINAL_CANDIDATE_RADIUS")
        parameters[arm]=d
    # Only after complete candidate and actual parameter gates may TEST read evaluation bytes.
    phase_input_check(package,a,evaluation=True)
    stats=PairedPopulationStatistics(package/"statistics_assets",
        expected_pairs=p["test_pairs"],evidence_scope="prospective-fixed-pairs-external-provenance-required",
        candidate_eta=p["risk_eta"],candidate_bindings=frozen["candidates"])
    descriptive=EmpiricalMixtures(stats,p["test_pairs"])
    interfaces,actor=context(np,package,a)
    independent=load_independent_tables(np,interfaces,actor,package/"assets/evaluation",
        a["evaluation_sources"],frozen_raw,bindings["candidate_manifest"])
    prior=saved_proposals(runroot,"train",frozen["TRAIN_proposals"])
    prior+=saved_proposals(runroot,"selection",frozen["selection_proposals"])
    known=frozenset(r["signature_sha256"] for r in prior)
    schedule=[(split,i) for i in range(p["test_pairs"]) for split in ("iid","ood")]
    records,sampling=sample(np,interfaces,"test",p["namespace"],schedule,out.put,known)
    proposal_pin=out.json("PROPOSALS.private.json",records)
    out.json("SAMPLING.json",sampling)
    counts=Counter()
    record_map=[]
    serialized_sizes=[]
    for pair_id in range(p["test_pairs"]):
        pair={}
        for half,split in enumerate(("iid","ood")):
            proposal=records[2*pair_id+half]
            require(proposal["split"]==split and proposal["index"]==pair_id
                    and proposal["pair_id"]==pair_id,"SAVED_PAIR_SOURCE_MAPPING")
            world=ReachableWorld(np,proposal["public"],interfaces,actor,parameters,
                                 F(p["risk_eta"]),independent)
            require(tuple(world.oracles)==("learned","independent"),"TEST_TWO_LAWS")
            laws={law:{label:encode_pmf(world.evaluate(law,label)) for label in POLICIES}
                  for law in ("learned","independent")}
            record={"split":split,"index":pair_id,"pair_id":pair_id,
                "name":proposal["public"]["id"],"source_proposal":identity(wire(proposal)),
                "source_signature_sha256":proposal["signature_sha256"],
                "candidate_manifest":bindings["candidate_manifest"],"laws":laws}
            raw=wire(record)
            # Extent is checked before any JSON or large-rational parsing by statistics.
            require(len(raw)<=262144,"TEST_WORLD_RECORD_256KiB_LIMIT")
            name=f"worlds/{pair_id:04d}_{split}.json"
            pin=out.put(name,raw)
            checked=read(out.root/name,pin,262144)
            decoded=json.loads(checked)
            require(decoded["pair_id"]==pair_id and decoded["index"]==pair_id
                    and decoded["split"]==split
                    and decoded["name"]==proposal["public"]["id"]
                    and decoded["source_proposal"]==identity(wire(proposal))
                    and decoded["candidate_manifest"]==bindings["candidate_manifest"],
                    "RECORD_PROVENANCE_BEFORE_STATISTICS")
            pair[split]=decoded
            record_map.append({"pair_id":pair_id,"split":split,"path":name,"identity":pin,
                               "source_proposal":identity(wire(proposal))})
            serialized_sizes.append(len(raw))
            counts.update(world.counts)
            require(counts["unique_augmented_states"]<=2*p["test_pairs"]*32768
                    and counts["feature53_rows"]<=2*p["test_pairs"]*32768
                    and counts["unique_physical_states"]<=2*p["test_pairs"]*5461
                    and counts["complete_conditional_PMFs"]<=8*2*p["test_pairs"],
                    "TOTAL_TEST_WORK_BUDGET")
        stats.accumulate_pair(pair_id,pair["iid"],pair["ood"])
        descriptive.update(pair["iid"])
        descriptive.update(pair["ood"])
        if (pair_id+1)%64==0:
            print(json.dumps({"phase":"test","pairs_complete":pair_id+1,"output_bytes":out.used}),flush=True)
        out.json(f"pair_progress/{pair_id:04d}.json",
                 {"pair_id":pair_id,"both_records_committed":True,
                  "moment_counts":{k:v.count for k,v in stats.moments.items()}})
    report=stats.report()
    out.json("PAIRED_STATISTICS.json",report)
    out.json("EMPIRICAL_MIXTURE_METRICS.json",descriptive.report())
    primary=[r for r in report["summaries"] if r["cohort"]=="pooled" and r["candidate"]==DIRECT]
    require(len(primary)==6,"SIX_PREDECLARED_PRIMARY_ROWS")
    out.json("PRIMARY_ENDPOINTS.json",{"rows":primary,
        "all_six_finite_sample_gates_pass":all(r["finite_sample_inequalities_pass"] for r in primary),
        "production_adoption":False,"requires_complete_trusted_execution_receipt":True})
    out.json("MOMENTS.json",{k:v.record() for k,v in stats.moments.items()})
    out.json("RECORD_MAP.json",record_map)
    require(read(selection_root/"CANDIDATES_FROZEN.json",bindings["candidate_manifest"])==frozen_raw,
            "FINAL_CANDIDATE_MANIFEST_UNCHANGED")
    for arm in (DIRECT,ADAM):
        read(selection_root/"candidates"/(arm+".f64le"),frozen["candidates"][arm])
    return {
        "counts":dict(counts),"proposal":proposal_pin,"test_pairs":p["test_pairs"],
        "test_worlds":len(records),"conditional_PMFs_requested":len(records)*8,
        "serialized_world_bytes":{"min":min(serialized_sizes),"max":max(serialized_sizes),
                                  "total":sum(serialized_sizes),"cap":262144},
        "candidate_manifest":bindings["candidate_manifest"],
        "all_four_policies_share_world_and_law":True,
        "law_scope":"fixed previously exposed learned and independent table laws; fresh generator worlds only",
        "new_independent_law_claim":False,
        "sampling_and_provenance_checks_completed":True,
        "independence_remains_a_declared_entropy_and_generator_assumption":True,
        "production_adoption":False,"current_trading_gain_claim":False,
    }

def run(request,package,protocol):
    package=Path(package)
    runroot=Path(request["run_root"])
    phase=request["phase"]
    require(phase in ("train","selection","test"),"ORCHESTRATED_PHASE")
    out=Outputs(runroot/phase,protocol["resources"][phase]["output_bytes"])
    start=time.monotonic(),time.process_time()
    result={"completed":False,"phase":phase,"production_adoption":False,
            "request_identity":identity(wire(request)),"protocol":request["protocol"]}
    out.json("BEGIN.json",result)
    try:
        import numpy as np
        profile=numeric_profile(np)
        require(profile==request["numeric_profile"],"FROZEN_NUMERIC_PROFILE")
        assets_raw=read(package/"ASSETS.json",request["assets"])
        a=json.loads(assets_raw)
        phase_input_check(package,a,evaluation=False)
        p=dict(protocol)
        p["source_manifest"]=request["source_manifest"]
        if phase=="train":
            evidence=train(np,package,runroot,p,out,a,profile)
        elif phase=="selection":
            evidence=selection(np,package,runroot,p,out,a,profile,request["bindings"])
        else:
            evidence=test(np,package,runroot,p,out,a,profile,request["bindings"])
        phase_input_check(package,a,evaluation=(phase=="test"))
        require(read(package/"ASSETS.json",request["assets"])==assets_raw,"ASSETS_MANIFEST_UNCHANGED_AFTER")
        # Read back every previously written evidence artifact before declaring success.
        for name,pin in out.files.items():
            read(out.root/name,pin,32<<20)
        result.update(completed=True,evidence=evidence,numeric_profile=profile,
                      original_inputs_and_outputs_rechecked=True)
    except BaseException as exc:
        import traceback
        result["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        result["failure_work_counts"]={"status":"unknown_or_partial_not_recovered","zero_work_must_not_be_inferred":True}
    result["phase_time_before_final_write"]=duration(start)
    result["timing_scope"]="whole phase before final writes; TEST statistics and IO are not separately timed"
    result["output_bytes_before_final_write"]=out.used
    out.json("RESULT.json",result)
    out.json("SEALED.json",{"completed":result["completed"],"phase":phase,"files":dict(out.files)})
    return 0 if result["completed"] else 1
