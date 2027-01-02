"""Locally assemble exact R5 bytes and two reviewable H requests; never submit them."""
import argparse
import ast
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile

REL="research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/implementation_r5"
FREEZE_SHA="d21d06dd8e0566665b39b7b80226b746db402a0b6934236b199a42dd4c6830b8"
GENERATION="830cf2011f373c0c77bfbac61597786b5e3e3afb5a6d70ff336cba2184f68d6c"
CONFIG_SHA="14b081387608c5caab9f1cba57361a013afe19e8443db71d36f9846b74643734"
NAMES={"stage.py","run_once.py","common.py","review_result.py","collect_evidence.py",
       "public_projection.py","supervisor.py","ORIGINAL_CONFIG.private.json"}


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def read(path,expected=None):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular assembly member")
    raw=path.read_bytes()
    if len(raw)>262144 or (expected is not None and pin(raw)!=expected):
        raise ValueError("exact bounded source: "+str(path))
    return raw


def put(path,body):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb") as stream:
        stream.write(body);stream.flush();os.fsync(stream.fileno())
    if path.read_bytes()!=body:
        raise ValueError("local create-only assembly readback")


def main():
    parser=argparse.ArgumentParser()
    for name in ("repo","source","output","original-r4-root"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    repo,source,out=map(Path,(args.repo,args.source,args.output))
    if out.exists() or out.is_symlink():
        raise ValueError("new independent bundle directory")
    os.umask(0o077)
    freeze_raw=read(repo/REL/"SOURCE_FREEZE.json",dict(bytes=27245,sha256=FREEZE_SHA))
    frozen=json.loads(freeze_raw)
    if frozen["source_generation"]!=GENERATION or len(frozen["files"])!=116:
        raise ValueError("exact published R5 generation")
    body={k:v for k,v in frozen.items() if k!="source_generation"}
    if pin(json.dumps(body,sort_keys=True,separators=(",",":")).encode())["sha256"]!=GENERATION:
        raise ValueError("canonical generation")
    basis_raw=read(repo/REL/"BASIS_PINS.json",frozen["files"][REL+"/BASIS_PINS.json"])
    basis=json.loads(basis_raw)
    destinations={r["destination"]:r for r in basis["files"]}
    if len(destinations)!=104 or not set(destinations)<=set(frozen["files"]):
        raise ValueError("104 exact historical destination pins")
    members={"SOURCE_FREEZE.json":freeze_raw}
    for name,expected in sorted(frozen["files"].items()):
        path=Path(name)
        if path.is_absolute() or ".." in path.parts or str(path)!=name:
            raise ValueError("canonical frozen source destination")
        row=destinations.get(name)
        physical=repo/(row["source"] if row else name)
        if row and {k:row[k] for k in ("bytes","sha256")}!=expected:
            raise ValueError("BASIS pin differs from final frozen map")
        members[name]=read(physical,expected)
    if sum(len(raw) for name,raw in members.items() if name!="SOURCE_FREEZE.json")!=828609:
        raise ValueError("116-source exact byte total")
    tar_bytes=io.BytesIO()
    with tarfile.open(fileobj=tar_bytes,mode="w",format=tarfile.USTAR_FORMAT) as archive:
        for name,raw in sorted(members.items()):
            info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600
            info.uid=info.gid=0;info.uname=info.gname="";info.mtime=0
            archive.addfile(info,io.BytesIO(raw))
    zipped=io.BytesIO()
    with gzip.GzipFile(fileobj=zipped,mode="wb",filename="",mtime=0,compresslevel=9) as stream:
        stream.write(tar_bytes.getvalue())
    source_archive=zipped.getvalue()
    if len(source_archive)>524288:
        raise ValueError("bounded compressed source artifact")
    config_raw=read(source/"ORIGINAL_CONFIG.private.json",dict(bytes=3662,sha256=CONFIG_SHA))
    config=json.loads(config_raw)
    if set(config)!={"original_inputs","python"} or len(config["original_inputs"])!=17:
        raise ValueError("original observed CONFIG")
    spec=json.loads(members[REL+"/INPUT_SPEC.json"])
    if set(config["original_inputs"])!=set(spec["files"]) or sum(p["bytes"] for p in spec["files"].values())!=859559:
        raise ValueError("same exact 17 inputs")
    old=Path(args.original_r4_root)
    if not old.is_absolute() or ".." in old.parts:
        raise ValueError("explicit known original R4 directory")
    remote=old.parent/"content_control_r5_20270101_d21d06dd8e05_rog_288d085a_v1"
    plan=dict(schema="hepta.content-dominance-rog-plan.v1",root=str(remote),
        original_R4_root=str(old),python=config["python"],original_inputs=config["original_inputs"],
        environment=dict(python="3.12.3",torch="2.9.1+cpu",numpy="2.3.5"),
        source_archive=pin(source_archive),scientific_freeze_sha256=FREEZE_SHA,
        original_config=pin(config_raw),
        limits=dict(science_seconds=240,child_seconds=120,tree_seconds=300,h_seconds=360,
            cpus=1,threads=1,as_bytes=16*1024**3,memory_max_bytes=2*1024**3,cpu_quota_percent=100,nice=15),
        automatic_scientific_retry=False,prior_R4_or_cloud_run_replayed=False)
    bodies={}
    ast_lines={}
    for name in sorted(NAMES):
        raw=read(source/name)
        if name.endswith(".py"):
            ast.parse(raw.decode(),filename=name)
            ast_lines[name]=len(raw.splitlines())
        bodies[name]=raw
    if pin(bodies["supervisor.py"])!=dict(bytes=7348,sha256="93f7bdc11eb7f1fc60ef07683aa40f2c3680a1b6616106c3beefafa3d5375278"):
        raise ValueError("unchanged reviewed original subreaper")
    bodies["PLAN.private.json"]=encoded(plan)
    qraw=read(source/"PROJECTION_QUALIFICATION_V3.json")
    qualification=json.loads(qraw)
    if (qualification["passed"] is not True or qualification["source_prepost_equal"] is not True
            or qualification["synthetic_fixtures_only"] is not True or len(qualification["cases"])!=22
            or any(qualification[k]!=0 for k in ("model_calls","inverse_solves","H_calls"))):
        raise ValueError("pure privacy boundary qualification")
    for name,expected in qualification["sources"].items():
        read(source/name,expected)
    wrapper=dict(schema="hepta.content-dominance-wrapper-source.v1",
        files={name:pin(raw) for name,raw in sorted(bodies.items())},
        scientific_freeze_sha256=FREEZE_SHA,original_supervisor_unchanged=True,
        private_original_receipts_not_modified=True,nested_witness_projection_required=True,
        automatic_scientific_retry=False)
    wrapper_raw=encoded(wrapper);wrapper_sha=pin(wrapper_raw)["sha256"]
    packet=dict(schema="hepta.content-dominance-rog-stage.v1",
        wrapper_freeze_base64=base64.b64encode(wrapper_raw).decode(),
        files_base64={name:base64.b64encode(raw).decode() for name,raw in sorted(bodies.items())},
        source_archive_base64=base64.b64encode(source_archive).decode())
    stdin=json.dumps(packet,sort_keys=True,separators=(",",":"))
    if len(stdin.encode())>1048576:
        raise ValueError("H source-only envelope cap")
    common=dict(host="rog",cpu_quota_percent=100,memory_max_bytes=2147483648,nice=15)
    stage=dict(common,executable="/usr/bin/python3",
        args=["-I","-B","-c",bodies["stage.py"].decode(),wrapper_sha],stdin=stdin,
        timeout_seconds=30,idempotency_key="content-control-r5-d21d06dd-288d085a-rog-stage-v1")
    science=dict(common,executable=plan["python"],
        args=["-I","-B",str(remote/"run_once.py"),"--wrapper-freeze-sha256",wrapper_sha],
        timeout_seconds=360,idempotency_key="content-control-r5-d21d06dd-288d085a-rog-science-v1")
    out.mkdir(mode=0o700,exist_ok=False)
    for name,raw in bodies.items():
        put(out/name,raw)
    for name,raw in members.items():
        put(out/"source"/name,raw)
    put(out/"SOURCE.tar.gz",source_archive)
    put(out/"WRAPPER_FREEZE.json",wrapper_raw)
    put(out/"STAGE_REQUEST.private.json",encoded(stage))
    put(out/"SCIENCE_REQUEST.private.json",encoded(science))
    report=dict(schema="hepta.r5.wrapper-local-assembly.v1",
        wrapper_freeze=pin(wrapper_raw),wrapper_members=len(bodies),
        wrapper_bytes=sum(len(x) for x in bodies.values()),python_ast_lines=ast_lines,
        original_config=pin(config_raw),scientific_freeze=pin(freeze_raw),
        source_files=116,source_bytes=828609,original_BASIS_files_checked=104,
        current_checkout_head_not_used_as_scientific_identity=True,
        source_generation=GENERATION,source_archive=pin(source_archive),
        source_archive_regular_members=117,original_inputs=17,original_input_bytes=859559,
        projection_qualification=pin(qraw),projection_synthetic_cases=22,
        stage_stdin_bytes=len(stdin.encode()),stage_request=pin(encoded(stage)),science_request=pin(encoded(science)),
        local_assembly_only=True,scientific_entry_executed=False,model_calls=0,inverse_solves=0,H_calls=0,
        remote_original_files_not_rechecked_by_this_local_assembly=True)
    put(out/"DRAFT_REVIEW.json",encoded(report))
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    main()
