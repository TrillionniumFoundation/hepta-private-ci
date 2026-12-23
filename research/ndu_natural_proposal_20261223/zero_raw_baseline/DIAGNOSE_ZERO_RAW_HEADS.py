"""Fixed zero-raw-head baseline on the eight original training targets only.

No neural import/forward, checkpoint selection, optimizer, or evaluation split.
The only codecs evaluated are three fixed constants and 24 training targets.
"""
import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import time
import zipfile
import zlib

BANK_SHA = "173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5"
SCIENCE_SHA = "e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f"
MANIFEST_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
SOURCE_PINS = {
 "neural_media_codecs.py": (7793,"434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f"),
 "audit_codec.py": (9973,"f6c0107008610a3a7bfd5292869ca421ee90c88770f0926dd031502fcf6feedb"),
 "neural_media_model.py": (9560,"54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c"),
 "proposal_worker.py": (12263,"c05b8d62bbefbbca1fbd4c031c2be259f304d93a30cf22cf13cf2dc8c4ebe4a7")}
TREE_RECORDS_SHA = "a76da8f7f619012b0fc3df168e660fa1cc2ba7e11cf27bc6464045ba6208b3f9"
BATCHES = {"initial":"actual/initial","head8":"actual/supervised_08"}
MODES = {1:"image",2:"audio",3:"video"}
LENGTHS = {1:3072,2:16000,3:12288}

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read(path):
    first=path.lstat()
    if not stat.S_ISREG(first.st_mode) or first.st_nlink!=1:
        raise ValueError("Regular single-link input required")
    raw=path.read_bytes();last=path.lstat()
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if stamp(first)!=stamp(last) or len(raw)!=first.st_size:
        raise ValueError("Input changed during read")
    return raw

def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError("short diagnostic write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if read(path)!=raw:raise ValueError("Diagnostic readback differs")

def value(q):
    return {"exact":[str(q.numerator),str(q.denominator)],"decimal":float(q)}

def load_codec(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def run(args):
    started=time.monotonic()
    bank_path=Path(args.bank).resolve();science_path=Path(args.science).resolve()
    sources=Path(args.sources).resolve();out=Path(args.output).resolve()
    if out.exists() or out.is_relative_to(sources):
        raise ValueError("New output outside the immutable source directory required")
    if any(p.is_relative_to(out) for p in (bank_path,science_path,sources)):
        raise ValueError("Output cannot contain original inputs")
    bank_raw=read(bank_path);science_raw=read(science_path)
    if identity(bank_raw)!={"bytes":2803293,"sha256":BANK_SHA}:
        raise ValueError("Original fixed bank archive identity differs")
    if identity(science_raw)!={"bytes":47396463,"sha256":SCIENCE_SHA}:
        raise ValueError("Original train-only capability archive identity differs")
    source_raw={name:read(sources/name) for name in SOURCE_PINS}
    for name,(size,digest) in SOURCE_PINS.items():
        if identity(source_raw[name])!={"bytes":size,"sha256":digest}:
            raise ValueError("Original source differs: "+name)
    out.mkdir(mode=0o700)
    original=load_codec("diagnostic_original_codec",sources/"neural_media_codecs.py")
    independent=load_codec("diagnostic_independent_codec",sources/"audit_codec.py")
    if "torch" in sys.modules or "numpy" in sys.modules:
        raise ValueError("No neural or NumPy import is permitted")
    constants={};constant_records={}
    for mode in MODES:
        raw=original.emit(mode,[0.0]*LENGTHS[mode])
        decoded=independent.decode(mode,raw)
        expected=0 if mode==2 else 128
        if not decoded[0] or len(decoded[1])!=LENGTHS[mode] or set(decoded[1])!={expected}:
            raise ValueError("Zero raw/tanh head did not decode to the specified constant")
        name="constants/"+MODES[mode]+(".wav" if mode==2 else ".png" if mode==1 else ".avi")
        write(out/name,raw);constants[mode]=decoded
        constant_records[MODES[mode]]=dict(identity(raw),name=name,decoded_value=expected,
             decoded_samples=LENGTHS[mode],span=65535 if mode==2 else 255,
             raw_head_f32_word="00000000",post_tanh_represented_value=0.0)
    target_reads=[];targets={};baseline={}
    with zipfile.ZipFile(bank_path) as bank:
        names=bank.namelist()
        if len(names)!=len(set(names)):raise ValueError("Duplicate bank archive names")
        manifests=[n for n in names if PurePosixPath(n).name=="BANK_MANIFEST.json"]
        if len(manifests)!=1:raise ValueError("Unique original bank manifest required")
        name=manifests[0];manifest_raw=bank.read(name)
        if identity(manifest_raw)["sha256"]!=MANIFEST_SHA:
            raise ValueError("Original bank manifest differs")
        b=json.loads(manifest_raw);prefix=PurePosixPath(name).parent
        selected=[(i,p) for i,p in enumerate(b["packets"]) if p["split"]=="train"]
        if [i for i,p in selected]!=list(range(8,16)):
            raise ValueError("Only original ordered eight training contexts")
        # Selection above happens before every target payload read.
        for index,p in selected:
            targets[index]={};baseline[index]={}
            for mode in MODES:
                descriptor=p["targets"][mode]
                if set(descriptor)!={"name","bytes","sha256"}:
                    raise ValueError("Exact target descriptor required")
                rel=PurePosixPath(descriptor["name"])
                if rel.is_absolute() or ".." in rel.parts:
                    raise ValueError("Safe target member required")
                member=(prefix/rel).as_posix()
                raw=bank.read(member)
                if identity(raw)!={k:descriptor[k] for k in ("bytes","sha256")}:
                    raise ValueError("Training target identity differs")
                decoded=independent.decode(mode,raw)
                if not decoded[0]:raise ValueError("Invalid original training target")
                q=independent.quality(mode,constants[mode],decoded)
                if q!=original.quality(mode,constants[mode],decoded) or not 0<=q<=1:
                    raise ValueError("Independent/original serialized quality differs")
                constant=constant_records[MODES[mode]]["decoded_value"]
                sse=sum((constant-x)**2 for x in decoded[1])
                span=65535 if mode==2 else 255
                if q!=1-F(sse,LENGTHS[mode]*span*span):
                    raise ValueError("Exact scalar SSE identity differs")
                baseline[index][mode]=q
                targets[index][mode]=descriptor["sha256"]
                target_reads.append(dict(context_index=index,split="train",mode=MODES[mode],
                    member=member,**identity(raw),sse=sse,quality=value(q)))
    actual={};actual_inputs=[]
    with zipfile.ZipFile(science_path) as science:
        names=science.namelist()
        if len(names)!=len(set(names)):raise ValueError("Duplicate original science members")
        metrics_source=science.read("evidence/source/core/tree_records.py")
        if len(metrics_source)!=4846 or identity(metrics_source)["sha256"]!=TREE_RECORDS_SHA:
            raise ValueError("Original mixture-metric implementation differs")
        for label,prefix in BATCHES.items():
            rows={}
            for offset,index in enumerate(range(8,16)):
                member=prefix+"/tree_%02d.json"%offset
                raw=science.read(member);tree=json.loads(raw)
                actual_inputs.append(dict(name=member,**identity(raw)))
                if (tree["context_index"]!=index or len(tree["leaves"])!=73
                        or len(tree["payloads"])!=76
                        or any(tree["target_sha256"][m]!=targets[index][m] for m in MODES)):
                    raise ValueError("Original train law/target binding differs")
                sums={m:F(0) for m in MODES};mass=0
                for leaf in tree["leaves"]:
                    count=leaf["count"]
                    if type(count) is not int or count<=0 or len(leaf["payload_ids"])!=4:
                        raise ValueError("Original positive integer terminal law required")
                    mass+=count
                    for mode in MODES:
                        pid=leaf["payload_ids"][mode]
                        if type(pid) is not int or not 0<=pid<76:
                            raise ValueError("Exact original payload index required")
                        payload=tree["payloads"][pid]
                        if payload["mode"]!=MODES[mode]:raise ValueError("Original modality mapping differs")
                        q=independent.rational(payload["quality"])
                        if not 0<=q<=1:raise ValueError("Stored original quality outside range")
                        sums[mode]+=F(count,1024)*q
                if mass!=1024:raise ValueError("One complete physical law required per training context")
                rows[index]=sums
            mean={m:sum((rows[i][m] for i in range(8,16)),F(0))/8 for m in MODES}
            member=prefix+"/summary.json";raw=science.read(member);summary=json.loads(raw)
            actual_inputs.append(dict(name=member,**identity(raw)))
            if any(mean[m]!=independent.rational(summary["exact_modal_quality"][m]) for m in MODES):
                raise ValueError("Original stored mixture summary differs")
            actual[label]={"per_context":rows,"mean":mean}
    if len(target_reads)!=24 or any(x["split"]!="train" for x in target_reads):
        raise ValueError("Exactly 24 nontext training target reads required")
    means={m:sum((baseline[i][m] for i in range(8,16)),F(0))/8 for m in MODES}
    comparison={}
    for mode,label in MODES.items():
        base=means[mode];row={"constant":constant_records[label],"baseline_quality":value(base),
                            "baseline_normalized_SSE":value(1-base)}
        for checkpoint in BATCHES:
            q=actual[checkpoint]["mean"][mode];delta=q-base
            row[checkpoint]={"quality":value(q),"quality_minus_constant":value(delta),
                "normalized_SSE":value(1-q),
                "SSE_reduction_fraction_vs_constant":None if base==1 else value(delta/(1-base))}
        row["initial_head8_quality_equal"]=actual["initial"]["mean"][mode]==actual["head8"]["mean"][mode]
        comparison[label]=row
    source_after={name:identity(read(sources/name)) for name in SOURCE_PINS}
    if any(source_after[name]!=identity(source_raw[name]) for name in SOURCE_PINS):
        raise ValueError("Diagnostic codec/source changed")
    if read(bank_path)!=bank_raw or read(science_path)!=science_raw:
        raise ValueError("Original input archives changed")
    if "torch" in sys.modules or "numpy" in sys.modules:
        raise ValueError("Unexpected neural import")
    result={"schema":"zero-raw-nontext-training-baseline-v1","passed":True,
      "bank_archive":identity(bank_raw),"science_archive":identity(science_raw),
      "bank_manifest_sha256":MANIFEST_SHA,"diagnostic_source":identity(read(Path(__file__).resolve())),
      "source_before":{k:identity(v) for k,v in source_raw.items()},"source_after":source_after,
      "training_indices":list(range(8,16)),"target_payload_reads":target_reads,
      "actual_training_member_reads":actual_inputs,"comparison":comparison,
      "per_context_baseline":{str(i):{MODES[m]:value(q) for m,q in row.items()} for i,row in baseline.items()},
      "per_context_actual":{k:{str(i):{MODES[m]:value(q) for m,q in row.items()} for i,row in v["per_context"].items()} for k,v in actual.items()},
      "python":sys.version,"zlib_runtime":zlib.ZLIB_RUNTIME_VERSION,"wall_seconds":time.monotonic()-started,
      "scope":{"evaluation_payload_reads":0,"embedding_reads":0,"text_target_reads":0,
       "model_imports_or_forwards":0,"checkpoint_reads_or_selection":0,"optimizer_updates":0,
       "actual_original_output_media_redecoded":False,"constant_payloads_encoded":3,
       "training_target_decodes":24,"stored_actual_qualities_reaggregated":True,
       "constant_q_is_policy_independent":True,"whole_generator_or_NDU_baseline_claimed":False,
       "old_full_codec_or_model_qualification_repeated":False}}
    write(out/"RESULT.private.json",(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    public={"schema":"zero-raw-nontext-training-baseline-aggregate-v1","passed":True,"contexts":8,
      "split":"original training only","comparison":comparison,
      "result":identity(read(out/"RESULT.private.json")),"scope":result["scope"]}
    write(out/"AGGREGATE.json",(json.dumps(public,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps(public,sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bank","science","sources","output"):p.add_argument("--"+name,required=True)
    run(p.parse_args())
