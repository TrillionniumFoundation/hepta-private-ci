"""Read-only reconciliation of saved long-pattern artifacts; no model imports."""
import sys
import os
import json
import gzip
import hashlib
import math
import re
import resource
import struct
import time
from fractions import Fraction
from pathlib import Path

def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k] = v
    return out

def q(pair):
    if type(pair) is not list or len(pair) != 2 or any(type(s) is not str or len(s)>2000 for s in pair):
        raise ValueError("bounded rational pair")
    n, d = map(int, pair)
    if str(n)!=pair[0] or str(d)!=pair[1] or d<=0:
        raise ValueError("canonical rational")
    x = Fraction(n,d)
    if (x.numerator,x.denominator)!=(n,d) or max(abs(n).bit_length(),d.bit_length())>4096:
        raise ValueError("reduced bounded rational")
    return x

def digest(path, expected):
    data = path.read_bytes()
    if len(data)!=expected["size"] or hashlib.sha256(data).hexdigest()!=expected["sha256"]:
        raise ValueError("original artifact bytes differ")
    return data

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(45,50))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,2*1024**2))
    started=time.monotonic()
    request=json.load(sys.stdin)
    root=Path(request["directory"])
    if not root.is_absolute() or root.is_symlink():
        raise ValueError("absolute original directory")
    entries=request["artifacts"]
    before={name:(root/name).stat() for name in entries}
    for name in entries:
        if name!=Path(name).name or (root/name).is_symlink() or before[name].st_nlink!=1:
            raise ValueError("ordinary original member")
    content={name:digest(root/name,pin) for name,pin in entries.items()}
    result=json.loads(content["RESULT.json"],object_pairs_hook=unique)
    protocol=json.loads(content["RETURNED_PROTOCOL.json"],object_pairs_hook=unique)
    if result["status"]!="passed" or result["protocol_sha256"]!=entries["RETURNED_PROTOCOL.json"]["sha256"]:
        raise ValueError("result/protocol join")
    if content["CLOUD_STDERR.bin"]!=b"":
        raise ValueError("unexpected cloud stderr")
    printed=json.loads(content["CLOUD_STDOUT.bin"])
    if printed!={"status":"passed","result":"RESULT.json","exit_code":0}:
        raise ValueError("cloud stdout result")
    rows={}
    for row in result["rows"]:
        k=tuple(row["shapes"]),row["pattern"],row["first"],row["cursor"],row["implementation"]
        if k in rows:
            raise ValueError("duplicate summary case")
        rows[k]=row
    expected_keys={(tuple(shape),kind,first,t,label) for shape in protocol["shapes"]
                   for kind in protocol["patterns"] for first in protocol["first_bits"]
                   for t in protocol["checkpoints"] for label in ("baseline","direct_complement")}
    if set(rows)!=expected_keys:
        raise ValueError("complete fixed summary panel")
    totals={label:{name:0.0 for name in ("max_absolute_error","max_relative_evidence_error",
                                       "max_relative_positive_joint_error")}
            for label in ("baseline","direct_complement")}
    seen=set()
    counters=dict(raw_lines=0,raw_bytes=0,joint_entries=0,scalar_comparisons=0,
                  exact_joint_normalization_checks=0,state_digest_checks=0)
    with gzip.open(root/"STATES.jsonl.gz","rb") as stream:
        while True:
            raw=stream.readline(8*1024**2+1)
            if not raw:
                break
            if len(raw)>8*1024**2 or not raw.endswith(b"\n"):
                raise ValueError("raw line cap")
            counters["raw_bytes"]+=len(raw)
            if counters["raw_bytes"]>128*1024**2:
                raise ValueError("uncompressed output cap")
            case=json.loads(raw,object_pairs_hook=unique)
            base=(tuple(case["shapes"]),case["pattern"],case["first"],case["cursor"])
            if base in seen:
                raise ValueError("duplicate raw case")
            seen.add(base)
            t=base[-1]
            exact={name:q(pair) for name,pair in case["exact_scalars"].items()}
            joint={}
            for z,f,c,n,d in case["exact_joint"]:
                key=(z,f,c)
                if (key in joint or type(z) is not int or z not in (0,1) or
                    type(f) is not int or not 0<=f<t or type(c) is not int or not 0<=c<=t):
                    raise ValueError("raw exact joint coordinate")
                value=q([n,d])
                if value<=0:
                    raise ValueError("positive retained exact joint")
                joint[key]=value
            if sum(joint.values(),Fraction())!=1 or sum((v for (z,_,_),v in joint.items() if z),Fraction())!=exact["posterior_plus"]:
                raise ValueError("exact posterior normalization/plus")
            counters["exact_joint_normalization_checks"]+=1
            labels=set()
            for implementation in case["implementations"]:
                label=implementation["label"]
                if label in labels or label not in totals:
                    raise ValueError("raw implementation labels")
                labels.add(label)
                key=base+(label,)
                row=rows[key]
                state=implementation["state"]
                if len(state)!=2*t*(t+1) or any(type(x) is not float or not math.isfinite(x) or x<0 for x in state):
                    raise ValueError("full finite F64 state")
                if abs(math.fsum(state)-1.0)>1e-12:
                    raise ValueError("F64 normalization")
                sha=hashlib.sha256(struct.pack("<"+"d"*len(state),*state)).hexdigest()
                if sha!=row["state_f64_le_sha256"] or sha!=implementation["state_f64_le_sha256"]:
                    raise ValueError("state digest")
                if implementation["model_id"]!=row["model_id"] or implementation["scalars"]!=row["scalars"]:
                    raise ValueError("raw summary identity")
                scalars=implementation["scalars"]
                if set(scalars)!=set(exact):
                    raise ValueError("complete scalar set")
                errors=[abs(value-float(exact[name])) for name,value in scalars.items()]
                relative_joint=0.0
                for z in (0,1):
                    for f in range(t):
                        for c in range(t+1):
                            actual=state[(z*t+f)*(t+1)+c]
                            wanted=joint.get((z,f,c),Fraction())
                            errors.append(abs(actual-float(wanted)))
                            if wanted:
                                relative_joint=max(relative_joint,abs(actual/float(wanted)-1.0))
                            elif actual!=0:
                                raise ValueError("impossible state mass")
                relative_evidence=max(abs(scalars[name]/float(exact[name])-1.0)
                                      for name in ("evidence","step_evidence","step_forecast_plus"))
                observed=dict(max_absolute_error=max(errors),max_relative_positive_joint_error=relative_joint,
                              max_relative_evidence_error=relative_evidence)
                if any(row[name]!=value for name,value in observed.items()):
                    raise ValueError("saved row errors disagree with full raw states")
                if len(errors)!=row["scalar_comparisons"] or len(state)!=row["joint_entries"]:
                    raise ValueError("raw scalar cardinality")
                if observed["max_absolute_error"]>2e-12 or max(relative_joint,relative_evidence)>1e-10:
                    raise ValueError("frozen tolerance")
                for name,value in observed.items():
                    totals[label][name]=max(totals[label][name],value)
                counters["joint_entries"]+=len(state)
                counters["scalar_comparisons"]+=len(errors)
                counters["state_digest_checks"]+=1
            if labels!={"baseline","direct_complement"}:
                raise ValueError("both implementations required")
            counters["raw_lines"]+=1
            if time.monotonic()-started>75:
                raise TimeoutError("readback wall")
    if (counters["raw_lines"],counters["scalar_comparisons"],counters["state_digest_checks"])!=(140,452440,280):
        raise ValueError("full raw counts")
    if {k[:-1] for k in expected_keys}!=seen or totals!=result["summaries"]:
        raise ValueError("full raw result join")
    for name,pin in entries.items():
        after=(root/name).stat()
        identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if identity(after)!=identity(before[name]):
            raise ValueError("original member changed")
        digest(root/name,pin)
    report=dict(schema="hepta.pred-continuous.saved-long-pattern-reconciliation.r0",accepted=True,
                input_artifacts=entries,counts=counters,summaries=totals,
                source_model_imports=0,source_model_forward_calls=0,
                cloud_jobs_started=0,hia_calls=0,native_calls=0,
                scope="complete original saved states, exact fractions and summary consistency; no scientific replay",
                elapsed_seconds=time.monotonic()-started,process_cpu_seconds=time.process_time())
    encoded=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    destination=root/"RAW_STATE_REVIEW.json"
    fd=os.open(destination,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as output:
        output.write(encoded);output.flush();os.fsync(output.fileno())
    if destination.read_bytes()!=encoded:
        raise ValueError("review readback")
    print(json.dumps({"accepted":True,"bytes":len(encoded),"sha256":hashlib.sha256(encoded).hexdigest(),
                      "raw_lines":counters["raw_lines"],"scalar_comparisons":counters["scalar_comparisons"]}),flush=True)

if __name__=="__main__":
    main()
