"""Complete original/archive/source admission for the new backtracking audit."""
import ast
import base64
import hashlib
import math
import zlib
from audit_words import need,fields,same,parse,sha
from audit_originals import identity,relative
from backtrack_audit_inputs import CONTEXTS,LABELS

PROVENANCE=("LAUNCH_INTENT.json","PROCESS_USAGE_BEFORE.json","CONFIGURATION.json",
 "NATIVE_INPUT_ATTESTATION_BEFORE.original.json","NATIVE_RESOURCE_ATTESTATION.original.json","DISK_ADMISSION.json",
 "IDENTITIES_BEFORE.json","IDENTITIES_AFTER.json","ENVIRONMENT_BEFORE.json","ENVIRONMENT_AFTER.json",
 "ENVIRONMENT_COMPARISON_BEFORE.json","ENVIRONMENT_COMPARISON_AFTER.json",
 "science_stdout.original.txt","science_stderr.original.txt","SCIENTIFIC_PROGRESS.json",
 "SCIENTIFIC_PREFIX_INDEX.json","PROCESS_USAGE_AFTER.json","SCIENTIFIC_TERMINAL.json","SCIENTIFIC_RETURN.json")


def science_names():
    modes=list(range(4))
    for a in range(4):
        for _ in range(2):
            modes.append(a)
            modes.extend(b for b in range(4) for _ in range(2))
    need(len(modes)==76 and all(modes.count(a)==19 for a in range(4)),"Full payload ordering")
    suffix=tuple("payloads/%03d.%s"%(i,("txt","png","wav","avi")[m]) for i,m in enumerate(modes))
    names={"baseline/AGGREGATE.json","SELECTION.json"}
    names|={"integration/"+n+".json" for n in ("INPUT_ADMISSION","POSTCHECK","TIMINGS","SUMMARY")}
    for label in LABELS:
        prefix="candidates/"+label+"/"
        names|={prefix+n for n in ("parameters.words","parameters.layout.json","PROPOSAL.json","AGGREGATE.json")}
        for c in CONTEXTS:
            names|={prefix+"context_%02d/"%c+n for n in suffix+("GENERATION.json","SCORES.json")}
    need(len(names)==1890,"Exactly1890 scientific files")
    return names


def git_identity(raw):
    return {**identity(raw),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def envelope(entry):
    literals={}
    for n in ast.parse(entry,filename="retained_ENTRY.py").body:
        if type(n) is ast.Assign and len(n.targets)==1 and type(n.targets[0]) is ast.Name:
            name=n.targets[0].id
            if name in ("PAYLOAD_B64","PAYLOAD_SHA256"):
                need(name not in literals and type(n.value) is ast.Constant
                     and type(n.value.value) is str,"Unique literal source envelope")
                literals[name]=n.value.value
    need(set(literals)=={"PAYLOAD_B64","PAYLOAD_SHA256"},"Two literal envelope fields")
    d=zlib.decompressobj()
    raw=d.decompress(base64.b64decode(literals["PAYLOAD_B64"],validate=True),768*1024+1)
    need(len(raw)<=768*1024 and d.eof and not d.unused_data and not d.unconsumed_tail
         and sha(raw)==literals["PAYLOAD_SHA256"],"Bounded whole embedded source")
    return raw,parse(raw)


def admit(archive,external,bindings):
    for role in ("configuration","build","execution_source_manifest"):
        same(identity(external[role]),bindings[role],"Fixed concrete candidate "+role)
    cfg=parse(external["configuration"]);build=parse(external["build"]);sm=parse(external["execution_source_manifest"])
    same(cfg["schema"],"actual-backtrack-single-execution-v1","New configuration schema")
    same(build["schema"],"actual-backtrack-source-build-v1","New source-only build schema")
    same(sm["schema"],"actual-backtrack-complete-execution-source-v1","New execution source manifest")
    need(build["passed"] is True and build["candidate_imports"]==0 and build["scientific_executions"]==0
         and build["provider_operations"]==0 and build["source_before"]==build["source_after"],
         "Fixed source-only build provenance")
    need(cfg["request_id"]==bindings["request_id"] and cfg["automatic_retry"] is False
         and cfg["scientific_submit_limit"]==1 and cfg["profile"]=="private-ml-cpu600-as16g-art96m-v1",
         "Fixed one-request scientific contract")
    need(sm["candidate_imports"]==0 and sm["scientific_executions"]==0 and sm["provider_operations"]==0,
         "Source-only concrete candidate scope")
    same(sm["configuration"],git_identity(external["configuration"]),"Manifest binds full configuration")
    same(build["configuration"],sm["configuration"],"Build/config binding")
    same(build["source_manifest"],git_identity(external["execution_source_manifest"]),"Build/source binding")
    same(build["entry"],sm["entry"],"Build/entry binding")
    same(build["private_inputs"],cfg["inputs"],"All three original private inputs")
    same(build["private_manifest"],cfg["private_manifest"],"Native declaration identity")
    same(cfg["science_source_manifest"],bindings["science_source_manifest"],"Fixed scientific source closure")
    same(cfg["transport_source_manifest"],bindings["transport_source_manifest"],"Fixed transport closure")
    sources=sm["files"]
    need(type(sources) is dict and len(sources)==build["source_file_count"]==36,"All36 source originals")
    source_ids={}
    for name,desc in sources.items():
        relative(name);raw=archive.read("provenance/originals/"+name)
        same(git_identity(raw),desc,"Every source byte and Git blob identity")
        source_ids[name]=identity(raw)
    entry=archive.read("provenance/originals/ENTRY.py")
    same(git_identity(entry),sm["entry"],"Full original ENTRY")
    source_ids["ENTRY.py"]=identity(entry)
    payload_raw,payload=envelope(entry)
    same(git_identity(payload_raw),sm["payload"],"Complete embedded payload identity")
    same(build["payload"],sm["payload"],"Build/payload identity")
    fields(payload,("schema","configuration","files"),"New exact source envelope schema")
    same(payload["schema"],"actual-backtrack-source-envelope-v1","New envelope version")
    same(payload["configuration"],cfg,"Embedded actual configuration")
    rows=payload["files"]
    need(type(rows) is list and len(rows)==36 and len({r["name"] for r in rows})==36,
         "Every unique embedded source")
    for row in rows:
        fields(row,("name","text","bytes","sha256"),"Exact original source envelope row")
        name=relative(row["name"]);raw=row["text"].encode("utf8")
        same(identity(raw),{k:row[k] for k in ("bytes","sha256")},"Embedded source descriptor")
        need(raw==archive.read("provenance/originals/"+name),"Embedded source equals original snapshot")
    same({r["name"] for r in rows},set(sources),"Exact embedded source namespace")
    need(archive.read("provenance/CONFIGURATION.json")==external["configuration"],"Whole configuration bytes")
    all_ids=source_ids|{"input/"+n:d for n,d in cfg["inputs"].items()}
    for name,want in all_ids.items():
        same(identity(archive.read("provenance/originals/"+name)),want,"Every source and input original")
    for phase in ("BEFORE","AFTER"):
        same(archive.json("provenance/IDENTITIES_"+phase+".json"),
             {"expected":all_ids,"observed":all_ids,"changed_originals":{},"equal":True,"errors":[]},
             "Full source/input recorded before-after identities")
    names=science_names();same(set(cfg["science_file_caps"]),names,"Independently enumerated scientific namespace")
    expected={"FILE_MANIFEST.json"}|{"science/"+n for n in names}
    expected|={"provenance/"+n for n in PROVENANCE}
    expected|={"provenance/originals/"+n for n in all_ids}
    same(set(archive.names),expected,"Full complete archive namespace with no extra or missing files")
    need(archive.raw_bytes<=cfg["complete_raw_cap"]==134217728
         and len(archive.names)<=cfg["complete_file_cap"]==4096
         and len(archive.raw)<=cfg["archive_byte_cap"]==99614720,"Exact bounded original archive")
    science=archive.view("science")
    science_index={n:archive.index["science/"+n] for n in names}
    for n,d in science_index.items():
        need(d["bytes"]<=cfg["science_file_caps"][n],"Frozen individual scientific cap")
    prefix=archive.json("provenance/SCIENTIFIC_PREFIX_INDEX.json")
    same(prefix["files"],science_index,"Every complete scientific original indexed")
    same(prefix["complete"],True,"Complete prefix")
    same(prefix["raw_bytes"],sum(d["bytes"] for d in science_index.values()),"Full scientific byte extent")
    need(prefix["raw_bytes"]<=cfg["science_raw_cap"]==100663296,"Scientific raw byte bound")
    same(archive.json("provenance/SCIENTIFIC_TERMINAL.json"),
        {"started":True,"completed":True,"identity_ok":True,"errors":[],"scientific_retries":0,
         "native_exit_and_after_attestation_require_external_collection":True},"Complete producer terminal")
    native=parse(external["native_collection"])
    for key,value in (("schema","actual-backtrack-complete-original-collection-gate-v1"),("passed",True),
        ("request_id",cfg["request_id"]),("native_state","succeeded"),("hold_runtime",False),
        ("scientific_passed",True),("native_scientific_exit",0),("native_submit_attempts",1),
        ("native_stopped",True),("original_files",30),("scientific_original_files",1890),
        ("source_files",37),("all_namespace_CRC_member_SHA_checked",True),
        ("both_native_input_attestations_verified",True),("source_input_unchanged",True),
        ("two_durable_copies_verified",True),("same_host_not_independent_failure_domains",True)):
        same(native[key],value,"Fixed external collector claim "+key)
    same(native["archive"],identity(archive.raw),"Collector binds exact original archive")
    same(native["members"],len(archive.names),"Collector member count")
    same(native["raw_bytes"],archive.raw_bytes,"Collector raw extent")
    same(native["collector_source"],bindings["collector_source"],"Frozen native collector source")
    for key,role in (("configuration","configuration"),("build_receipt","build"),
                     ("source_manifest","execution_source_manifest")):
        same(native[key],identity(external[role]),"Collector/source linkage")
    same(native["entry_sha256"],sm["entry"]["sha256"],"Collector/entry linkage")
    need(type(native["total_original_bytes"]) is int and 0<native["total_original_bytes"]<=100663296,
         "Externally observed30-original aggregate cap")
    env=archive.json("provenance/ENVIRONMENT_BEFORE.json")
    same(archive.json("provenance/ENVIRONMENT_AFTER.json"),env,"Actual environment before-after")
    old=cfg["original_environment"]
    for k in ("python","python_version","torch_threads","torch_interop_threads"):
        same(env[k],old[k],"Original numerical environment interface")
    for name in ("numpy","scipy","mpmath","torch"):
        for k in ("metadata","actual","bytes","sha256"):
            same(env["packages"][name][k],old["packages"][name][k],"Original package entry interface")
    differences=[]
    for key in ("python","python_version","executable","torch_threads","torch_interop_threads"):
        if env[key]!=old[key]:
            differences.append({"field":key,"original":old[key],"current":env[key],"critical":key!="executable"})
    for name in ("numpy","scipy","mpmath","torch"):
        for key in ("actual","metadata","bytes","sha256","module_file"):
            a,b=old["packages"][name][key],env["packages"][name][key]
            if a!=b:differences.append({"field":"packages."+name+"."+key,"original":a,"current":b,
                                       "critical":key!="module_file"})
    comparison={"schema":"actual-backtrack-environment-comparison-v1","original":old,"current":env,
        "differences":differences,"critical_numerical_interfaces_equal":True,
        "full_compiled_library_or_hardware_identity_claimed":False}
    for phase in ("BEFORE","AFTER"):
        same(archive.json("provenance/ENVIRONMENT_COMPARISON_"+phase+".json"),comparison,"Exact environment differences")
    binding=archive.json("provenance/originals/backtrack/SOURCE_BINDINGS.json")
    return cfg,binding,{"schema":"backtrack-complete-original-admission-v1","passed":True,
        "archive":identity(archive.raw),"members":len(archive.names),"raw_bytes":archive.raw_bytes,
        "scientific_files":1890,"source_originals_including_ENTRY":37,"private_input_originals":3,
        "all_original_member_CRC_SHA_and_namespace_checked":True,
        "native_collection":identity(external["native_collection"]),
        "native_30_files_and_two_copies_rechecked_here":False,
        "native_collection_scope":"Externally SHA-bound frozen collector claim, not a second provider workflow.",
        "environment":env,"environment_differences":differences,"source_manifest":identity(external["execution_source_manifest"])}


def integration(archive,cfg,inputs,selected):
    science=archive.view("science")
    before={n:identity(v) for n,v in inputs.before.items()}
    gradients={n:identity(v) for n,v in inputs.gradient.items()}
    arrays={"embeddings":identity(b"".join(inputs.embeddings)),"masks":identity(b"".join(inputs.masks))}
    same(science.json("integration/INPUT_ADMISSION.json"),{
        "schema":"actual-backtrack-original-input-admission-v1","input_identities":cfg["inputs"],
        "before":before,"gradients":gradients,"arrays":arrays,"contexts":list(CONTEXTS),
        "full_blocks":22,"active_gradient_blocks":18,"target_payloads_read_before_generation":0,
        "original_norm_metadata":inputs.original_proposal["global_gradient_l2"],
        "original_step_f64":{"value":.125,"hex_le":"000000000000c03f","represented_exact":["1","8"]},
        "baseline_score_records":8,"encoder_calls":0,"gradient_calls":0,"baseline_forward_calls":0},
        "Full recorded scientific input admission")
    same(science.json("integration/POSTCHECK.json"),{"before_parameters":before,
        "gradient_parameters":gradients,"input_arrays":arrays,"original_before_unchanged":True,
        "original_gradient_unchanged":True,"original_inputs_unchanged":True,
        "physical_signature":inputs.physical_signature,"physical_signature_unchanged":True},
        "Full recorded scientific postcheck")
    expected=dict(cfg["required_result"],selected_label=selected)
    same(science.json("integration/SUMMARY.json"),expected,"Fixed full scientific summary")
    same(archive.json("provenance/SCIENTIFIC_RETURN.json"),expected,"Scientific return original")
    progress=archive.json("provenance/SCIENTIFIC_PROGRESS.json")
    same(progress,{"schema":"actual-backtrack-progress-v1",
        "current":"all-three-complete-pending-external-retention","complete_candidates":list(LABELS),
        "generation_counts":{label:8 for label in LABELS},"target_payload_read_calls":96,
        "candidate":LABELS[-1],"context":15},"Complete recorded schedule progress")
    timing=science.json("integration/TIMINGS.json")
    fields(timing,("seconds","sequential_same_process","includes_raw_original_retention","not_a_training_throughput_benchmark"),
           "Fixed timing record fields")
    for key in ("sequential_same_process","includes_raw_original_retention","not_a_training_throughput_benchmark"):
        same(timing[key],True,"Timing scope")
    same(set(timing["seconds"]),set(LABELS)|{"before_summary_seconds"},"Every prospective timing field")
    values=[timing["seconds"]["before_summary_seconds"]]
    for label in LABELS:
        row=timing["seconds"][label]
        fields(row,("generation_and_retention_seconds","scoring_aggregation_and_postcheck_seconds","whole_candidate_seconds"),
               "Fixed candidate cost fields")
        values.extend(row.values())
    need(all(type(v) is float and math.isfinite(v) and v>=0 for v in values),"All recorded costs finite/nonnegative")
    return {"schema":"backtrack-recorded-integration-audit-v1","passed":True,
        "recorded_schedule_and_identity_fields_matched":True,"source_temporal_order_independently_replayed":False,
        "runtime_grad_flags_storage_pointers_or_costs_independently_measured":False,
        "timings":timing,"timing_caveat":"before_summary_seconds is the producer's full elapsed interval despite its name.",
        "new_model_encoder_gradient_or_optimizer_calls_by_reader":0}
