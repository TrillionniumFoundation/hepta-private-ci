"""Stdlib-only source packaging. This program never starts the scientific payload."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import zlib

C=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
SCIENCE=C/"persistent_context_qualification_source_v3"
P="research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1"
META={
 "SOURCE_FREEZE_V1.json":(5348,"e1d698ad475fd3d048c6ae5eba869faea4debca962fbb1bb11662ff37b8d83ca"),
 "SOURCE_LOCATIONS_V3.json":(8935,"63b7d5cb8589b17d4eb13c6566a30607fff865dbfe2228a06dcff688b746a3fb"),
 "QUALIFICATION_CANDIDATE_V3.json":(14724,"4e1236c958955e7bf049c619a6857e3fc1405e3c64c27749078b8364f0a6a9b9"),
 "ACTUAL_DEPENDENCIES_V1.json":(2264,"3a88c0f9324bd916583ecf86b60f1d53b9a0fc08dad4e6598e6fdc2c36151301"),
}
COUNTS=dict(model_forward_entries=0,stem_forward_entries=0,input_projection_entries=56,input_projection_completed=56,
 head_entries=54,head_completed=54,block_entries=3870,block_completed=3870,decoder_entries=48,decoder_completed=48,
 completed_block_events=16200,completed_dense_macs=125575168,completed_output_tensor_bytes=3747840)

def identity(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def encode(obj):return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def safe(name):
    p=Path(name)
    if not name or p.is_absolute() or ".." in p.parts or str(p)!=name:raise ValueError("canonical relative path")
    return p
def exact(path,expected,maximum=8*1024*1024):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size!=expected["bytes"] or not 0<=expected["bytes"]<=maximum:
        raise ValueError("bounded exact source "+str(path))
    raw=p.read_bytes()
    if identity(raw)!=expected:raise ValueError("source identity "+str(path))
    return raw
def write(path,raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--transport-freeze-sha256",required=True);args=parser.parse_args()
    os.umask(0o077);root=Path(__file__).resolve().parent;target=root/"bundle_v1"
    if target.exists():raise ValueError("new source-only bundle directory required")
    freeze_raw=(root/"TRANSPORT_SOURCE_FREEZE_V1.json").read_bytes()
    if hashlib.sha256(freeze_raw).hexdigest()!=args.transport_freeze_sha256:raise ValueError("transport freeze")
    transport_freeze=json.loads(freeze_raw);members={}
    for row in transport_freeze["files"]:
        name=row["relative_path"];safe(name)
        raw=exact(root/name,{k:row[k] for k in ("bytes","sha256")})
        if name.endswith(".py"):ast.parse(raw,filename=name)
        members["transport/"+name]=raw
    members["metadata/TRANSPORT_SOURCE_FREEZE_V1.json"]=freeze_raw
    for name,(size,sha) in META.items():
        members["metadata/"+name]=exact(SCIENCE/name,dict(bytes=size,sha256=sha))
    scientific=json.loads(members["metadata/SOURCE_FREEZE_V1.json"])
    locations=json.loads(members["metadata/SOURCE_LOCATIONS_V3.json"])["files"]
    canonical={r["relative_path"]:{k:r[k] for k in ("bytes","sha256")} for r in scientific["files"]}
    if len(canonical)!=21 or len(locations)!=21:raise ValueError("twenty-one scientific sources")
    parsed=0
    for row in locations:
        name=row["relative_path"];safe(name);expected={k:row[k] for k in ("bytes","sha256")}
        if canonical[name]!=expected:raise ValueError("location identity")
        raw=exact(row["source_path"],expected)
        if name.endswith(".py"):ast.parse(raw,filename=name);parsed+=1
        members["science_repo/"+name]=raw
    entry_ast=ast.parse(members["science_repo/"+P+"/qualify_context.py"])
    expected_nodes=[n.value for n in entry_ast.body if isinstance(n,ast.Assign)
        and any(isinstance(t,ast.Name) and t.id=="EXPECTED" for t in n.targets)]
    if len(expected_nodes)!=1 or not isinstance(expected_nodes[0],ast.Call):raise ValueError("frozen expected counter AST")
    parsed_counts={k.arg:ast.literal_eval(k.value) for k in expected_nodes[0].keywords}
    if parsed_counts!=COUNTS:raise ValueError("frozen scientific counters")
    inputs=json.loads(members["transport/INPUT_IDENTITIES_V1.json"])["files"]
    input_raw={};input_ids={};model=[];prior=[]
    for row in inputs:
        name=row["relative_path"]
        if Path(name).name!=name or name in input_raw:raise ValueError("unique flat input basename")
        expected={k:row[k] for k in ("bytes","sha256")};input_raw[name]=exact(row["source_path"],expected)
        input_ids[name]=expected
        if row["role"]=="model":model.append(name)
        elif row["role"]=="prior":prior.append(name)
        else:raise ValueError("fixed input role")
    if len(inputs)!=14 or len(model)!=8 or len(prior)!=6 or sum(map(len,input_raw.values()))>16*1024*1024:
        raise ValueError("fixed private input budget")
    for name,raw in members.items():
        safe(name)
        if len(raw)>256*1024:raise ValueError("bounded public source member")
    if sum(map(len,members.values()))>2*1024*1024:raise ValueError("public source byte cap")
    payload={name:dict(identity=identity(raw),compressed_b85=base64.b85encode(zlib.compress(raw,9)).decode("ascii"))
             for name,raw in sorted(members.items())}
    packet=dict(schema="hepta.persistent-context-transport-packet.v1",source_count=len(payload),sources=payload,
        scientific_freeze_path="metadata/SOURCE_FREEZE_V1.json",scientific_freeze_identity=identity(members["metadata/SOURCE_FREEZE_V1.json"]),
        original_dependency_manifest="metadata/ACTUAL_DEPENDENCIES_V1.json",
        dependency_manifest_identity=identity(members["metadata/ACTUAL_DEPENDENCIES_V1.json"]),
        input_manifest_sha256=input_ids["INPUT_MANIFEST.json"]["sha256"],
        private_inputs=input_ids,model_input_names=sorted(model),prior_input_names=sorted(prior),
        rog_private_input_directory=str(target/"private_inputs"),
        expected_report_counts=dict(execution_complete=True,scientific_launches=1,training_updates=0,optimizer_steps=0,
            native_calls=0,implicit_forward_calls=38,implicit_backward_calls=2,explicit_chain_backward_calls=2,
            scalar_iterations=3040,fixed_fd_pairs=16,fixed_interface_rejections=45,terminal_extra_advance_guards=2,
            actual_forward_counts=COUNTS))
    packet_raw=encode(packet)
    template=members["transport/PUBLIC_ENTRY_TEMPLATE.py"].decode()
    substitutions=dict(DRIVER_B64=base64.b64encode(members["transport/TRANSPORT_DRIVER.py"]).decode(),
        HELPER_B64=base64.b64encode(members["transport/transport_io.py"]).decode(),
        PACKET_B85=base64.b85encode(zlib.compress(packet_raw,9)).decode(),
        DRIVER_SHA=identity(members["transport/TRANSPORT_DRIVER.py"])["sha256"],
        HELPER_SHA=identity(members["transport/transport_io.py"])["sha256"],PACKET_SHA=identity(packet_raw)["sha256"])
    for name,value in substitutions.items():template=template.replace("__"+name+"__",value)
    source=template.encode();ast.parse(source,filename="source.py")
    if len(source)>262144 or len(packet_raw)>2*1024*1024:raise ValueError("entry/packet byte cap")
    target.mkdir(mode=0o700);write(target/"PACKET.json",packet_raw);write(target/"source.py",source)
    for name,raw in input_raw.items():write(target/"private_inputs"/name,raw)
    for name,raw in members.items():exact(root/name.removeprefix("transport/"),identity(raw)) if name.startswith("transport/") else None
    run=dict(schema="hepta.persistent-context-transport-run-freeze.v1",source_only=True,scientific_executions=0,
        source=identity(source),packet=identity(packet_raw),transport_freeze=identity(freeze_raw),
        scientific_freeze=identity(members["metadata/SOURCE_FREEZE_V1.json"]),scientific_source_count=21,
        packet_members={name:identity(raw) for name,raw in sorted(members.items())},input_files=input_ids,
        private_input_directory=str(target/"private_inputs"),entry=str(target/"source.py"),
        rog_argv=["/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python","-B",str(target/"source.py")],
        workdir_contract="new isolated execution directory; not this source preparation directory",
        resources=dict(affinity_cpus=1,cgroup_memory_max_bytes=2147483648,per_process_rlimit_as_bytes=17179869184,
            scientific_active_seconds=180,scientific_tree_seconds=240,external_seconds=600,
            torch_version="2.9.1+cpu",cuda_version=None,threads=1,interop_threads=1),
        local_ROG_delivery=dict(single_bytes=8388608,total_including_manifest_bytes=134217728,
            files_including_manifest=128,whole_same_job_provider_caps_must_also_hold=True),
        fixed_science_thresholds_unchanged=True,no_model_import_native_or_training_during_build=True,
        no_allocate_execute_or_retry_authorized_by_this_metadata=True)
    run_raw=encode(run);write(target/"RUN_FREEZE_V1.json",run_raw)
    receipt=dict(schema="hepta.persistent-context-source-build-receipt.v1",source_only=True,
        ast_scientific_files=parsed,private_input_files=len(inputs),public_member_count=len(members),
        public_uncompressed_bytes=sum(map(len,members.values())),public_source_bytes=len(source),
        private_input_bytes=sum(map(len,input_raw.values())),all_read_bytes_exact=True,
        run_freeze=identity(run_raw),source=identity(source),packet=identity(packet_raw),
        scientific_invocations=0,model_imports=0,native_invocations=0)
    write(target/"BUILD_RECEIPT.json",encode(receipt));print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":main()
