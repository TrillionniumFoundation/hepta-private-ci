"""Conditional cohort and seen-history checks, with no entropy or model calls.

Expected pins must come from the separately frozen design and original protocol.
This module validates supplied bytes; it does not authenticate that outer source.
"""
import gzip
import hashlib
import io
import json
import math
import numpy as np
import data_contract as DC

ARMS=("KEEP","SEALED_DIRECT","SEALED_BP_RAW_DESCRIPTIVE")
FITS=(11,23)
MODEL_CAP=1<<20


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def tick(work,budget,key,amount=1):
    work[key]=work.get(key,0)+amount
    budget()


def decode(raw):
    def unique(items):
        out={}
        for key,value in items:
            if key in out:raise ValueError("duplicate source JSON key")
            out[key]=value
        return out
    def invalid(value):
        raise ValueError("nonfinite source JSON")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def bound(raw,pin,work,budget,label,cap):
    tick(work,budget,"input_objects_attempted")
    if (type(raw) is not bytes or len(raw)>cap or digest(raw)!=pin["sha256"]
            or ("bytes" in pin and len(raw)!=pin["bytes"])):
        raise ValueError("whole source bytes changed: "+label)
    work["input_bytes_verified"]=work.get("input_bytes_verified",0)+len(raw)
    return raw


def model(raw,pin,work,budget,label):
    bound(raw,pin,work,budget,label,MODEL_CAP)
    tick(work,budget,"gzip_model_decodes_attempted")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        content=stream.read(MODEL_CAP+1)
    if len(content)>MODEL_CAP:raise ValueError("bounded original model JSON")
    result=decode(content)
    work["gzip_model_decodes_completed"]=work.get("gzip_model_decodes_completed",0)+1
    return result


def word_hash(head):
    return digest(np.ascontiguousarray(head,dtype="<f8").tobytes())


def authenticate_heads(raw_models,spec,work,budget=lambda:None):
    """Require both complete three-arm cohorts, preserving original source fields."""
    tick(work,budget,"cohorts_attempted")
    if type(raw_models) is not dict or set(raw_models)!=set(FITS) or set(spec)!=set(FITS):
        raise ValueError("both fixed parents required; no subset selection")
    heads,records={},{}
    for fit in FITS:
        if set(raw_models[fit])!=set(ARMS) or set(spec[fit])!=set(ARMS):
            raise ValueError("exact three-arm input family")
        originals=model(raw_models[fit]["KEEP"],spec[fit]["KEEP"],work,budget,str(fit)+"/KEEP")
        if type(originals.get("fit")) is not int or originals["fit"]!=fit:
            raise ValueError("original checkpoint fit identity")
        parent=DC.head(originals)
        if parent.shape!=(4,49) or not np.isfinite(parent).all():
            raise ValueError("original finite four-by49 readout")
        heads[fit],records[str(fit)]={},{}
        for arm in ARMS:
            candidate=originals if arm=="KEEP" else model(raw_models[fit][arm],spec[fit][arm],work,budget,str(fit)+"/"+arm)
            head=DC.head(candidate)
            if (head.shape!=(4,49) or not np.isfinite(head).all()
                    or word_hash(head)!=spec[fit][arm]["head_sha256"]):
                raise ValueError("complete represented head identity")
            if head[3].tobytes()!=parent[3].tobytes():
                raise ValueError("protected Belief49 words changed")
            protected=decode(canonical(candidate))
            protected["network"]["w2"]=originals["network"]["w2"]
            protected["network"]["b2"]=originals["network"]["b2"]
            if canonical(protected)!=canonical(originals):
                raise ValueError("protected nonhead JSON bytes/types changed")
            tick(work,budget,"exact_radius_checks_attempted")
            radius=DC.exact_radius(parent,head)
            work["exact_radius_checks_completed"]=work.get("exact_radius_checks_completed",0)+1
            if radius["within_shared_ball"] is not True:
                raise ValueError("original shared ball rejected sealed head")
            heads[fit][arm]=np.ascontiguousarray(head,dtype="<f8").copy()
            records[str(fit)][arm]=dict(model_bytes=len(raw_models[fit][arm]),
                model_sha256=digest(raw_models[fit][arm]),head_sha256=word_hash(head),
                head_bytes=head.size*8,original_radius=radius)
    result=dict(schema="hepta-fixed-upper-two-cohort-pure-v1",fits=list(FITS),arms=list(ARMS),
        parents=records,bp_adoption_route="KEEP; raw BP is descriptive only",
        expected_pins_authority_authenticated=False,original_cost_records_authenticated=False,
        actual_new_candidates=0,parameter_changes=0,entropy_draws=0,model_forwards=0)
    canonical(result);budget()
    work["cohorts_completed"]=work.get("cohorts_completed",0)+1
    return result,heads


def history_union(history_raw,old_worlds_raw,pins,schedule_fields,work,budget=lambda:None):
    """Authenticate4116 prior fingerprints plus the already inspected160 schedules."""
    tick(work,budget,"history_unions_attempted")
    history=decode(bound(history_raw,pins["history"],work,budget,"4116 history",1<<20))
    old=decode(bound(old_worlds_raw,pins["old_worlds"],work,budget,"prior160 worlds",1<<20))
    if (type(history) is not list or len(history)!=4116 or len(set(history))!=4116
            or any(type(x) is not str or len(x)!=64 or set(x)-set("0123456789abcdef") for x in history)):
        raise ValueError("complete4116 history required")
    if (type(schedule_fields) not in (list,tuple) or not schedule_fields
            or any(type(k) is not str for k in schedule_fields)
            or len(set(schedule_fields))!=len(schedule_fields)):
        raise ValueError("authenticated original schedule fields")
    cases=old["cases"]
    if type(cases) is not list or len(cases)!=160 or old["historical_count"]!=4116:
        raise ValueError("complete previously seen160 manifest")
    expected={(fit,domain,i) for fit in (11,23,37,53,71) for domain in ("iid","ood") for i in range(16)}
    seen=set(history)
    for case in cases:
        tick(work,budget,"prior_schedules_checked")
        key=(case["fit"],case["domain"],case["index"])
        if (type(key[0]) is not int or type(key[2]) is not int or key not in expected):
            raise ValueError("prior schedule identity duplicated or missing")
        expected.remove(key)
        fingerprint=digest(canonical({k:case["public"][k] for k in schedule_fields}))
        if fingerprint!=case["fingerprint"] or fingerprint in seen:
            raise ValueError("prior manifest fingerprint mismatch or reused schedule")
        seen.add(fingerprint)
    if expected or len(seen)!=4276:raise ValueError("complete4276 union required")
    combined=sorted(seen)
    payload=canonical(combined)+b"\n"
    result=dict(schema="hepta-fixed-upper-history-union-pure-v1",count=4276,
        history_sha256=pins["history"]["sha256"],old_worlds_sha256=pins["old_worlds"]["sha256"],
        combined_history_sha256=digest(payload),combined_history_bytes=len(payload),
        source_of_schedule_fields_authenticated=False,new_entropy=0,new_schedules=0)
    canonical(result);budget()
    work["history_unions_completed"]=work.get("history_unions_completed",0)+1
    return result,payload
