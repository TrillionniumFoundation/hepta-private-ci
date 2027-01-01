"""Verify every collected R15F archive member and preserve raw/public bundles; no science."""
import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.setitimer(signal.ITIMER_REAL,30)
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_CPU,(20,25))
resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import gzip,hashlib,io,json,stat,tarfile,zipfile
from pathlib import Path
BASE=Path("/home/qian-qi/.local/state/hepta-compute/jobs/fcd5d2d22b058eeb0a0a21e5984bd60be389798332fddef7d38fefe086ddc03c/outputs")
DEST=Path.home()/"work"/"hcsn-audit-3c210f35677b"/"r15f-collected-ba63bad2-20261231-v1"
EXPECTED=json.loads("{\"artifacts/R15F_ARTIFACT_00.zip\":{\"bytes\":778288,\"sha256\":\"4cd8e7324fc4b17241ca9e57176bc4dfca9e43e95955588b66cc9201a6b95bd3\"},\"artifacts/R15F_ARTIFACT_01.zip\":{\"bytes\":3116268,\"sha256\":\"33c1f7a87003f89467dc0866ee64e770723cbe9eba3a19e6dc3de359aef401b8\"},\"artifacts/R15F_ARTIFACT_02.zip\":{\"bytes\":3125625,\"sha256\":\"8f5f34da3fd3a2871a18c00c49e1aace433fcba424e57ca66edaceee11cefb0c\"},\"artifacts/R15F_ARTIFACT_03.zip\":{\"bytes\":3108856,\"sha256\":\"261dc29744406765fec29e65f6f094758773309172e6910b90bbc86c31d3998f\"},\"artifacts/R15F_ARTIFACT_04.zip\":{\"bytes\":1316786,\"sha256\":\"29a5fdca298fe976de5a2ddb717d399e61f97f4daef3278f81da62863a46e9f9\"},\"artifacts/R15F_ARTIFACT_05.zip\":{\"bytes\":22,\"sha256\":\"8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85\"},\"artifacts/R15F_ARTIFACT_06.zip\":{\"bytes\":22,\"sha256\":\"8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85\"},\"artifacts/R15F_ARTIFACT_07.zip\":{\"bytes\":22,\"sha256\":\"8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85\"},\"artifacts/R15F_ARTIFACT_08.zip\":{\"bytes\":22,\"sha256\":\"8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85\"},\"artifacts/R15F_ARTIFACT_09.zip\":{\"bytes\":22,\"sha256\":\"8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85\"},\"artifacts/R15F_ARTIFACT_10.zip\":{\"bytes\":22,\"sha256\":\"8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85\"},\"artifacts/R15F_ARTIFACT_11.zip\":{\"bytes\":22,\"sha256\":\"8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85\"},\"artifacts/R15F_BOOTSTRAP_RECEIPT.json\":{\"bytes\":4107,\"sha256\":\"82c11ee80d1f5f9bc51281a3458d64b12282db082b13bce13aaebba57bfca308\"},\"artifacts/R15F_RECEIPT.json\":{\"bytes\":10728,\"sha256\":\"b812da40a91a5cbc04a823b0259e890c4543e67c49ff73efa4bf486813fbcf7d\"},\"artifacts/hepta-input-attestation.json\":{\"bytes\":1356,\"sha256\":\"323ba494b41ae919b533e8717eea29d49a17307af0f89d725208b26cdd865808\"},\"artifacts/hepta-process-resources.json\":{\"bytes\":1081,\"sha256\":\"8420be9921a13b56a230011c02200c06195ae1049f6e53f426d82f0c2b3ac240\"},\"logs/stderr.log\":{\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"logs/stdout.log\":{\"bytes\":848,\"sha256\":\"45db44dc448961efed3ab5b3b91d73fcf6175788a103879c14cb41169025be77\"}}")
FORBIDDEN=["ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01", "/home/qian-qi", '"account":"qiqian"', '"account": "qiqian"']
def need(v,m):
    if not v:raise ValueError(m)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path):
    st=path.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Regular unaliased source")
    return path.read_bytes()
def put(path,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        need(f.write(body)==len(body),"Full archive write");f.flush();os.fsync(f.fileno())
    path.chmod(0o600);need(read(path)==body,"Exact written byte readback")
def dump(path,obj):put(path,(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode())
need(not DEST.exists(),"Original collection review identity already exists: recover")
DEST.mkdir(mode=0o700)
report={"schema":"hepta.hcsn.r15.financial-independent-collected-byte-review.v1","status":"started",
    "accepted":False,"scientific_calls":0,"model_imports":0,"ODE":0,"LP":0,"new_data":0,
    "request_id":"hcsn-r15-financial-five-moment-20261231-v1","files":{},"members":[],"failures":[]}
def checkpoint():
    temp=DEST/"READBACK.json.pending"
    dump(temp,report);os.replace(temp,DEST/"READBACK.json")
checkpoint();exit_code=2
try:
    need(os.statvfs(DEST).f_bavail*os.statvfs(DEST).f_frsize>=40*(1<<20),"Bounded archive free space")
    rawfiles={}
    for relative,expected in EXPECTED.items():
        raw=read(BASE/relative);need(pin(raw)==expected,"Collected original pin "+relative)
        rawfiles[relative]=raw;report["files"][relative]=expected
    receipt=json.loads(rawfiles["artifacts/R15F_RECEIPT.json"])
    need(receipt["request_id"]==report["request_id"] and receipt["scientific_execution_confirmed"]
         and receipt["worker_starts"]==1 and receipt["new_scientific_attempts"]==1,"Original science identity")
    expected_members=receipt["archives"]["raw_files"]
    need(len(expected_members)<=160 and len({x["name"] for x in expected_members})==len(expected_members),"Unique saved raw names")
    members={}
    for number in range(12):
        name="artifacts/R15F_ARTIFACT_%02d.zip"%number
        selected=[x for x in expected_members if x["part"]==number]
        with zipfile.ZipFile(io.BytesIO(rawfiles[name]),"r") as z:
            need([i.filename for i in z.infolist()]==[x["name"] for x in selected],"Exact ZIP member order")
            for row in selected:
                p=Path(row["name"]);need(not p.is_absolute() and ".." not in p.parts,"Safe member path")
                info=z.getinfo(row["name"]);need(info.compress_type==zipfile.ZIP_STORED,"Frozen ZIP_STORED")
                raw=z.read(row["name"]);need(pin(raw)=={k:row[k] for k in ("bytes","sha256")},"Every member byte pin")
                members[row["name"]]=raw;report["members"].append(row)
                put(DEST/"exact_members"/p,raw)
    need(len(members)==len(expected_members) and sum(len(v) for v in members.values())==receipt["archives"]["raw_total_bytes"],"Complete member total")
    result_raw=members["run/science/RESULTS.json"];result=json.loads(result_raw)
    need(result.get("accepted") is True and result.get("status")=="completed" and not result.get("failures"),"Actual scientific result")
    logs=rawfiles["logs/stdout.log"].decode().splitlines()
    post=[json.loads(s) for s in logs]
    need(len(post)==2 and post[0]["accepted"] and post[1]["accepted"]
         and post[0]["receipt_identity"]==EXPECTED["artifacts/R15F_RECEIPT.json"]
         and post[1]["bootstrap_receipt"]==EXPECTED["artifacts/R15F_BOOTSTRAP_RECEIPT.json"],"Post-ZIP stdout receipts")
    report["result_identity"]=pin(result_raw)
    report["scientific_gates"]=result.get("gates")
    report["scientific_result_keys"]=list(result)
    report["result_accepted"]=result["accepted"]
    report["field_count"]=result.get("global_fields_qualified")
    report["science_seconds"]=result.get("scientific_seconds_through_final_checks")
    report["post_zip_stdout"]=post
    report["source_input_unchanged"]=receipt["source_input_unchanged"]
    report["worker_reaped"]=receipt["owned_worker_reaped"]
    report["group_absent"]=receipt["owned_group_absent"]
    def bundle(name,table):
        target=DEST/name
        with target.open("xb") as stream:
            with gzip.GzipFile(filename="",mode="wb",fileobj=stream,mtime=0,compresslevel=6) as compressed:
                with tarfile.open(fileobj=compressed,mode="w",format=tarfile.USTAR_FORMAT) as archive:
                    for relative,raw in sorted(table.items()):
                        info=tarfile.TarInfo(relative);info.size=len(raw);info.mode=0o600;info.mtime=0;info.uid=info.gid=0
                        archive.addfile(info,io.BytesIO(raw))
            stream.flush();os.fsync(stream.fileno())
        target.chmod(0o600)
        with tarfile.open(target,"r:gz") as check:
            need([x.name for x in check.getmembers()]==sorted(table),"Repacked membership")
            for member in check:
                need(check.extractfile(member).read()==table[member.name],"Repacked exact full member")
        return pin(read(target))
    report["private_original_bundle"]=bundle("ORIGINAL_PROVIDER_OUTPUTS.tar.gz",rawfiles)
    public={k:v for k,v in members.items() if k.startswith("source/") or k.startswith("run/science/")}
    for name,raw in public.items():
        need(not any(marker.encode() in raw for marker in FORBIDDEN),"No account identity in public science "+name)
    report["public_scientific_bundle"]=bundle("PUBLIC_SCIENCE_RAW.tar.gz",public)
    report["public_scientific_members"]=[{"name":k,**pin(v)} for k,v in sorted(public.items())]
    report["all_member_bytes_verified"]=True;report["public_account_marker_scan"]=True
    report["original_artifacts_unchanged"]=all(pin(read(BASE/k))==v for k,v in EXPECTED.items())
    need(report["original_artifacts_unchanged"],"Original artifacts postflight")
    report["status"]="completed";report["accepted"]=True;exit_code=0
except BaseException as error:
    report["status"]="failed";report["failures"].append({"type":type(error).__name__,"message":str(error)})
finally:
    report["elapsed_seconds"]=time.monotonic()-START
    report["resources"]={"affinity":sorted(os.sched_getaffinity(0)),"AS_bytes":resource.getrlimit(resource.RLIMIT_AS)[0],"max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    checkpoint()
print(json.dumps({"accepted":report["accepted"],"destination":str(DEST),"readback":pin(read(DEST/"READBACK.json")),"elapsed_seconds":report["elapsed_seconds"],
    "member_count":len(report["members"]),"result_identity":report.get("result_identity"),"field_count":report.get("field_count"),
    "science_seconds":report.get("science_seconds"),"private_original_bundle":report.get("private_original_bundle"),
    "public_scientific_bundle":report.get("public_scientific_bundle"),"failures":report["failures"],
    "scientific_calls":0,"model_imports":0},sort_keys=True),flush=True)
raise SystemExit(exit_code)
