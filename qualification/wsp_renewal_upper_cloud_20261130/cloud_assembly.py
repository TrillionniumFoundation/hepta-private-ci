"""Bind one original2048-world seal to four complete, parse-only cloud jobs.

This component does not draw entropy, launch jobs, authenticate a remote provider
or promote a candidate. The owner must supply pins from its original successful
cohort/draw receipts, and independently bind original cloud status/collection.
"""
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

STRATA=((11,"IID"),(11,"OOD"),(23,"IID"),(23,"OOD"))
ARMS=("KEEP","SEALED_DIRECT","SEALED_BP_RAW_DESCRIPTIVE")
HEX=re.compile("[0-9a-f]{64}")
CODE_CAP=262144


def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def pin(raw):return dict(bytes=len(raw),sha256=digest(raw))


def decode(raw):
    def unique(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError("duplicate JSON field")
            result[key]=value
        return result
    def invalid(_):raise ValueError("nonfinite JSON")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def tick(work,budget,key,amount=1):
    work[key]=work.get(key,0)+amount;budget()


def check(raw,expected,cap,work,budget):
    tick(work,budget,"whole_objects_attempted")
    if (type(raw) is not bytes or len(raw)>cap or type(expected["bytes"]) is not int
            or pin(raw)!=expected):
        raise ValueError("whole original object identity")
    tick(work,budget,"whole_bytes_verified",len(raw))
    return raw


def relative(name):
    p=PurePosixPath(name)
    if (not isinstance(name,str) or not name or "\\" in name or "\0" in name or p.is_absolute()
            or str(p)!=name or any(v in (".","..") for v in p.parts)):
        raise ValueError("canonical relative public source path")
    return p


def bind(protocol_raw,cohort_raw,history_raw,draw_raw,worlds_raw,entropy,expected,work,budget):
    raws=dict(protocol=protocol_raw,cohort=cohort_raw,history=history_raw,draw=draw_raw,
              worlds=worlds_raw,entropy=entropy)
    caps=dict(protocol=65536,cohort=1<<20,history=1<<20,draw=1<<20,worlds=4<<20,entropy=65536)
    for name,raw in raws.items():check(raw,expected["pins"][name],caps[name],work,budget)
    p,c,d,t=map(decode,(protocol_raw,cohort_raw,draw_raw,worlds_raw))
    if p["status"]!="FROZEN_FOR_ONE_STUDY" or p["cohort"] is None or p["resource_admission"] is None:
        raise ValueError("final scientific and resource contract required")
    for key in ("controller_request_sha256","draw_protocol_sha256","cohort_owner_final_sha256","draw_owner_final_sha256"):
        if not isinstance(expected[key],str) or not HEX.fullmatch(expected[key]):raise ValueError("complete owner identity")
    history=decode(history_raw)
    if (type(history) is not list or len(history)!=4276 or history!=sorted(set(history))
            or any(type(v) is not str or not HEX.fullmatch(v) for v in history)):
        raise ValueError("complete original4276 history")
    if (c["schema"]!="hepta-fixed-upper-owned-cohort-seal-v1" or c["entropy_draws"]!=0
            or c["expected_pin_sources_authenticated"] is not True or c["original_cost_records_authenticated"] is not True
            or c["complete_history"]!=pin(history_raw) or c["schedule_fields"]!=p["schedule_fields"]
            or p["cohort"]["sha256"]!=digest(cohort_raw) or p["cohort"]["history_sha256"]!=digest(history_raw)):
        raise ValueError("original complete cohort/history seal")
    if (d["schema"]!="hepta-fixed-upper-owned-draw-seal-v1" or d["all_schedules_durably_sealed"] is not True
            or d["entropy_draws"]!=1 or d["graph_builds"]!=0 or d["model_forwards"]!=0
            or d["controller_request_sha256"]!=expected["controller_request_sha256"]
            or d["protocol_sha256"]!=expected["draw_protocol_sha256"]
            or d["scientific_protocol_sha256"]!=digest(protocol_raw) or d["cohort_sha256"]!=digest(cohort_raw)
            or d["history_sha256"]!=digest(history_raw) or d["entropy"]!=pin(entropy) or d["worlds"]!=pin(worlds_raw)):
        raise ValueError("original unique draw/controller/source binding")
    if (len(entropy)!=65536 or t["schema"]!="hepta-fixed-upper-all-schedules-v1"
            or t["namespace"]!="hepta-fixed-b-upper-fresh-20261129-v1"
            or t["cohort_sha256"]!=digest(cohort_raw) or t["history_sha256"]!=digest(history_raw)
            or t["history_count"]!=4276 or t["entropy_sha256"]!=digest(entropy) or t["entropy_bytes"]!=65536
            or t["schedule_fields"]!=p["schedule_fields"]
            or t["strata"]!=[dict(fit=f,domain=v,n=512) for f,v in STRATA] or len(t["cases"])!=2048):
        raise ValueError("complete all2048 schedule family")
    seen=set(history);partitions=[];blocks=[]
    for ordinal,row in enumerate(t["cases"]):
        tick(work,budget,"sealed_rows_checked")
        fit,domain=STRATA[ordinal//512];seed=entropy[ordinal*32:(ordinal+1)*32]
        if (type(row["ordinal"]) is not int or type(row["fit"]) is not int or type(row["index"]) is not int
                or (row["ordinal"],row["fit"],row["domain"],row["index"],row["seed_offset"])
                !=(ordinal,fit,domain,ordinal%512,ordinal*32)
                or row["seed_sha256"]!=digest(seed) or row["status"]!="FRESHNESS_CONDITIONAL_ON_SUPPLIED_HISTORY"):
            raise ValueError("global position/stratum/seed word differs")
        fingerprint=digest(canonical({key:row["public"][key] for key in p["schedule_fields"]}))
        if fingerprint!=row["fingerprint"] or fingerprint in seen:raise ValueError("global schedule freshness differs")
        seen.add(fingerprint)
    for i,(fit,domain) in enumerate(STRATA):
        raw=canonical(t["cases"][i*512:(i+1)*512])+b"\n";block=entropy[i*16384:(i+1)*16384]
        partitions.append(dict(fit=fit,domain=domain,n=512,seed_table_bytes=len(block),seed_table_sha256=digest(block),
            schedule_rows_bytes=len(raw),schedule_rows_sha256=digest(raw)))
        blocks.append(block)
    if partitions!=d["partitions"]:raise ValueError("four partitions differ from the complete original seal")
    return p,c,partitions,blocks


def source_bundle(raw,location,protocol_raw,p,work,budget):
    if (not re.fullmatch("[0-9a-f]{40}",location["commit"])
            or not re.fullmatch("qualification/[A-Za-z0-9_./-]{1,250}",location["path"])):
        raise ValueError("immutable public source location")
    relative(location["path"]);check(raw,{k:location[k] for k in ("bytes","sha256")},1<<20,work,budget)
    rows=decode(raw)["files"]
    if not 1<=len(rows)<=128 or len({row["path"] for row in rows})!=len(rows):raise ValueError("unique public closure")
    files={}
    for row in rows:
        relative(row["path"]);content=row["content"].encode("utf-8")
        check(content,{k:row[k] for k in ("bytes","sha256")},1<<20,work,budget)
        files[row["path"]]=content
    if set(files)!=set(p["files"])|{"CLOUD_PROTOCOL.json"} or files["CLOUD_PROTOCOL.json"]!=protocol_raw:
        raise ValueError("complete public closure and exact protocol bytes")
    for name,item in p["files"].items():check(files[name],item,1<<20,work,budget)
    return files


def assemble(protocol_raw,cohort_raw,history_raw,draw_raw,worlds_raw,entropy,heads_raw,parents,
             bundle_raw,bundle_location,expected,work,budget=lambda:None):
    """Return all four complete codes or raise. No partial family is eligible."""
    tick(work,budget,"families_attempted")
    p,c,parts,blocks=bind(protocol_raw,cohort_raw,history_raw,draw_raw,worlds_raw,entropy,expected,work,budget)
    files=source_bundle(bundle_raw,bundle_location,protocol_raw,p,work,budget)
    check(heads_raw,c["complete_heads"],9408,work,budget)
    if len(heads_raw)!=9408 or set(parents)!={11,23}:raise ValueError("complete original six-head/two-parent cohort")
    head={}
    if len(c["head_layout"])!=6:raise ValueError("six original head records")
    for i,(fit,arm) in enumerate((f,a) for f in (11,23) for a in ARMS):
        row=c["head_layout"][i];raw=heads_raw[i*1568:(i+1)*1568];known=c["pure_cohort"]["parents"][str(fit)][arm]
        if row!={"fit":fit,"arm":arm,"offset":i*1568,**pin(raw)} or known["head_sha256"]!=digest(raw):
            raise ValueError("whole original head layout/word identity")
        case=p["cases"][str(fit)]
        wanted=case["parent_head_sha256"] if arm=="KEEP" else case[arm]["sha256"]
        if wanted!=digest(raw):raise ValueError("scientific source and cohort head differ")
        head[fit,arm]=raw
    for fit in (11,23):
        check(parents[fit],p["cases"][str(fit)]["parent"],200000,work,budget)
        if digest(parents[fit])!=c["pure_cohort"]["parents"][str(fit)]["KEEP"]["model_sha256"]:
            raise ValueError("whole original parent differs")
    bootstrap=Path(__file__).with_name("cloud_bootstrap.py").read_bytes()
    if digest(bootstrap)!=expected["bootstrap_sha256"]:raise ValueError("frozen actual bootstrap")
    codes={};jobs=[]
    for i,part in enumerate(parts):
        fit,domain=STRATA[i]
        job=dict(schema="hepta-upper-cloud-job-v1",status="FROZEN_FOR_ONE_STUDY",fit=fit,domain=domain,
            protocol_sha256=digest(protocol_raw),cohort_sha256=digest(cohort_raw),history_sha256=digest(history_raw),
            worlds_sha256=digest(worlds_raw),entropy_table_sha256=digest(entropy),
            resource_admission_sha256=p["resource_admission"]["sha256"],controller_seal_sha256=digest(draw_raw),
            controller_request_sha256=expected["controller_request_sha256"],partition=part,
            source_bundle=bundle_location,entry="cloud_entry.py",entry_sha256=p["files"]["cloud_entry.py"]["sha256"])
        raw_inputs={"parent.json.gz":parents[fit],"direct_head.f64":head[fit,"SEALED_DIRECT"],
                    "bp_head.f64":head[fit,"SEALED_BP_RAW_DESCRIPTIVE"],"seeds.bin":blocks[i]}
        payload=dict(job,blobs={name:dict(pin(raw),base64=base64.b64encode(raw).decode("ascii")) for name,raw in raw_inputs.items()})
        code=bootstrap.decode().replace("__PAYLOAD__",repr(canonical(payload).decode())).encode()
        tick(work,budget,"complete_code_bytes_constructed",len(code))
        if len(code)>CODE_CAP:raise ValueError("complete private code exceeds262144; no splitting or resampling")
        compile(code,"sealed_"+str(i)+".py","exec")
        codes[str(i)]=code
        jobs.append(dict(ordinal=i,fit=fit,domain=domain,code=pin(code),header=job,
            complete_private_inputs={name:pin(raw) for name,raw in raw_inputs.items()}))
    report=dict(schema="hepta-fixed-upper-four-code-assembly-v1",whole_original_pins=expected["pins"],
        controller_request_sha256=expected["controller_request_sha256"],
        cohort_owner_final_sha256=expected["cohort_owner_final_sha256"],draw_owner_final_sha256=expected["draw_owner_final_sha256"],
        bootstrap_sha256=digest(bootstrap),assembler_sha256=digest(Path(__file__).read_bytes()),
        source_bundle=bundle_location,source_files=p["files"],jobs=jobs,work=dict(work),
        all2048_to_four_partition_bytes_checked=True,source_provider_and_owner_authority_authenticated=False,
        actual_entropy_draws=0,model_calls=0,jobs_submitted=0,statistical_qualification=False)
    raw=canonical(report)+b"\n"
    if len(raw)>65536:raise ValueError("bounded complete assembly manifest")
    budget();work["families_completed"]=work.get("families_completed",0)+1
    return report,codes
