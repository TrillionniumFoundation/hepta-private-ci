"""Pre-entropy byte upper bound using the complete already sealed private inputs."""
import base64
import cloud_assembly as A


def check(protocol_raw,cohort_raw,history_raw,heads_raw,parents,bundle_raw,location,bootstrap,work,budget=lambda:None):
    p,c=A.decode(protocol_raw),A.decode(cohort_raw)
    if (p["status"]!="FROZEN_FOR_ONE_STUDY" or p["resource_admission"] is None or p["cohort"] is None
            or p["cohort"]["sha256"]!=A.digest(cohort_raw) or p["cohort"]["history_sha256"]!=A.digest(history_raw)
            or c["complete_history"]!=A.pin(history_raw) or c["schedule_fields"]!=p["schedule_fields"]):
        raise ValueError("frozen original cohort/history/resource contract")
    A.source_bundle(bundle_raw,location,protocol_raw,p,work,budget)
    A.check(heads_raw,c["complete_heads"],9408,work,budget)
    if len(heads_raw)!=9408 or set(parents)!={11,23} or len(c["head_layout"])!=6:
        raise ValueError("complete original six heads and two parents")
    head={}
    for i,(fit,arm) in enumerate((f,a) for f in (11,23) for a in A.ARMS):
        raw=heads_raw[i*1568:(i+1)*1568];row=c["head_layout"][i]
        expected=p["cases"][str(fit)]["parent_head_sha256"] if arm=="KEEP" else p["cases"][str(fit)][arm]["sha256"]
        if (row!=dict(fit=fit,arm=arm,offset=i*1568,**A.pin(raw)) or A.digest(raw)!=expected
                or c["pure_cohort"]["parents"][str(fit)][arm]["head_sha256"]!=expected):
            raise ValueError("actual complete frozen head words")
        head[fit,arm]=raw
    for fit in (11,23):
        A.check(parents[fit],p["cases"][str(fit)]["parent"],200000,work,budget)
        if A.digest(parents[fit])!=c["pure_cohort"]["parents"][str(fit)]["KEEP"]["model_sha256"]:
            raise ValueError("actual complete original parent")
    records=[];future_digest="f"*64
    for i,(fit,domain) in enumerate(A.STRATA):
        # Every unknown digest has exactly64 hex characters. A partition is at most4 MiB.
        part=dict(fit=fit,domain=domain,n=512,seed_table_bytes=16384,seed_table_sha256=future_digest,
            schedule_rows_bytes=4194304,schedule_rows_sha256=future_digest)
        header=dict(schema="hepta-upper-cloud-job-v1",status="FROZEN_FOR_ONE_STUDY",fit=fit,domain=domain,
            protocol_sha256=A.digest(protocol_raw),cohort_sha256=A.digest(cohort_raw),history_sha256=A.digest(history_raw),
            worlds_sha256=future_digest,entropy_table_sha256=future_digest,
            resource_admission_sha256=p["resource_admission"]["sha256"],controller_seal_sha256=future_digest,
            controller_request_sha256=future_digest,partition=part,source_bundle=location,
            entry="cloud_entry.py",entry_sha256=p["files"]["cloud_entry.py"]["sha256"])
        values={"parent.json.gz":parents[fit],"direct_head.f64":head[fit,"SEALED_DIRECT"],
                "bp_head.f64":head[fit,"SEALED_BP_RAW_DESCRIPTIVE"],"seeds.bin":bytes(16384)}
        payload=dict(header,blobs={name:dict(A.pin(raw),base64=base64.b64encode(raw).decode("ascii"))
            for name,raw in values.items()})
        code=bootstrap.decode().replace("__PAYLOAD__",repr(A.canonical(payload).decode())).encode()
        A.tick(work,budget,"preentropy_prototype_code_bytes",len(code))
        if len(code)>A.CODE_CAP:raise ValueError("complete known inputs cannot fit the code cap before entropy")
        compile(code,"capacity_only_never_submit_"+str(i)+".py","exec")
        A.tick(work,budget,"preentropy_prototypes_parsed")
        records.append(dict(ordinal=i,fit=fit,domain=domain,upper_code_bytes=len(code),code_cap=A.CODE_CAP))
    return dict(schema="hepta-preentropy-four-code-capacity-v1",cases=records,
        assumptions="Same frozen renderer/header schema; exact64-hex digests, complete16384B seeds and per-partition canonical bytes<=4MiB. Base64 alphabet has no Python/JSON quote escapes. Final actual all-four code lengths still required.",
        prototype_codes_constructed=4,prototype_codes_retained_or_submitted=False,
        actual_entropy_calls=0,model_calls=0,jobs_submitted=0)
