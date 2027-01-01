"""Byte-only source bundle preparation; never import or launch the scientific code."""
import ast
import base64
import difflib
import hashlib
import json
from pathlib import Path
import zlib


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write(path, value):
    raw = (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
    return identity(raw)


def main():
    own = Path(__file__).resolve().parent
    upstream = Path("/tmp/ca8ebade3ce1-natural-new-source/video_forward_owner_v1")
    prefix = "research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1/"
    source_raw = (own/"SOURCE_FREEZE_V2.json").read_bytes()
    input_raw = (own/"RUN_INPUTS_V2.json").read_bytes()
    if identity(source_raw)["sha256"] != "a350cb90ae60ff574308afdbf71cbf7139684b43f7e9b5b93ffe6c5dea1191d5":
        raise ValueError("source freeze identity")
    if identity(input_raw)["sha256"] != "510324c70b515d4d4929872e7123c5b71d645077d0a00f325305482cbeb2abb5":
        raise ValueError("actual prepared inputs identity")
    sources = json.loads(source_raw)
    locations = json.loads((upstream/"SOURCE_LOCATIONS_V2.json").read_text())["locations"]
    private = json.loads(input_raw)
    if set(locations) != set(sources["files"]):
        raise ValueError("exact source location coverage")
    records = {}

    def add(name, raw, expected=None):
        if expected is not None and identity(raw) != expected:
            raise ValueError("source identity: "+name)
        if name in records or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("duplicate or escaping source")
        records[name] = dict(identity=identity(raw),compressed_b85=base64.b85encode(zlib.compress(raw,9)).decode())

    for name, expected in sources["files"].items():
        add(name,Path(locations[name]).read_bytes(),expected)
    inputs = {row["basename"]:dict(group=row["input_group"],identity={key:row[key] for key in ("bytes","sha256")})
              for row in private["files"]}
    if (len(inputs) != 15 or sum(row["identity"]["bytes"] for row in inputs.values()) != 1605515
            or [sum(row["group"]==group for row in inputs.values()) for group in ("old","video")] != [10,5]):
        raise ValueError("fixed grouped private input contract")
    public = ["QUALIFICATION.json","FAILED.json","PARTIAL_UNINTERRUPTED.json"]
    public += ["private_state_fixtures/"+name for name in (
        "CRASH_PROCESS_RECEIPT.json","RESUME_PROCESS_RECEIPT.json","crash.stdout.log","crash.stderr.log",
        "resume.stdout.log","resume.stderr.log","crash_child/COMMITTED_EXIT.json","crash_child/FAILED.json",
        "resume_child/QUALIFICATION.json","resume_child/FAILED.json")]
    driver = (own/"TRANSPORT_DRIVER.py").read_bytes()
    entry_template = (own/"PUBLIC_ENTRY_TEMPLATE.py").read_bytes()
    ast.parse(driver,filename="TRANSPORT_DRIVER.py")
    supervisor = (own/"completion_control_supervisor_v1.py").read_bytes()
    if identity(supervisor)["sha256"] != "ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403":
        raise ValueError("qualified subreaper changed")
    supervisor_path = prefix+"transport/completion_control_supervisor_v1.py"
    run_path = prefix+"transport/RUN_FREEZE_V2.json"
    freeze_path = prefix+"SOURCE_FREEZE_V2.json"
    run = dict(schema="hepta.video-forward-run-freeze.v2",source_freeze=dict(path=freeze_path,**identity(source_raw)),
        input_declaration=identity(input_raw),private_inputs=inputs,public_result_paths=public,
        old_input_manifest_sha256=inputs["INPUT_MANIFEST.json"]["identity"]["sha256"],
        video_input_manifest_sha256=inputs["VIDEO_INPUT_MANIFEST.json"]["identity"]["sha256"],
        original_video_model_relative=sources["original_video_model_relative"],scientific_limits=sources["limits"],
        required_external_cgroup_memory_max_bytes=2147483648,supervisor=dict(path=supervisor_path,**identity(supervisor)),
        transport_driver=identity(driver),public_entry_template=identity(entry_template),
        resource_limits_set_only_in_dedicated_os_driver=True,
        science_launch_limit=1,training_updates=0,native_invocations=0,
        execution_requires_root_transport_review=True,scientific_execution_at_freeze=False)
    run_id = write(own/"RUN_FREEZE_V2.json",run)
    add(freeze_path,source_raw)
    add(prefix+"transport/RUN_INPUTS_V2.json",input_raw)
    add(supervisor_path,supervisor)
    add(prefix+"transport/TRANSPORT_DRIVER.py",driver)
    add(prefix+"transport/PUBLIC_ENTRY_TEMPLATE.py",entry_template)
    add(run_path,(own/"RUN_FREEZE_V2.json").read_bytes())
    add(prefix+"transport/TRANSPORT_PROTOCOL_V2_ZH.md",(own/"TRANSPORT_PROTOCOL_V2_ZH.md").read_bytes())
    packet = dict(schema="hepta.video-forward-transport-packet.v2",sources=records,private_inputs=inputs,
        scientific_directory=prefix.rstrip("/"),source_freeze_path=freeze_path,source_freeze_identity=identity(source_raw),
        run_freeze_path=run_path,run_freeze_identity=run_id,supervisor_path=supervisor_path,public_result_paths=public)
    packet_raw = json.dumps(packet,sort_keys=True,separators=(",",":")).encode()
    compressed = zlib.compress(packet_raw,9)
    with (own/"TRANSPORT_PACKET.json.zlib").open("xb") as handle:
        handle.write(compressed)
    entry_text = entry_template.decode()
    substitutions = dict(__PACKET_B64__=base64.b64encode(compressed).decode(),
        __DRIVER_B64__=base64.b64encode(zlib.compress(driver,9)).decode(),
        __PACKET_SHA256__=hashlib.sha256(packet_raw).hexdigest(),
        __DRIVER_SHA256__=hashlib.sha256(driver).hexdigest())
    for placeholder,value in substitutions.items():
        if entry_text.count(placeholder)!=1:
            raise ValueError("thin entry placeholder identity")
        entry_text = entry_text.replace(placeholder,value)
    entry = entry_text.encode()
    ast.parse(entry,filename="source.py")
    if len(entry)>262144:
        raise ValueError("frozen provider source cap")
    with (own/"source.py").open("xb") as handle:
        handle.write(entry)
    parent = Path("/tmp/ndu-ca8ebade3ce1-general/video_forward_transport_v1/transport_template.py").read_text()
    patch = "".join(difflib.unified_diff(parent.splitlines(True),driver.decode().splitlines(True),
        fromfile="video_v1/transport_template.py",tofile="video_v2/TRANSPORT_DRIVER.py"))
    parent_entry = Path("/tmp/ndu-ca8ebade3ce1-runtime/joint_state_transport_v1/PUBLIC_ENTRY_TEMPLATE.py").read_bytes()
    if identity(parent_entry)["sha256"]!="91c473a94d7229f68fcb0ddac472452ab945a2aff665f57fdf7af2db07468995":
        raise ValueError("previously executed thin entry identity")
    patch += "".join(difflib.unified_diff(parent_entry.decode().splitlines(True),entry_template.decode().splitlines(True),
        fromfile="joint20/PUBLIC_ENTRY_TEMPLATE.py",tofile="video_v2/PUBLIC_ENTRY_TEMPLATE.py"))
    with (own/"TRANSPORT_DERIVATION.patch").open("x") as handle:
        handle.write(patch)
    file_names = ["BUILD_BUNDLE.py","TRANSPORT_DRIVER.py","PUBLIC_ENTRY_TEMPLATE.py","completion_control_supervisor_v1.py",
        "SOURCE_FREEZE_V2.json","RUN_INPUTS_V2.json","RUN_FREEZE_V2.json","TRANSPORT_PROTOCOL_V2_ZH.md",
        "TRANSPORT_PACKET.json.zlib","source.py","TRANSPORT_DERIVATION.patch"]
    artifact = dict(schema="hepta.video-forward-transport-candidate.v2",files={name:identity((own/name).read_bytes()) for name in file_names},
        packet_source_count=len(records),scientific_source_count=len(sources["files"]),private_input_count=len(inputs),
        private_input_bytes=1605515,public_result_whitelist_count=len(public),ast_valid=True,
        original_supervisor_byte_exact=True,thin_entry_from_executed_joint20=True,
        entry_changes_notebook_resource_limits=False,model_imports=0,native_runs=0,scientific_launches=0)
    result = write(own/"CANDIDATE_V2.json",artifact)
    print(json.dumps(dict(candidate=result,run_freeze=run_id,entry=identity(entry),packet_sources=len(records))))


if __name__=="__main__":
    main()
