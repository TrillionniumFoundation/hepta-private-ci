"""Four original qualified readbacks to the frozen family statistics; no science."""
import hashlib
import io
import math
import struct
import zipfile
import numpy as np
import cloud_collection as C
import draw_inputs as I
import exact_confirmation as E

STRATA=((11,"IID"),(11,"OOD"),(23,"IID"),(23,"OOD"))
ARMS=("KEEP","SEALED_DIRECT","SEALED_BP_RAW_DESCRIPTIVE")


def prior(name,config,p,locations,modules,profile,work,budget):
    spec=p["priors"][name];paths=config["priors"][name]
    blobs={k:I.read(paths[k],v,work,budget) for k,v in spec["artifacts"].items()}
    protocol=C.decode(I.read(locations["_"+name+"_protocol"][0],spec["protocol"],work,budget))
    previous=dict(receipt_bytes=blobs["receipt"],receipt_sha256=spec["artifacts"]["receipt"]["sha256"],
        ledger_bytes=blobs["ledger"],ledger_sha256=spec["artifacts"]["ledger"]["sha256"])
    owner=modules["cell_owned_prior"]
    bound=owner.bind_owned(blobs["launch"],spec["artifacts"]["launch"]["sha256"],blobs["status"],
        spec["artifacts"]["status"]["sha256"],blobs["archive"],blobs["summary"],
        owner.expected_launch(protocol,spec["protocol"]["sha256"],profile,spec["request_sha256"]),previous)
    r=C.decode(blobs["receipt"])
    if (bound["scientific_cpu_seconds"]>240 or bound["scientific_wall_seconds"]>300
            or r["completion"]!="NORMAL_COMPLETION" or r["error"] is not None
            or r["protocol_sha256"]!=spec["protocol"]["sha256"]):
        raise ValueError("original complete retained owner240CPU/300wall")
    members={}
    with zipfile.ZipFile(io.BytesIO(blobs["archive"])) as z:
        for name,item in spec["members"].items():
            with z.open(name) as f:raw=f.read((32<<20)+1)
            if len(raw)>32<<20 or C.pin(raw)!=item:raise ValueError("original complete retained member")
            members[name]=raw;C.tick(work,budget,"original_member_bytes",len(raw))
    return bound,r,members,protocol


def word(encoded,work,budget):
    C.tick(work,budget,"saved_f64_words_checked")
    if type(encoded) is not str or len(encoded)!=16:raise ValueError("one original F64 word")
    raw=bytes.fromhex(encoded)
    if raw.hex()!=encoded:raise ValueError("canonical original word encoding")
    value=struct.unpack("<d",raw)[0]
    if not math.isfinite(value):raise ValueError("finite original observation")
    return value


def bind_all(priors,p,cloud_raw,work,budget,prefix):
    if set(priors)!={str(i) for i in range(4)}:raise ValueError("all four original owners required")
    cloud=C.decode(cloud_raw)
    if (C.pin(cloud_raw)!=p["cloud_protocol"] or cloud["status"]!="FROZEN_FOR_ONE_STUDY"
            or np.__version__!="2.3.5"):raise ValueError("frozen science and reduction version")
    family=None;account=None;seen={k:set() for k in ("job_id","provision_key","submission_key","kernel")}
    observations={};sources={}
    for i,(fit,domain) in enumerate(STRATA):
        bound,r,m,pp=priors[str(i)]
        seal,s,collection,contract,status=map(C.decode,(m["RETAINED_SEAL.json"],m["STRATUM.json"],
            m["DIRECT_COLLECTION.json"],m["DIRECT_CONTRACT.json"],m["PROVIDER/status.json"]))
        f=seal["family"];h=s["original_job_header"]
        if (pp["status"]!="FROZEN_FOR_ONE_STUDY" or type(pp["ordinal"]) is not int or pp["ordinal"]!=i
                or pp["cloud_protocol"]!=p["cloud_protocol"]
                or any(pp[group][name]["sha256"]!=sha for group,items in p["readback_source_contract"].items()
                    for name,sha in items.items())
                or r["schema"]!="hepta-upper-retained-readback-job-v1" or r["result"]!=seal
                or any(r["original_work"].values()) or r["entropy_calls"]!=0 or r["jobs_submitted"]!=0
                or seal["schema"]!="hepta-upper-owned-retained-stratum-v1"
                or (seal["ordinal"],seal["fit"],seal["domain"])!=(i,fit,domain)
                or seal["stratum"]!=C.pin(m["STRATUM.json"]) or seal["complete_worlds"]!=512
                or seal["all_original_artifacts_verified"] is not True
                or s["schema"]!="hepta-upper-retained-stratum-v1" or (s["fit"],s["domain"])!=(fit,domain)
                or s["complete_worlds"]!=512 or s["actual_new_model_calls"]!=0
                or s["actual_new_policy_DPs"]!=0 or s["actual_new_entropy"]!=0
                or s["original_code"]!=f["original_four_codes"][i]
                or h["protocol_sha256"]!=p["cloud_protocol"]["sha256"]
                or any(h[k]!=f[k] for k in ("cohort_sha256","worlds_sha256","entropy_table_sha256","source_bundle"))
                or f["scientific_protocol"]!=p["cloud_protocol"]
                or h["resource_admission_sha256"]!=cloud["resource_admission"]["sha256"]):
            raise ValueError("same frozen original stratum/source family")
        if family is None:family=f;account=contract["account_email_sha256"]
        if f!=family or contract["account_email_sha256"]!=account:raise ValueError("fixed cohort/draw/assembly/account")
        if (C.pin(m["DIRECT_CONTRACT.json"])!=pp["direct_contract"]
                or C.pin(m["PROVIDER/status.json"])!=contract["receipts"]["status"]
                or contract["resource_admission_sha256"]!=h["resource_admission_sha256"]
                or collection["original_receipts"]!={k:contract[k] for k in ("receipts","fetches")}
                or collection["record_sha256"]!=C.pin(C.canonical(collection["original_receipts"]))["sha256"]
                or seal["collection_record_sha256"]!=collection["record_sha256"]
                or seal["original_direct_receipts"]!=collection["original_receipts"]
                or s["original_collection_receipt_sha256"]!=collection["record_sha256"]
                or s["artifacts"]!=collection["artifacts"] or collection["local_consistency_complete"] is not True
                or status["state"]!="succeeded" or status["cloud_execution_stopped"] is not True
                or status["code_sha256"]!=s["original_code"]["sha256"]):
            raise ValueError("original provider records and complete collection")
        identities=dict(job_id=status["job_id"],provision_key=contract["provision_key"],
            submission_key=contract["submission_key"],kernel=(status["endpoint"],status["kernel_id"],status["session_id"]))
        for key,value in identities.items():
            if value in seen[key]:raise ValueError("duplicate provider identity across strata")
            seen[key].add(value)
        worlds=s["world_readbacks"]
        if len(worlds)!=512:raise ValueError("complete original512 observations")
        utilities={a:[] for a in ARMS};differences={a:[] for a in ARMS[1:]}
        for j,w in enumerate(worlds):
            if w["index"]!=j or set(w["utility_f64_le_hex"])!=set(ARMS):raise ValueError("ordered saved utilities")
            u={a:word(w["utility_f64_le_hex"][a],work,budget) for a in ARMS}
            if any(not -3<=v<=2 for v in u.values()):raise ValueError("predeclared fixed-generator utility enclosure")
            for a in ARMS:utilities[a].append(u[a])
            for a in ARMS[1:]:
                encoded=w["differences_f64_le_hex"][a];d=word(encoded,work,budget)
                if (struct.pack("<d",u[a]-u["KEEP"]).hex()!=encoded
                        or s["differences_f64_le_hex"][a][j]!=encoded or not -5<=d<=5):
                    raise ValueError("original paired difference word")
                differences[a].append(d)
        name=str(fit)+"/"+domain
        observations[name]=(utilities,differences)
        sources[name]=dict(owned=bound,original_code=s["original_code"],stratum=C.pin(m["STRATUM.json"]),
            science_final_cost=s["original_science_final_cost"],science_work=s["original_science_work"],
            readback_work=r["work"],numerical_capsule=s["numerical_capsule"],
            provider_job_id_sha256=hashlib.sha256(status["job_id"].encode()).hexdigest(),
            prerequisite_costs=r["sources"]["prerequisites"])
        prefix.append(dict(ordinal=i,fit=fit,domain=domain,original_owner_final_sha256=bound["original_final_sha256"]))
        C.tick(work,budget,"qualified_strata_bound")
    return family,observations,sources


def evaluate(priors,p,cloud_raw,original_protocol_raw,work,budget,prefix):
    original=C.decode(original_protocol_raw)
    if (C.pin(original_protocol_raw)!=p["original_protocol"]
            or original["mean_improvement_threshold"]!=1e-8 or original["maximum_selection_world_loss"]!=.05):
        raise ValueError("original unchanged empirical quality thresholds")
    family,observations,sources=bind_all(priors,p,cloud_raw,work,budget,prefix)
    # No test or favorable pooling before every complete fixed stratum is bound.
    primary=E.evaluate_family({k:v[1][ARMS[1]] for k,v in observations.items()},work.setdefault("exact_tests",{}),budget)
    empirical={}
    for name,(utilities,differences) in observations.items():
        empirical[name]={}
        for arm in ARMS[1:]:
            C.tick(work,budget,"original_mean_reductions_attempted",2)
            keep_mean=float(np.mean(np.asarray(utilities["KEEP"],dtype=np.float64)))
            arm_mean=float(np.mean(np.asarray(utilities[arm],dtype=np.float64)))
            delta=arm_mean-keep_mean;worst=float(np.min(np.asarray(differences[arm],dtype=np.float64)))
            C.tick(work,budget,"paired_descriptive_reductions_attempted")
            paired=float(np.mean(np.asarray(differences[arm],dtype=np.float64)))
            empirical[name][arm]=dict(mean_candidate=arm_mean,mean_keep=keep_mean,
                original_delta_of_means=delta,paired_mean_difference=paired,worst=worst,
                original_quality_gate=delta>original["mean_improvement_threshold"] and worst>=-original["maximum_selection_world_loss"],
                bad_tail_count=sum(d<-.05 for d in differences[arm]),
                saved_utility_f64_le_sha256={a:hashlib.sha256(struct.pack("<512d",*utilities[a])).hexdigest()
                    for a in ("KEEP",arm)},bp_original_route="KEEP" if arm==ARMS[2] else None)
    result=dict(schema="hepta-upper-four-stratum-inference-v1",family=family,primary=primary,
        empirical=empirical,sources=sources,all_four_empirical_direct_gates_pass=all(x[ARMS[1]]["original_quality_gate"] for x in empirical.values()),
        complete_strata=4,complete_worlds=2048,all_original_observations_bound=True,
        original_provider_and_current_owner_authority_checked_here=False,
        independence_is_frozen_random_seed_and_generator_assumption=True,
        primary_scope="Four fixed checkpoint/domain strata; no training-seed population or matched-training-budget superiority.",
        BP_scope="Original raw BP128 descriptive quality/tail comparison only; original adoption route remains KEEP.",
        candidate_adoption_eligible=False,actual_new_model_calls=0,actual_new_policy_DPs=0,actual_new_entropy=0)
    if len(C.canonical(result))>4<<20:raise ValueError("complete family result capacity")
    budget();C.tick(work,budget,"family_results_completed")
    return result
