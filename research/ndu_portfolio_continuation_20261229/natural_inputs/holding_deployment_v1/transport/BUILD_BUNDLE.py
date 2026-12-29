"""Prepare exact holding source bytes and a private-input declaration; no science."""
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
    science = Path("/tmp/ndu-ca8ebade3ce1-general/holding_deployment_v1")
    natural = Path("/tmp/ca8ebade3ce1-natural-new-source/video_forward_owner_v1")
    prefix = "research/ndu_portfolio_continuation_20261229/natural_inputs/holding_deployment_v1/"
    source_raw = (science/"SOURCE_FREEZE_V1.json").read_bytes()
    if identity(source_raw)["sha256"]!="b370b5474971156159e179f919f38ad3096fc3f0783ce7cd7fb7484c97167276":
        raise ValueError("reviewed holding scientific source freeze")
    source = json.loads(source_raw)
    locations = json.loads((natural/"SOURCE_LOCATIONS_V2.json").read_text())["locations"]
    records = {}

    def add(name, raw, expected=None):
        if expected is not None and identity(raw)!=expected:
            raise ValueError("frozen source changed: "+name)
        if name in records or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("duplicate or escaping source")
        records[name] = dict(identity=identity(raw),compressed_b85=base64.b85encode(zlib.compress(raw,9)).decode())

    for name, expected in source["files"].items():
        path = science/name[len(prefix):] if name.startswith(prefix) else Path(locations[name])
        add(name,path.read_bytes(),expected)
    input_raw = (natural/"RUN_INPUTS_V2.json").read_bytes()
    if identity(input_raw)["sha256"]!="510324c70b515d4d4929872e7123c5b71d645077d0a00f325305482cbeb2abb5":
        raise ValueError("inherited private input identities")
    original_inputs = json.loads(input_raw)
    private_rows = [{key:row[key] for key in ("basename","path","bytes","sha256")}
                    for row in original_inputs["files"] if row["input_group"]=="old"]
    native = dict(basename="finite_moment_ndu_probe",bytes=23645016,
        sha256="ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321",
        path="/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/rust_finite_horizon_ndu_candidate_v1/gates_v1/retained_binary/finite_moment_ndu_probe")
    private_rows.append(native)
    inputs = {row["basename"]:{key:row[key] for key in ("bytes","sha256")} for row in private_rows}
    if len(inputs)!=11 or sum(row["bytes"] for row in private_rows)!=25198100:
        raise ValueError("fixed eleven private inputs")
    input_id = write(own/"PRIVATE_INPUTS_V1.json",dict(schema="hepta.holding-deployment-private-inputs.v1",
        files=private_rows,total_bytes=25198100,model_input_manifest_sha256=inputs["INPUT_MANIFEST.json"]["sha256"],
        binary_already_qualified=True,source_or_input_bytes_embedded=False))
    candidate_raw = (science/"CANDIDATE_V1.json").read_bytes()
    if identity(candidate_raw)["sha256"]!="fd48087490fd003f005253df9f6e989fa1c430667458407ab6580b4694d94f40":
        raise ValueError("reviewed holding candidate identity")
    declaration = (science/"RUN_DECLARATION_V1.json").read_bytes()
    if identity(declaration)!=json.loads(candidate_raw)["files"]["RUN_DECLARATION_V1.json"]:
        raise ValueError("original run declaration changed")
    run = json.loads(declaration)
    public = ["QUALIFICATION.json","PROGRESS.jsonl","UNHANDLED_FAILURE.json","UNHANDLED_TRACEBACK.log"]
    native_files = ("input.tsv","stdout.tsv","stderr.log","NATIVE_RECEIPT.json")
    for budget in run["mac_budgets"]:
        for policy in run["policy_names"]:
            directory = f"b{budget}-{policy}/"
            public.append(directory+"EXECUTION.json")
            if policy=="native_ndu":
                public.append(directory+"GRAPH.json")
                public.extend(directory+"native_plan/"+name for name in native_files)
        public.extend(f"audit_{budget}/"+name for name in (*native_files,"GRAPH.json","COMPARISON.json"))
    public.append("admitted_fault/EXECUTION.json")
    if len(public)!=65 or len(set(public))!=65:
        raise ValueError("fixed result whitelist")
    driver = (own/"TRANSPORT_DRIVER.py").read_bytes()
    entry_template = (own/"PUBLIC_ENTRY_TEMPLATE.py").read_bytes()
    supervisor = (own/"completion_control_supervisor_v1.py").read_bytes()
    if identity(supervisor)["sha256"]!="ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403":
        raise ValueError("qualified subreaper changed")
    supervisor_path = prefix+"transport/completion_control_supervisor_v1.py"
    run_path = prefix+"transport/RUN_FREEZE_V1.json"
    for key in ("not_an_execution_freeze","science_runs_authorized_by_this_file", "parent_supervisor_fixture",
                "parent_transport_template","execution_wrapper_requires_separate_final_identity_and_root_review"):
        run.pop(key,None)
    run.update(private_input_declaration=input_id,private_input_identities=inputs,public_result_paths=public,
        dedicated_supervisor=dict(path=supervisor_path,**identity(supervisor)),
        transport_driver=identity(driver),public_entry_template=identity(entry_template),
        required_external_cgroup_memory_max_bytes=2147483648,scientific_launch_limit=1,
        planned_native_invocations=6,policy_runs=27,charged_failure_fixtures=1,
        inherited_native_evidence_reexecuted=False,transport_creation_model_or_native_calls=0,
        resource_limits_set_only_in_dedicated_os_driver=True,execution_requires_root_transport_review=True)
    run_id = write(own/"RUN_FREEZE_V1.json",run)
    add(prefix+"SOURCE_FREEZE_V1.json",source_raw)
    for name in ("TRANSPORT_DRIVER.py","PUBLIC_ENTRY_TEMPLATE.py","completion_control_supervisor_v1.py",
                 "RUN_FREEZE_V1.json","PRIVATE_INPUTS_V1.json","TRANSPORT_PROTOCOL_V1_ZH.md"):
        add(prefix+"transport/"+name,(own/name).read_bytes())
    packet = dict(schema="hepta.holding-control-transport-packet.v1",sources=records,
        private_inputs=inputs,native_basename=native["basename"],scientific_directory=prefix.rstrip("/"),
        source_manifest=run["source_manifest"],run_freeze_path=run_path,run_freeze_identity=run_id,
        supervisor_path=supervisor_path,public_result_paths=public)
    packet_raw = json.dumps(packet,sort_keys=True,separators=(",",":")).encode()
    compressed = zlib.compress(packet_raw,9)
    with (own/"TRANSPORT_PACKET.json.zlib").open("xb") as handle:
        handle.write(compressed)
    entry_text = entry_template.decode()
    substitutions = dict(__PACKET_B64__=base64.b64encode(compressed).decode(),
        __DRIVER_B64__=base64.b64encode(zlib.compress(driver,9)).decode(),
        __PACKET_SHA256__=hashlib.sha256(packet_raw).hexdigest(),__DRIVER_SHA256__=hashlib.sha256(driver).hexdigest())
    for placeholder,value in substitutions.items():
        if entry_text.count(placeholder)!=1:
            raise ValueError("thin entry placeholder identity")
        entry_text = entry_text.replace(placeholder,value)
    entry = entry_text.encode()
    for name,raw in (("source.py",entry),("TRANSPORT_DRIVER.py",driver)):
        ast.parse(raw,filename=name)
    if len(entry)>262144:
        raise ValueError("provider source cap")
    with (own/"source.py").open("xb") as handle:
        handle.write(entry)
    parent = Path("/tmp/ca8ebade3ce1-natural-new-source/completion_ndu_control_transport_v2.py").read_bytes()
    parent_entry = Path("/tmp/ndu-ca8ebade3ce1-runtime/joint_state_transport_v1/PUBLIC_ENTRY_TEMPLATE.py").read_bytes()
    if (identity(parent)["sha256"]!="cdd5b9405633d94158582740e04b00b3faf704241fc526657431f10297313c30"
            or identity(parent_entry)["sha256"]!="91c473a94d7229f68fcb0ddac472452ab945a2aff665f57fdf7af2db07468995"):
        raise ValueError("executed transport ancestors changed")
    patch = "".join(difflib.unified_diff(parent.decode().splitlines(True),driver.decode().splitlines(True),
        fromfile="completion_v2/transport.py",tofile="holding/TRANSPORT_DRIVER.py"))
    patch += "".join(difflib.unified_diff(parent_entry.decode().splitlines(True),entry_template.decode().splitlines(True),
        fromfile="joint20/PUBLIC_ENTRY_TEMPLATE.py",tofile="holding/PUBLIC_ENTRY_TEMPLATE.py"))
    with (own/"TRANSPORT_DERIVATION.patch").open("x") as handle:
        handle.write(patch)
    names = ["BUILD_BUNDLE.py","TRANSPORT_DRIVER.py","PUBLIC_ENTRY_TEMPLATE.py","completion_control_supervisor_v1.py",
        "RUN_FREEZE_V1.json","PRIVATE_INPUTS_V1.json","TRANSPORT_PROTOCOL_V1_ZH.md",
        "TRANSPORT_PACKET.json.zlib","source.py","TRANSPORT_DERIVATION.patch"]
    result = dict(schema="hepta.holding-deployment-transport-candidate.v1",
        files={name:identity((own/name).read_bytes()) for name in names},source_freeze=identity(source_raw),
        scientific_source_count=len(source["files"]),packet_source_count=len(records),private_input_count=len(inputs),
        private_input_bytes=25198100,public_result_whitelist_count=65,scientific_launches=0,
        model_imports=0,native_runs=0,original_supervisor_byte_exact=True,
        entry_changes_kernel_resource_limits=False,ast_valid=True)
    candidate_id = write(own/"CANDIDATE_V1.json",result)
    print(json.dumps(dict(candidate=candidate_id,run_freeze=run_id,entry=identity(entry),packet_sources=len(records))))


if __name__=="__main__":
    main()
