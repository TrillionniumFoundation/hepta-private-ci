"""Bind full science originals to the externally frozen execution source."""
import ast
import base64
import hashlib
from pathlib import PurePosixPath
import zlib
from audit_words import need,fields,same,parse,sha,digest
from audit_originals import identity,relative
from audit_inputs import INPUT_SHA,INPUT_BYTES
from audit_parameters import HEAD_SHA

COMPONENTS={
 "stateful":"c782581f1f0962243ea9d4f7c593395638be2039e899222a854ac3841073df3a",
 "actual":"6ff0e711709c3c384a416237fa0b55e093b72b26635897a502876ca03d4999f3",
 "joint":"35bbe799e3b18880dbd6516020cae1395a812e5bc31e656b97aef1f7e41f092c",
 "actual_panel":"b2d016b40efa59b3bdeb62b6325ddf461e4521deda61a04a094522d10d8ffaf4"}
INPUTS={"head8.f32le":{"bytes":3308588,"sha256":HEAD_SHA},
        "stateful_train_inputs.private.zip":{"bytes":INPUT_BYTES,"sha256":INPUT_SHA}}
PACKAGES={"numpy":"2.4.6","scipy":"1.16.3","mpmath":"1.3.0","torch":"2.14.1+cpu"}


def git_identity(raw):
    return {**identity(raw),"git_blob_sha1":hashlib.sha1(
        b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def envelope(entry):
    tree=ast.parse(entry,filename="original_ENTRY.py")
    literals={}
    for node in tree.body:
        if type(node) is ast.Assign and len(node.targets)==1 and type(node.targets[0]) is ast.Name:
            key=node.targets[0].id
            if key in ("PAYLOAD_B64","PAYLOAD_SHA256"):
                need(key not in literals and type(node.value) is ast.Constant
                     and type(node.value.value) is str,"Single literal source envelope")
                literals[key]=node.value.value
    need(set(literals)=={"PAYLOAD_B64","PAYLOAD_SHA256"},"Two actual ENTRY literals")
    packed=base64.b64decode(literals["PAYLOAD_B64"],validate=True)
    dec=zlib.decompressobj();raw=dec.decompress(packed,768*1024+1)
    need(len(raw)<=768*1024 and dec.eof and not dec.unused_data and not dec.unconsumed_tail,
         "Complete bounded source envelope")
    need(digest(literals["PAYLOAD_SHA256"])==sha(raw),"Exact embedded-source SHA")
    value=parse(raw)
    fields(value,("schema","configuration","files"),"Exact new source-envelope schema")
    same(value["schema"],"stateful-joint-source-envelope-v1","Execution envelope version")
    return raw,value,literals


def verify_execution(archive,external):
    cfg=parse(external["configuration"]);build=parse(external["build"])
    manifest=parse(external["source_manifest"])
    same(cfg["schema"],"stateful-joint-single-execution-v1","Fixed new single-run contract")
    same(build["schema"],"stateful-joint-source-build-v1","Source-only original build")
    same(manifest["schema"],"stateful-joint-complete-execution-source-v1","Complete producer source manifest")
    same(build["passed"],True,"Original exact build completion")
    same(build["candidate_imports"],0,"Source-only builder")
    same(build["scientific_executions"],0,"Builder not science")
    same(build["provider_operations"],0,"Builder not provider execution")
    same(build["request_id"],cfg["request_id"],"One fixed owning task")
    same(cfg["inputs"],INPUTS,"Exact two original inputs")
    same(cfg["scientific_component_manifests"],COMPONENTS,"All four frozen scientific component closures")
    same(build["source_before"],build["source_after"],"Original build/source before-after identities")
    same(build["configuration"],git_identity(external["configuration"]),"Full external configuration")
    same(build["source_manifest"],git_identity(external["source_manifest"]),"Full external source manifest")
    same(manifest["configuration"],git_identity(external["configuration"]),"Manifest configuration")
    same(manifest["candidate_imports"],0,"Complete source-only manifest")
    entry=archive.read("provenance/originals/ENTRY.py")
    need(len(entry)<=262144,"Installed source-byte cap")
    same(build["entry"],git_identity(entry),"External full ENTRY binding")
    same(manifest["entry"],git_identity(entry),"Manifest whole ENTRY")
    payload,env,literals=envelope(entry)
    same(build["payload"],git_identity(payload),"Build's original source payload")
    same(manifest["payload"],git_identity(payload),"Manifest source payload")
    same(env["configuration"],cfg,"Actual ENTRY has the fixed config")
    need(archive.read("provenance/CONFIGURATION.json")==external["configuration"],
         "Exact config bytes preserved in original science")
    files=env["files"];need(type(files) is list and 1<=len(files)<=96,"Bounded full runtime closure")
    originals={};wanted={}
    for row in files:
        fields(row,("name","bytes","sha256","text"),"Exact embedded original source row")
        name=relative(row["name"])
        need(name not in originals and name!="ENTRY.py" and not name.startswith("input/"),
             "Unique source namespace")
        need(type(row["text"]) is str,"Original UTF8 source text")
        raw=row["text"].encode("utf-8")
        same({k:row[k] for k in ("bytes","sha256")},identity(raw),"Every embedded source size/SHA")
        need(archive.read("provenance/originals/"+name)==raw,"Whole source original preserved")
        originals[name]=raw;wanted[name]=identity(raw)
    same(manifest["files"],{n:git_identity(raw) for n,raw in originals.items()},
         "All original runtime sources, no unbound source")
    template=originals["execution/ENTRY_TEMPLATE.py"]
    for token in (b"__PAYLOAD_B64__",b"__PAYLOAD_SHA256__"):
        need(template.count(token)==1,"One frozen template literal")
    rebuilt=template.replace(b"__PAYLOAD_B64__",literals["PAYLOAD_B64"].encode())
    rebuilt=rebuilt.replace(b"__PAYLOAD_SHA256__",literals["PAYLOAD_SHA256"].encode())
    need(rebuilt==entry,"Whole ENTRY exactly equals the preserved source template and actual literals")
    same(build["source_file_count"],len(originals),"Complete embedded source count")
    same(build["source_raw_bytes"],sum(map(len,originals.values())),"Full source raw bytes")
    for name,pin in COMPONENTS.items():
        need(sha(originals[name+"/SOURCE_MANIFEST.json"])==pin,"Scientific component manifest original")
        component=parse(originals[name+"/SOURCE_MANIFEST.json"])
        for path,d in component["files"].items():
            raw=originals[name+"/"+relative(path)]
            same(identity(raw),{k:d[k] for k in ("bytes","sha256")},"Transitive scientific source")
    lineage=originals["lineage/COMBINED_SOURCE_MANIFEST.json"]
    need(sha(lineage)=="69f0fd9023b8808d07f66cbd05efb170bc1f5c2f68e48f6344204e73b5dcb06e",
         "Unchanged inherited carry/core/DAG source manifest")
    for name,d in parse(lineage)["files"].items():
        if name.startswith(("carry/","core/","dag/")):
            same(identity(originals[name]),{k:d[k] for k in ("bytes","sha256")},
                 "Every inherited runtime source original")
    originals["ENTRY.py"]=entry;wanted["ENTRY.py"]=identity(entry)
    for name,pin in INPUTS.items():
        raw=archive.read("provenance/originals/input/"+name)
        same(identity(raw),pin,"Complete native input retained")
        originals["input/"+name]=raw;wanted["input/"+name]=pin
    for when in ("BEFORE","AFTER"):
        proof=archive.json("provenance/IDENTITIES_"+when+".json")
        same(proof,{"expected":wanted,"observed":wanted,"changed_originals":{},"equal":True,"errors":[]},
             "Complete producer source/input "+when+" proof")
    proof=archive.json("provenance/NATIVE_INPUT_ATTESTATION_BEFORE.original.json")
    same(proof["schema"],"hepta-colab-private-input-attestation-cpu600-v1","Installed native input schema")
    need(digest(proof["manifest_sha256"])==cfg["private_manifest"]["sha256"],
         "Before native declaration SHA")
    binding=proof["router_binding"]
    fields(binding,("task_id","intent_sha256","account_identity_sha256"),"Original ownership fields")
    same(binding["task_id"],cfg["request_id"],"Original native ownership")
    digest(binding["intent_sha256"]);digest(binding["account_identity_sha256"])
    same(proof["all_file_bytes_verified_before_child"],True,"Before byte gate")
    same(proof["all_file_bytes_unchanged_after_child"],None,"Before record is not an after claim")
    same(proof["total_bytes"],3889272,"Exact two-file private input bytes")
    need(type(proof["input_root"]) is str and PurePosixPath(proof["input_root"]).is_absolute(),
         "Original absolute input-root record")
    rows=proof["files"];need(type(rows) is list and len(rows)==2,"Two original input descriptors")
    for row in rows:
        fields(row,("name","bytes","sha256"),"Original private descriptor")
    same({r["name"]:{k:r[k] for k in ("bytes","sha256")} for r in rows},INPUTS,
         "Native attestation covers the exact complete inputs")
    native=archive.json("provenance/NATIVE_RESOURCE_ATTESTATION.original.json")
    usage_before=archive.json("provenance/PROCESS_USAGE_BEFORE.json")
    usage_after=archive.json("provenance/PROCESS_USAGE_AFTER.json")
    same(native["schema"],"hepta-colab-private-process-resource-cpu600-v1","Native resource record")
    same(native["profile"],cfg["process_profile"],"Exact installed private resource profile")
    same(native["identity"],{k:proof[k] for k in
         ("job_id","payload_sha256","endpoint","kernel_id","session_id")},"Same native child identity")
    same(native["code_sha256"],sha(entry),"Native source binding")
    same(native["cgroup_enforced"],False,"Process limits are not a cgroup claim")
    for obj in (usage_before,usage_after):
        same(obj["cumulative_process_counters_not_reset_by_entry"],True,"Recorded CPU scope")
        same(obj["affinity"],native["affinity"],"Recorded fixed one-CPU affinity")
        same(obj["nice"],native["nice"],"Recorded niceness")
        same(obj["rlimits"],native["actual_rlimits"],"Recorded actual native limits")
        need(len(obj["affinity"])==1 and type(obj["affinity"][0]) is int
             and type(obj["nice"]) is int and obj["nice"]>=15,"Bounded recorded CPU allocation")
        for key in ("user_seconds","system_seconds","maxrss_KiB_linux"):
            need(type(obj[key]) in (int,float) and obj[key]>=0,"Finite nonnegative process counters")
    maxima={"CPU":(550,560),"AS":(16<<30,16<<30),"FSIZE":(4<<20,4<<20),
            "NOFILE":(64,64),"CORE":(0,0)}
    same(set(native["actual_rlimits"]),set(maxima),"Exact recorded resource fields")
    for key,upper in maxima.items():
        values=native["actual_rlimits"][key]
        need(type(values) is list and len(values)==2
             and all(type(v) is int and 0<=v<=m for v,m in zip(values,upper)),
             "Recorded resource maxima")
    disk=archive.json("provenance/DISK_ADMISSION.json")
    same(disk["minimum_free_work_bytes"],cfg["minimum_free_work_bytes"],"Fixed disk admission")
    need(type(disk["available_bytes"]) is int
         and disk["available_bytes"]>=disk["minimum_free_work_bytes"]>=536870912,"Observed free-disk admission")
    same(disk["complete_raw_cap"],cfg["complete_raw_cap"],"Raw output cap")
    same(disk["archive_byte_cap"],cfg["archive_byte_cap"],"Compressed output cap")
    env_before=archive.json("provenance/ENVIRONMENT_BEFORE.json")
    env_after=archive.json("provenance/ENVIRONMENT_AFTER.json")
    same(env_before,env_after,"Full same-process package/module identity before and after")
    same(env_before["python_version"],"3.13.18","Recorded original Python version")
    same(env_before["torch_threads"],1,"One Torch thread")
    same(env_before["torch_interop_threads"],1,"One Torch interop thread")
    same(set(env_before["packages"]),set(PACKAGES),"All four actual package observations")
    for name,version in PACKAGES.items():
        row=env_before["packages"][name]
        fields(row,("metadata","actual","module_file","bytes","sha256"),"Full actual package record")
        same(row["metadata"],version,"Expected metadata version")
        same(row["actual"],version,"Expected actual imported version")
        need(type(row["module_file"]) is str and PurePosixPath(row["module_file"]).is_absolute()
             and type(row["bytes"]) is int and row["bytes"]>0,"Original module-entry description")
        digest(row["sha256"])
    terminal=archive.json("provenance/SCIENTIFIC_TERMINAL.json")
    same(terminal,{"started":True,"completed":True,"identity_ok":True,"errors":[],
        "scientific_retries":0,"native_exit_and_after_attestation_require_external_collection":True},
        "Complete original scientific record, no success inference from a prefix")
    result=archive.json("provenance/SCIENTIFIC_RETURN.json")
    for key,value in cfg["required_result"].items():
        same(result[key],value,"Fixed scientific return "+key)
    same(archive.read("provenance/SCIENTIFIC_RETURN.json"),
         archive.read("science/integration/SUMMARY.json"),"Full integration return original")
    science={n.removeprefix("science/"):d for n,d in archive.index.items() if n.startswith("science/")}
    need(set(science)==set(cfg["science_file_caps"]) and len(science)==1585,
         "Exact fixed complete scientific namespace")
    for name,d in science.items():
        cap=cfg["science_file_caps"][name]
        need(type(cap) is int and 0<cap<=4194304 and d["bytes"]<=cap,"Every scientific file cap")
    need(sum(d["bytes"] for d in science.values())<=cfg["science_raw_cap"]<=208<<20,
         "Complete science raw capacity")
    index=archive.json("provenance/SCIENTIFIC_PREFIX_INDEX.json")
    same(index,{"files":science,"raw_bytes":sum(d["bytes"] for d in science.values()),"complete":True},
         "Complete original scientific index")
    required=("LAUNCH_INTENT.json","PROCESS_USAGE_BEFORE.json","CONFIGURATION.json",
       "NATIVE_INPUT_ATTESTATION_BEFORE.original.json","NATIVE_RESOURCE_ATTESTATION.original.json",
       "DISK_ADMISSION.json","IDENTITIES_BEFORE.json","ENVIRONMENT_BEFORE.json",
       "science_stdout.original.txt","science_stderr.original.txt","SCIENTIFIC_RETURN.json",
       "SCIENTIFIC_PROGRESS.json","IDENTITIES_AFTER.json","ENVIRONMENT_AFTER.json",
       "SCIENTIFIC_PREFIX_INDEX.json","PROCESS_USAGE_AFTER.json","SCIENTIFIC_TERMINAL.json")
    expected={"FILE_MANIFEST.json"}|{"provenance/"+n for n in required}
    expected|={"provenance/originals/"+n for n in originals}|{"science/"+n for n in science}
    same(archive.names,frozenset(expected),"All complete archive originals, no extra files")
    need(archive.raw_bytes<=cfg["complete_raw_cap"]<=240<<20
         and len(archive.names)<=cfg["complete_file_cap"]<=4096
         and len(archive.raw)<=cfg["archive_byte_cap"]<=95<<20,"Complete original capacity contract")
    launch=archive.json("provenance/LAUNCH_INTENT.json")
    same(launch["payload_sha256"],sha(payload),"Original launch envelope")
    same(launch["scientific_retries"],0,"No retry claim")
    return {"schema":"stateful-saved-execution-binding-v1","archive":identity(archive.raw),
        "all_original_members":len(archive.names),"all_original_member_bytes":archive.raw_bytes,
        "source_files":len(files),"science_files":len(science),
        "source_manifest":identity(external["source_manifest"]),"entry":identity(entry),
        "configuration":identity(external["configuration"]),"build":identity(external["build"]),
        "environment":env_before,"resource_before":usage_before,"resource_after":usage_after,
        "complete_source_input_before_after_records_equal":True,
        "before_native_attestation_checked":True,
        "native_after_stopped_exit_and_two_durable_copies_rechecked_here":False,
        "scope":"Complete saved source/input/provenance binding; native authenticity and after collection are separately gated."}


def link_native_collection(raw,binding,external):
    """Check a pinned collector report, not re-access its provider or copies."""
    gate=parse(raw);cfg=parse(external["configuration"])
    same(gate["schema"],"stateful-joint-complete-original-collection-gate-v1","New native collector scope")
    for key,value in (("passed",True),("request_id",cfg["request_id"]),("native_state","succeeded"),
       ("hold_runtime",False),("scientific_passed",True),("scientific_modules_imported",False),
       ("science_replayed",False),("native_scientific_exit",0),("native_submit_attempts",1),
       ("native_stopped",True),("original_files",30),("all_namespace_CRC_member_SHA_checked",True),
       ("both_native_input_attestations_verified",True),("source_input_unchanged",True),
       ("two_durable_copies_verified",True),("same_host_not_independent_failure_domains",True)):
        same(gate[key],value,"Externally verified collection "+key)
    same(gate["archive"],binding["archive"],"Same whole original science archive")
    same(gate["members"],binding["all_original_members"],"Same complete original members")
    same(gate["raw_bytes"],binding["all_original_member_bytes"],"Same complete raw extent")
    same(gate["scientific_original_files"],1585,"Same full scientific result")
    same(gate["source_files"],binding["source_files"]+1,"Original sources include ENTRY")
    for key,name in (("configuration","configuration"),("build_receipt","build"),
                     ("source_manifest","source_manifest")):
        same(gate[key],identity(external[name]),"Fixed collector external "+key)
    same(gate["entry_sha256"],binding["entry"]["sha256"],"Same executed ENTRY")
    same(gate["collector_source"],{"bytes":19370,
        "sha256":"285d3cbbbc5a8dda81940d5ec82eb04050c19ccc988a2b98dc29f2b5939f736c"},
        "Frozen original collector code")
    need(type(gate["collection_request"]["bytes"]) is int
         and 0<gate["collection_request"]["bytes"]<=1048576,"Bounded full original collection request")
    digest(gate["collection_request"]["sha256"])
    copies=gate["durable_copies"]
    fields(copies,("precollect","retention_mirror"),"Two explicitly preserved same-host copies")
    same(copies["precollect"],copies["retention_mirror"],"Reported full duplicate byte identities")
    copy=copies["precollect"];fields(copy,("originals","archive"),"Complete copy fields")
    same(copy["archive"],binding["archive"],"Both preserved complete archive identities")
    expected={"stateful_joint_results.part%02d"%i for i in range(1,25)}
    expected|={"stateful_joint_artifact_index.json","stateful_joint_execution_status.json",
               "hepta-input-attestation.json","hepta-process-resources.json","stdout","stderr"}
    same(set(copy["originals"]),expected,"All30 preserved native original identities")
    for name,d in copy["originals"].items():
        fields(d,("bytes","sha256"),"Complete native file identity")
        cap=(8<<20) if name in ("stdout","stderr") else (4<<20)
        need(type(d["bytes"]) is int and 0<=d["bytes"]<=cap,"Recorded individual native cap")
        digest(d["sha256"])
    total=sum(d["bytes"] for d in copy["originals"].values())
    need(total<=96<<20,"Recorded aggregate cap includes provider logs")
    same(gate["total_original_bytes"],total,"All30 aggregate accounting")
    meta=gate["original_metadata_identities"]
    fields(meta,("entry","configuration","source_manifest","private_manifest","build_receipt",
        "execute_stdout","execute_stderr","native_status_stdout","native_status_stderr"),
        "Full original native/config metadata identity set")
    same(meta["entry"],binding["entry"],"Original executed source")
    same(meta["configuration"],identity(external["configuration"]),"Same original configuration")
    same(meta["source_manifest"],identity(external["source_manifest"]),"Same original source manifest")
    same(meta["build_receipt"],identity(external["build"]),"Same original source build")
    same(meta["private_manifest"],cfg["private_manifest"],"Same original private declaration")
    for d in meta.values():
        fields(d,("bytes","sha256"),"Exact metadata size/SHA")
        need(type(d["bytes"]) is int and 0<=d["bytes"]<=96<<20,"Bounded original metadata")
        digest(d["sha256"])
    return {"schema":"stateful-saved-native-collection-link-v1","passed":True,"receipt":identity(raw),
        "archive":binding["archive"],"entry":binding["entry"],"native_exit_zero_recorded":True,
        "originals30_and_two_copies_reported":True,"provider_or_copy_bytes_reaccessed_here":False,
        "same_host_copies_not_independent_failure_domains":True,
        "scope":"External exact-SHA collector evidence linked to this full science ZIP; native gate remains separate."}
