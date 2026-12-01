"""Fixed32-world replay only; never draws entropy or supplies owner authority."""
import numpy as np
import paired_world as P
import public_sampling as ORIGINAL

NAMESPACE="hepta-fit53-fixed48-five-arm-fresh-20261201/v1"
COUNT,STRATUM_COUNT=32,1024
STRATA=((53,"IID"),(53,"OOD"))
SCHEDULE_FIELDS=("schema","deadline","initial_budget","target_tick","duration","drive","reliability",
    "read_price","read_delay","prior_distance","latency_price","repair_price","failure_probability")

def sampler_domain(domain):
    source=P.DOMAINS[domain]
    return dict(durations=source["duration"],drives=source["drive"],
        reliabilities=source["reliability"],prices=source["read_price"],delays=source["read_delay"],
        latency_price=source["latency_price"],repair_price=source["repair_price"],
        failure_probability=source["failure_probability"])

def tick(work,budget,key):
    work[key]=work.get(key,0)+1
    budget()

def partition_rows(seeds,fit,domain,batch_index,schedule_fields,work,budget):
    if (type(fit) is not int or (fit,domain) not in STRATA or type(batch_index) is not int
            or not 0<=batch_index<64 or batch_index%2!=STRATA.index((fit,domain))
            or type(seeds) is not bytes or len(seeds)!=1024 or np.__version__!="2.3.5"):
        raise ValueError("exact32 seed bytes and declared fit53/domain/global batch")
    if type(schedule_fields) not in (list,tuple) or tuple(schedule_fields)!=SCHEDULE_FIELDS:
        raise ValueError("exact original13 schedule fields")
    rows=[];start=batch_index*COUNT
    for index in range(COUNT):
        seed=seeds[index*32:(index+1)*32]
        tick(work,budget,"replay_pcg64_initializations_attempted")
        rng=np.random.Generator(np.random.PCG64(int.from_bytes(seed,"little")))
        work["replay_pcg64_initializations_completed"]=work.get("replay_pcg64_initializations_completed",0)+1
        tick(work,budget,"replay_public_samplers_attempted")
        domain_index=(batch_index//2)*COUNT+index
        public=ORIGINAL.public_world(rng,sampler_domain(domain),(.125,.375,.75),
            NAMESPACE+"/"+str(fit)+"/"+domain+"/"+str(domain_index))
        work["replay_public_samplers_completed"]=work.get("replay_public_samplers_completed",0)+1
        P.public_contract(public,domain)
        rows.append(dict(ordinal=start+index,fit=fit,domain=domain,index=index,domain_index=domain_index,
            seed_offset=(start+index)*32,seed_sha256=P.digest(seed),public=public,
            status="FRESHNESS_CONDITIONAL_ON_SUPPLIED_COMPLETE_HISTORY",
            fingerprint=P.digest(P.canonical({k:public[k] for k in schedule_fields}))))
    return rows

def replay_partition(seeds,expected,schedule_fields,work,budget):
    if (expected["schema"]!="hepta-fit53-fixed48-five-arm-partition-v1" or type(expected["n"]) is not int
            or expected["n"]!=COUNT or type(expected["stratum_n"]) is not int
            or expected["stratum_n"]!=STRATUM_COUNT or expected["seed_table_bytes"]!=len(seeds)
            or expected["seed_table_sha256"]!=P.digest(seeds)):
        raise ValueError("complete sealed32 partition and seed-table identity")
    rows=partition_rows(seeds,expected["fit"],expected["domain"],expected["batch_index"],schedule_fields,work,budget)
    raw=P.canonical(rows)+b"\n"
    if len(raw)!=expected["schedule_rows_bytes"] or P.digest(raw)!=expected["schedule_rows_sha256"]:
        raise ValueError("all32 original schedules must match before any graph")
    tick(work,budget,"complete_schedule_partition_replays")
    return rows
