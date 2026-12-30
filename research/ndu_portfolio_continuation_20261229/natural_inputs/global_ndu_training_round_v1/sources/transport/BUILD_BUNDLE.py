"""Pure stdlib packaging from explicit final science/environment bindings; no training."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import zlib

C = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
PACKAGE = "research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1"
INPUT_SHA = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def safe(name):
    p = Path(name)
    if not name or p.is_absolute() or ".." in p.parts or str(p) != name:
        raise ValueError("canonical relative source name")
    return p


def exact(path, expected, maximum=4*1024*1024):
    p = Path(path)
    if (type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= maximum
            or p.is_symlink() or not p.is_file() or p.stat().st_nlink != 1
            or p.stat().st_size != expected["bytes"]):
        raise ValueError("bounded unique exact file: "+str(p))
    raw = p.read_bytes()
    if identity(raw) != {key: expected[key] for key in ("bytes","sha256")}:
        raise ValueError("file identity: "+str(p))
    return raw


def write(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        os.chmod(path,0o600)
        if stream.write(raw) != len(raw):
            raise OSError("short source package write")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport-freeze-sha256",required=True)
    parser.add_argument("--bindings",required=True)
    parser.add_argument("--bindings-sha256",required=True)
    args = parser.parse_args()
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    freeze_path = root/"TRANSPORT_SOURCE_FREEZE_V2.json"
    frozen = freeze_path.read_bytes()
    if len(frozen)>65536 or hashlib.sha256(frozen).hexdigest()!=args.transport_freeze_sha256:
        raise ValueError("externally reviewed transport freeze")
    binding_path = Path(args.bindings)
    if binding_path.is_symlink() or not binding_path.is_file() or binding_path.stat().st_size>131072:
        raise ValueError("bounded explicit final binding file")
    binding_raw = binding_path.read_bytes()
    if hashlib.sha256(binding_raw).hexdigest()!=args.bindings_sha256:
        raise ValueError("exact final binding identity")
    binding = json.loads(binding_raw)
    if (set(binding)!={"schema","bundle_directory","proposed_execution_directory","request_id",
            "expected_environment","rog_python_executable","science_freeze","science_locations",
            "scientific_source_count","prerequisite_evidence","execution_route"}
            or binding["schema"]!="hepta.global-ndu-training-pre-execution-bindings.v2"):
        raise ValueError("explicit final scientific and environment binding")
    target, actual = Path(binding["bundle_directory"]).resolve(),Path(binding["proposed_execution_directory"]).resolve()
    if target.parent != C/"execution" or actual.parent != C/"execution" or target==actual or target.exists() or actual.exists():
        raise ValueError("new isolated bundle and execution namespaces")
    request = binding["request_id"]
    if type(request) is not str or re.fullmatch(r"[A-Za-z0-9_.-]{1,64}",request) is None:
        raise ValueError("formal provider request identifier")
    environment = binding["expected_environment"]
    if (set(environment)!={"torch","python","cuda"} or environment["torch"] not in ("2.9.1+cpu","2.14.1+cpu")
            or environment["cuda"] is not None or type(environment["python"]) is not str
            or re.fullmatch(r"3\.[0-9]{1,2}\.[0-9]{1,3}",environment["python"]) is None):
        raise ValueError("one explicit reviewed CPU runtime")
    route = binding["execution_route"]
    if route not in ("rog","colab_private_cpu600"):
        raise ValueError("explicit reviewed execution route")
    executable = binding["rog_python_executable"]
    if route == "rog":
        if type(executable) is not str or not Path(executable).is_absolute() or "\x00" in executable:
            raise ValueError("explicit ROG Python path; not executed by builder")
    elif executable is not None:
        raise ValueError("cloud binding must not claim a ROG interpreter invocation")
    members, originals = {}, {str(binding_path):identity(binding_raw)}
    for row in json.loads(frozen)["files"]:
        name = row["relative_path"]
        safe(name)
        expected = {key:row[key] for key in ("bytes","sha256")}
        if "transport/"+name in members:
            raise ValueError("unique transport source")
        raw = exact(root/name,expected,262144)
        if name.endswith(".py"):
            ast.parse(raw,filename=name)
        members["transport/"+name]=raw
        originals[str(root/name)]=expected
    members["metadata/TRANSPORT_SOURCE_FREEZE_V2.json"]=frozen
    members["metadata/PRE_EXECUTION_BINDINGS_V2.json"]=binding_raw
    for key,name in (("science_freeze","SOURCE_FREEZE.json"),("science_locations","SOURCE_LOCATIONS.json")):
        row=binding[key]
        if set(row)!={"path","bytes","sha256"}:
            raise ValueError("exact public source identity fields")
        raw=exact(row["path"],row,262144)
        members["metadata/"+name]=raw
        originals[row["path"]]=identity(raw)
    science=json.loads(members["metadata/SOURCE_FREEZE.json"])
    rows=json.loads(members["metadata/SOURCE_LOCATIONS.json"])["files"]
    fixed={row["relative_path"]:{key:row[key] for key in ("bytes","sha256")} for row in science["files"]}
    if (science["schema"]!="hepta.global-ndu-training-source-freeze.v1"
            or len(fixed)!=len(science["files"]) or len(fixed)!=binding["scientific_source_count"]
            or not 16<=len(fixed)<=64 or len(rows)!=len(fixed)):
        raise ValueError("unique bounded final scientific inventory")
    parsed,seen=0,set()
    for row in rows:
        name=row["relative_path"];safe(name)
        expected={key:row[key] for key in ("bytes","sha256")}
        if name in seen or fixed[name]!=expected:
            raise ValueError("complete canonical source mapping")
        seen.add(name)
        raw=exact(row["source_path"],expected,262144)
        if name.endswith(".py"):
            ast.parse(raw,filename=name);parsed+=1
        members["science_repo/"+name]=raw
        originals[row["source_path"]]=expected
    if seen!=set(fixed) or PACKAGE+"/qualify_training.py" not in fixed:
        raise ValueError("complete frozen training entry")
    evidence=[]
    if not isinstance(binding["prerequisite_evidence"],list) or not 1<=len(binding["prerequisite_evidence"])<=16:
        raise ValueError("explicit source-review/environment prerequisite identities")
    for row in binding["prerequisite_evidence"]:
        if set(row)!={"name","path","bytes","sha256"}:
            raise ValueError("identity-only prerequisite metadata; no raw secrets")
        if not isinstance(row["name"],str) or re.fullmatch(r"[A-Za-z0-9_.-]{1,80}",row["name"]) is None:
            raise ValueError("bounded prerequisite identity label")
        raw=exact(row["path"],row,4*1024*1024)
        pin=identity(raw);originals[row["path"]]=pin
        evidence.append(dict(name=row["name"],path=row["path"],**pin,
            content_not_embedded_in_public_source=True))
    if len({r["name"] for r in evidence})!=len(evidence):
        raise ValueError("unique prerequisite evidence names")
    members["metadata/PREREQUISITE_IDENTITIES.json"]=encode(dict(
        schema="hepta.training-prerequisite-identities.v1",files=evidence,
        byte_validation_does_not_replace_independent_review=True,
        no_runtime_permission_created_by_builder=True))
    declarations=json.loads(members["transport/INPUT_IDENTITIES_V1.json"])["files"]
    input_raw,input_ids={},{}
    for row in declarations:
        name=row["name"]
        if Path(name).name!=name or name in input_raw:
            raise ValueError("unique original input basename")
        expected={key:row[key] for key in ("bytes","sha256")}
        input_raw[name]=exact(row["path"],expected)
        input_ids[name]=expected
        originals[row["path"]]=expected
    if len(input_raw)!=14 or sum(map(len,input_raw.values()))!=3248049:
        raise ValueError("fourteen fixed original inputs and byte total")
    prepared=json.loads(input_raw["INPUT_MANIFEST.json"])
    if (input_ids["INPUT_MANIFEST.json"]!=dict(bytes=90792,sha256=INPUT_SHA)
            or prepared["schema"]!="hepta.global-ndu-development64-inputs.v1"
            or prepared["files"]!={k:v for k,v in input_ids.items() if k!="INPUT_MANIFEST.json"}):
        raise ValueError("fixed original prepared manifest")
    for name,raw in members.items():
        safe(name)
        if len(raw)>262144:
            raise ValueError("bounded public source member")
    if sum(map(len,members.values()))>2*1024*1024:
        raise ValueError("uncompressed public source packet cap")
    packet=dict(schema="hepta.global-ndu-training-transport-packet.v2",
        source_count=len(members),scientific_source_count=len(fixed),
        sources={name:dict(identity=identity(raw),compressed_b85=base64.b85encode(zlib.compress(raw,9)).decode("ascii"))
                 for name,raw in sorted(members.items())},
        scientific_freeze_path="metadata/SOURCE_FREEZE.json",
        scientific_freeze_identity=identity(members["metadata/SOURCE_FREEZE.json"]),
        supervisor_identity=identity(members["transport/training_supervisor_540.py"]),
        private_inputs=input_ids,input_manifest_sha256=INPUT_SHA,
        rog_private_input_directory=str(target/"private_inputs"),expected_environment=environment,
        execution_route=route)
    packet_raw=encode(packet)
    template=members["transport/PUBLIC_ENTRY_TEMPLATE.py"].decode()
    replacements=dict(DRIVER_B64=base64.b64encode(members["transport/TRANSPORT_DRIVER.py"]).decode(),
        HELPER_B64=base64.b64encode(members["transport/transport_io.py"]).decode(),
        PACKET_B85=base64.b85encode(zlib.compress(packet_raw,9)).decode(),
        DRIVER_SHA=identity(members["transport/TRANSPORT_DRIVER.py"])["sha256"],
        HELPER_SHA=identity(members["transport/transport_io.py"])["sha256"],
        PACKET_SHA=identity(packet_raw)["sha256"])
    for name,value in replacements.items():
        template=template.replace("__"+name+"__",value)
    source=template.encode()
    ast.parse(source,filename="source.py")
    if len(source)>262144 or len(packet_raw)>2*1024*1024:
        raise ValueError("formal source-entry or packet byte cap")
    for path,expected in originals.items():
        exact(path,expected)
    target.mkdir(mode=0o700)
    write(target/"source.py",source)
    write(target/"PACKET.json",packet_raw)
    for name,raw in input_raw.items():
        write(target/"private_inputs"/name,raw)
    formal=dict(schema="hepta-private-input-manifest-v1",owning_task=request,is_private=True,
        license_name="MIT-Fashion-MNIST_CC-BY-SA-4.0-FSDD_authorized-private-checkpoints",
        license_description="Previously authorized fixed development image/spoken-digit bytes and original private checkpoint/config copies; no new media or public redistribution.",
        total_bytes=sum(map(len,input_raw.values())),
        files=[dict(name=name,path=str(target/"private_inputs"/name),**pin) for name,pin in sorted(input_ids.items())])
    formal_raw=encode(formal)
    write(target/"PRIVATE_INPUT_MANIFEST_V1.json",formal_raw)
    artifact_paths=["global_ndu_training_work/artifacts/training_public.volume%02d.zip"%i for i in range(4)]
    artifact_paths+=["global_ndu_training_work/artifacts/training_private.volume%02d.zip"%i for i in range(24)]
    artifact_paths+=["global_ndu_training_work/artifacts/training_artifact_manifest.json"]
    run=dict(schema="hepta.global-ndu-training-transport-run-freeze.v2",
        status="SOURCE_PACKAGING_ONLY",scientific_invocations_at_build=0,
        source=identity(source),packet=identity(packet_raw),transport_freeze=identity(frozen),
        final_bindings=identity(binding_raw),scientific_freeze=packet["scientific_freeze_identity"],
        scientific_source_count=len(fixed),supervisor=packet["supervisor_identity"],
        packet_members={name:identity(raw) for name,raw in sorted(members.items())},
        private_inputs=input_ids,formal_private_manifest=identity(formal_raw),
        input_directory=str(target/"private_inputs"),original_input_directory=str(C.parent/"private-inputs/global-ndu-development64-20261229-v1"),
        entry=str(target/"source.py"),execution_route=route,
        rog_argv=[executable,"-B",str(target/"source.py")] if route=="rog" else None,
        proposed_execution_directory=str(actual),formal_request_id=request,
        expected_environment=environment,prerequisite_identities=evidence,
        prerequisite_byte_identity_check_does_not_replace_scientific_review=True,
        resources=dict(affinity_cpus=1,torch_threads=1,interop_threads=1,
            per_process_rlimit_as_bytes=17179869184,execution_route=route,
            requested_H_memory_max_bytes=2147483648 if route=="rog" else None,
            aggregate_enforcement_not_inferred_from_request_or_AS=True,
            scientific_activity_seconds=450,scientific_tree_seconds=540,external_task_seconds=600),
        predicted_regular_artifact_paths=artifact_paths,declared_user_artifact_count=29,
        provider_reserved_artifacts_added_separately=2,
        artifacts=dict(single_file_bytes=4194304,inclusive_provider_cap_bytes=100663296,
            user_total_cap_bytes=92274688,reserved_provider_maximum_bytes=8388608,
            actual_reserved_bytes_unknown_until_provider_collection=True,
            user_total_includes_manifest_and_empty_volume_containers=True,
            fixed_public_volumes=4,fixed_private_volumes=24,fragment_bytes=4194304-4096,
            each_unused_volume_is_an_explicit_nonempty_valid_empty_ZIP=True,
            no_fake_or_empty_scientific_records_created=True,
            original_full_ZIPs_and_all_available_failure_files_retained=True),
        expected_normal_private_tensors=28,expected_normal_public_documents=29,
        at_most_event_segments=16,inputs_reprepared=False,models_loaded_during_build=False,
        native_executed_during_build=False,training_executed_during_build=False,
        no_allocation_or_execution_authorized_by_builder=True)
    run_raw=encode(run);write(target/"RUN_FREEZE_V2.json",run_raw)
    after={path:identity(exact(path,pin)) for path,pin in originals.items()}
    for name,pin in input_ids.items():
        exact(target/"private_inputs"/name,pin)
    receipt=dict(schema="hepta.global-ndu-training-source-build.v1",source_only=True,
        source=identity(source),packet=identity(packet_raw),run_freeze=identity(run_raw),
        formal_private_manifest=identity(formal_raw),scientific_ast_files=parsed,
        source_count=len(fixed),packet_member_count=len(members),
        uncompressed_source_bytes=sum(map(len,members.values())),
        private_input_files=14,private_input_bytes=3248049,
        original_identities_before=originals,original_identities_after=after,
        source_and_input_bytes_unchanged=after==originals,
        model_imports=0,tensor_deserializations=0,scalar_roots=0,optimizer_updates=0)
    write(target/"BUILD_RECEIPT.json",encode(receipt))
    print(json.dumps({key:receipt[key] for key in ("source_only","source","packet","run_freeze",
        "formal_private_manifest","scientific_ast_files","source_count","packet_member_count",
        "uncompressed_source_bytes","private_input_files","private_input_bytes","source_and_input_bytes_unchanged")},sort_keys=True))


if __name__=="__main__":
    main()
