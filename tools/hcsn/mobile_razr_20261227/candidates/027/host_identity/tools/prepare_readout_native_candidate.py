#!/usr/bin/env python3
"""HOST-only readout candidate. Exit 4 is prepared but blocked, never adoption."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import signal
import stat
import struct
import subprocess
import sys
import time
import zipfile

SCHEMA = "hepta.phone-stem.host-native-candidate.v1"
APK = (58933363, "82811c45ad2f9732e2619a6bfe07234b55e53fa9d8bed85ddd1ee31f3e68f6ee")
STEM = (151768, "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6")
HEAD = (7952, "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929")
CORE_SHA = "58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09"
STEM_ENTRY = "assets/hcsn/leased-stem/leased-stem-java-f64.bin"
HEAD_ENTRY = "assets/hcsn/leased-stem/phone-readout-edited.f32le"
JAVA_CLASS = "org.trillionnium.hepta.hcsn.renewal.HostReadoutIdentityCapture"
ROWS = (64,64,64,64,64,64,64,64,64,28,28)
COLS = (32,64,64,64,64,64,64,64,64,71,71)
BINDING_BYTES = 158188
SOURCE_PINS = {
 "java-original/LeasedStemPhoneGlesMixed.java": (25760, "a0548d5f3421558a1cad811623251cb4a96c392e6ba242dbec4e42bd05f6f5ac"),
 "java-original/LeasedStemDenseKernel.java": (469, "6f79bf2d676fe0a3d1c13c4552ccbeb65d9d4664998726248d3f26b557270241"),
 "java-original/LeasedStemPhoneAdrenoDense.java": (16700, "ac3fcd4d798528de8d5b67518f43c4edc73489fdbbc2f0e8b6c78096014090cd"),
 "java-original/LeasedStemEglLease.java": (4545, "756950499d28b18ddfa8294585357aa21343e63c0993ea8820dfef655d4d7a4e"),
 "native-r4/lsq_parameters.c": (910429, "992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c"),
 "native-r4/lsq_model.h": (2637, "a56223ef85d618f8a2f7def11547a2de14aad739370ce7bde4b95126c8c8cda7"),
 "editor-v2/source/checked_edit.py": (6638, "a4ca599fe6787edd116256ad67a7a6b5918706d290c669d8070682ffcd794824"),
 "editor-v2/source/masked_readout.py": (12248, "39919c5be52324cc6e77d387b05cebf3f2bed6bf9b7ea7646b2972c3e6e87f0c"),
 "editor-v2/tools/propose_edit.py": (6289, "3127afa524a048a64706f48428b810c8354a64c88550284f8ee821f7f53ed555"),
 "editor-v2/requirements.txt": (13, "223e707367991159ca079d2ba375cc2bb7b0eae8e8be7ed837b76b0985ec5182"),
}
HELPER_PINS = {
 "HostReadoutIdentityCapture.java": (10460, "34cf9e001f60c59099846ac5772e802eeb33e65e5f42af4d43d7bef8e2d9973f"),
 "export_original_native_bindings.c": (2716, "3de0a0f1a63eb417dbccd3c886b9666dbde802338bd893c891f81b1e9fe64f7f"),
}
EDIT_FIELDS = {"schema","original_sha256","features","targets","mask","protection",
               "training_episode_ids","validation","max_stored_update_norm"}
VALIDATION_FIELDS = {"episode_id","features","expected_head","candidate_heads",
                     "minimum_score","minimum_margin","protected_heads"}
UNRESOLVED_GATES = [
 "original_native_parameter_generator_source_and_invocation_not_bound",
 "candidate_native_header_parameters_graphs_and_artifacts_not_built",
 "candidate_app_runtime_generation_and_signed_asset_configuration_not_built",
 "actual_android_qnn_heldout_precision_deadline_cleanup_not_qualified",
 "owner_atomic_adoption_retirement_and_deployment_rollback_not_implemented",
 "cold_start_followup_task_and_independent_outcome_not_qualified",
 "wsp_registered_owner_context_cohort_baseline_and_utility_observation_not_created",
]

class Refused(RuntimeError):
    pass

def need(ok, code):
    if not ok:
        raise Refused(code)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out

def bad_constant(_):
    raise Refused("NONFINITE_JSON_CONSTANT")

def parse_json(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates, parse_constant=bad_constant)

def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()

def read_regular(path, limit):
    fd = os.open(Path(path), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        st = os.fstat(stream.fileno())
        need(stat.S_ISREG(st.st_mode) and 0 <= st.st_size <= limit, "REGULAR_BOUNDED_INPUT")
        raw = stream.read(limit+1)
        need(len(raw) == st.st_size and len(raw) <= limit, "INPUT_CHANGED_OR_TOO_LARGE")
    return raw

def verify_pin(raw, pin, label):
    need(len(raw) == pin[0] and digest(raw) == pin[1], label+"_PIN_MISMATCH")
    return {"bytes": len(raw), "sha256": pin[1]}

def exact_keys(value, required, optional=()):
    need(type(value) is dict and set(required) <= set(value)
         and not (set(value)-set(required)-set(optional)), "UNKNOWN_OR_MISSING_FIELDS")

def read_frozen(path, sha, limit):
    need(type(sha) is str and re.fullmatch("[0-9a-f]{64}", sha), "EXPLICIT_SHA256")
    raw = read_regular(path, limit)
    need(digest(raw) == sha, "FROZEN_FILE_SHA256_MISMATCH")
    return raw

def create_file(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def identify(path):
    raw = read_regular(path, 512*1024*1024)
    return {"bytes": len(raw), "sha256": digest(raw)}

def extract_assets(apk_raw):
    verify_pin(apk_raw, APK, "SIGNED_026_APK")
    with zipfile.ZipFile(io.BytesIO(apk_raw)) as archive:
        names = [item.filename for item in archive.infolist()]
        need(len(names) == len(set(names)), "DUPLICATE_APK_ENTRY")
        output = {}
        for entry, pin in ((STEM_ENTRY, STEM), (HEAD_ENTRY, HEAD)):
            item = archive.getinfo(entry)
            need(item.file_size == pin[0] and not item.is_dir(), "ASSET_ENTRY_SIZE")
            need(not item.flag_bits & 1, "ENCRYPTED_ASSET_UNSUPPORTED")
            with archive.open(item) as stream:
                raw = stream.read(pin[0]+1)
            verify_pin(raw, pin, "SIGNED_ASSET")
            output[entry] = raw
    return output[STEM_ENTRY], output[HEAD_ENTRY]

def parse_binding(raw):
    need(len(raw) == BINDING_BYTES, "BINDING_BYTE_LENGTH")
    header = struct.unpack_from("<8s5I36d", raw)
    need(header[:5] == (b"HCSNBND1",1,11,39368,56), "BINDING_ABI_HEADER")
    need(header[5] == 1 and all(math.isfinite(v) for v in header[6:]), "FINITE_EXACT_CORE")
    offset, slots, count = 316, [], 0
    for slot, (rows, cols) in enumerate(zip(ROWS, COLS)):
        need(struct.unpack_from("<4I", raw, offset) == (slot,rows,cols,rows), "BINDING_SLOT_ORDER_SHAPE")
        offset += 16
        weight = raw[offset:offset+rows*cols*4]
        offset += len(weight)
        bias = raw[offset:offset+rows*4]
        offset += len(bias)
        for block in (weight,bias):
            need(all(math.isfinite(v[0]) for v in struct.iter_unpack("<f",block)), "BINDING_FINITE_F32")
        if slot >= 9:
            need(bias == bytes(rows*4), "GRAPH_READOUT_POSITIVE_ZERO_BIAS")
        count += rows*cols + (rows if slot < 9 else 0)
        slots.append({"slot":slot,"rows":rows,"cols":cols,"weight":weight,"bias":bias})
    need(offset == len(raw) and count == 39368, "COMPLETE_MODEL_BINDING")
    return {"header":raw[:316],"slots":slots,"model_f32_count":count}

def compare_bindings(left, right):
    a,b = parse_binding(left),parse_binding(right)
    diff = []
    for x,y in zip(a["slots"],b["slots"]):
        for name in ("weight","bias"):
            xs = struct.unpack("<%dI"%(len(x[name])//4),x[name])
            ys = struct.unpack("<%dI"%(len(y[name])//4),y[name])
            diff.extend((x["slot"],name,i,old,new)
                        for i,(old,new) in enumerate(zip(xs,ys)) if old != new)
    return {"exact_bytes_equal":left==right,"core_header_bits_equal":a["header"]==b["header"],
            "model_f32_count":39368,"extra_zero_bias_count":56,
            "config_and_memory_f64_count":36,"different_f32_count":len(diff),"differences":diff}

def validate_edit_request(raw):
    value = parse_json(raw)
    exact_keys(value, EDIT_FIELDS, {"ridge"})
    need(value["schema"]=="hepta.phone-stem.frozen-edit-request.v2", "ORIGINAL_EDIT_SCHEMA")
    need(value["original_sha256"]==HEAD[1], "ORIGINAL_PHONE_HEAD_SHA")
    budget = value["max_stored_update_norm"]
    need(type(budget) in (int,float) and math.isfinite(budget) and budget>0, "POSITIVE_FINITE_F32_L2_BUDGET")
    need(type(value["validation"]) is list and 1<=len(value["validation"])<=512, "HELDOUT_REQUIRED")
    for row in value["validation"]:
        exact_keys(row, VALIDATION_FIELDS)
    return value

def validate_head_delta(original,candidate,budget):
    need(type(candidate) is bytes and len(candidate)==7952, "CANDIDATE_HEAD_BYTES")
    old,new = struct.unpack("<1988f",original),struct.unpack("<1988f",candidate)
    need(all(math.isfinite(v) for v in new), "CANDIDATE_HEAD_FINITE")
    for i in range(1988):
        row,col = divmod(i,71)
        if row not in (21,22,23) or col in (68,69):
            need(original[i*4:i*4+4]==candidate[i*4:i*4+4], "PROTECTED_HEAD_BYTES_CHANGED")
    norm = math.hypot(*(b-a for a,b in zip(old,new)))
    need(math.isfinite(norm) and norm<=budget, "ACTUAL_STORED_F32_L2_BUDGET")
    need(original != candidate, "NO_STORED_WEIGHT_CHANGE")
    return norm

def validate_candidate_binding_delta(original,candidate):
    delta = compare_bindings(original,candidate)
    need(not delta["exact_bytes_equal"] and delta["core_header_bits_equal"] and
         delta["different_f32_count"]>0, "CHANGED_HEAD_MUST_INVALIDATE_OLD_BANK")
    for slot,kind,index,_,_ in delta["differences"]:
        row,col = divmod(index,71)
        need(slot==10 and kind=="weight" and row in (21,22,23) and col not in (68,69),
             "EDIT_CHANGED_FIXED_NATIVE_PARAMETERS")
    return delta

class Run:
    def __init__(self, output):
        output = Path(output).absolute()
        need(output.name not in ("",".",".."), "OWNED_OUTPUT_DIRECTORY")
        output.parent.resolve(strict=True)
        output.mkdir(mode=0o700, exist_ok=False)
        self.root = output.resolve(strict=True)
        self.work = self.root/"work"
        self.work.mkdir(mode=0o700)
        self.inputs = []
        self.record = {
            "schema":SCHEMA, "status":"RUNNING", "passed":False,
            "original_inputs_unchanged":None, "processes":[],
            "host_baseline_binding_pass":False, "host_editor_accepted":False,
            "host_candidate_prepared":False, "original_java_parser_executed":False,
            "original_editor_executed":False, "native_constants_exported":False,
            "native_graph_generator_status":"UNAVAILABLE_UNBOUND",
            "native_graph_build_status":"NOT_EXECUTED", "device_heldout_status":"NOT_EXECUTED",
            "runtime_generation_adopted":False, "deployment_rollback_executed":False,
            "phone_runtime_identity_claimed":False, "wsp_observation_created":False,
            "wsp_utility":None, "cell_proposal_created":False, "business_adoption_allowed":False,
            "phone_calls":0, "qnn_calls":0, "dense_calls":0,
            "training_or_heldout_ground_truth_proven":False,
            "unresolved_gates":list(UNRESOLVED_GATES),
        }
        create_file(self.root/"RUN-STARTED.json",json_bytes({
            "schema":SCHEMA,"status":"STARTED_NOT_QUALIFIED","pid":os.getpid(),
            "wall_time_ns":time.time_ns(),"complete_marker_required":True,
            "business_adoption_allowed":False,
        }))

    def snapshot(self, original, relative, pin):
        original = Path(original).absolute()
        raw = read_regular(original,pin[0])
        verify_pin(raw,pin,relative.replace("/","_"))
        target = self.work/"inputs"/relative
        create_file(target,raw)
        self.inputs.append({"path":str(original),"bytes":len(raw),"sha256":digest(raw)})
        return target,raw

    def frozen(self, original, relative, sha, limit):
        raw = read_frozen(original,sha,limit)
        return self.snapshot(original,relative,(len(raw),sha))

    def command(self,name,argv,timeout):
        stdout,stderr = self.work/(name+".stdout"),self.work/(name+".stderr")
        need(not stdout.exists() and not stderr.exists(), "NO_COMMAND_REPLAY")
        env = {"PATH":os.environ.get("PATH","/usr/bin:/bin"),"LANG":"C","LC_ALL":"C",
               "PYTHONDONTWRITEBYTECODE":"1","PYTHONHASHSEED":"0"}
        row = {"name":name,"argv":[str(v) for v in argv],"timeout_seconds":timeout,
               "started_monotonic_ns":time.monotonic_ns(),"returncode":None,
               "timeout":False,"replayed":False}
        self.record["processes"].append(row)
        with stdout.open("xb") as out,stderr.open("xb") as err:
            process = subprocess.Popen(row["argv"],cwd=self.work,env=env,
                                       stdout=out,stderr=err,start_new_session=True)
            row["pid"] = process.pid
            try:
                row["returncode"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row["timeout"] = True
                os.killpg(process.pid,signal.SIGKILL)
                row["returncode"] = process.wait(timeout=10)
                raise Refused("HOST_COMMAND_TIMEOUT_"+name)
            finally:
                row["ended_monotonic_ns"] = time.monotonic_ns()
        row["stdout"],row["stderr"] = identify(stdout),identify(stderr)
        return row["returncode"],stdout,stderr

    def finish(self,code):
        unchanged = True
        for source in self.inputs:
            try:
                unchanged &= identify(Path(source["path"])) == {
                    "bytes":source["bytes"],"sha256":source["sha256"]}
            except (OSError,Refused):
                unchanged = False
        self.record["original_inputs_unchanged"] = bool(unchanged)
        self.record["input_identities"] = self.inputs
        if not unchanged:
            self.record.update(status="REJECTED_INPUT_CHANGED",passed=False,
                               host_candidate_prepared=False,error="ORIGINAL_INPUT_CHANGED")
            code = 3
        self.record["exit_code"] = code
        result = json_bytes(self.record)
        create_file(self.root/"RESULT.json",result)
        if self.record["host_candidate_prepared"] and code==4:
            create_file(self.root/"COMPLETE.json",json_bytes({
                "schema":"hepta.phone-stem.host-candidate-completion.v1",
                "host_preparation_complete":True,"result_sha256":digest(result),
                "exit_code":4,"global_pass":False,"native_graph_build_complete":False,
                "promotion_allowed":False,"phone_calls":0,"business_adoption_allowed":False,
            }))
        return code

def toolchain(run,path,sha):
    _,raw = run.frozen(path,"toolchain.json",sha,65536)
    value = parse_json(raw)
    exact_keys(value,{"schema","tools","android_jar"})
    need(value["schema"]=="hepta.host-readout-toolchain.v1", "TOOLCHAIN_SCHEMA")
    exact_keys(value["tools"],{"python","java","javac","cc"})
    selected = {}
    for name,desc in value["tools"].items():
        exact_keys(desc,{"path","bytes","sha256"})
        need(type(desc["path"]) is str and Path(desc["path"]).is_absolute(), "ABSOLUTE_TOOL_PATH")
        need(type(desc["bytes"]) is int and 0<desc["bytes"]<=512*1024*1024, "BOUNDED_TOOL_BYTES")
        need(type(desc["sha256"]) is str and re.fullmatch("[0-9a-f]{64}",desc["sha256"]), "TOOL_SHA_FORMAT")
        source = Path(desc["path"]).resolve(strict=True)
        actual = read_regular(source,desc["bytes"])
        verify_pin(actual,(desc["bytes"],desc["sha256"]),"TOOL_"+name)
        need(os.access(source,os.X_OK), "EXECUTABLE_TOOL_REQUIRED")
        run.inputs.append({"path":str(source),"bytes":len(actual),"sha256":digest(actual)})
        selected[name] = str(source)
    need(Path(selected["python"])==Path(sys.executable).resolve(strict=True), "SAME_PINNED_PYTHON")
    sdk = value["android_jar"]
    exact_keys(sdk,{"path","bytes","sha256"})
    need(type(sdk["bytes"]) is int and 0<sdk["bytes"]<=256*1024*1024, "ANDROID_JAR_BOUND")
    need(type(sdk["sha256"]) is str and re.fullmatch("[0-9a-f]{64}",sdk["sha256"]), "SDK_SHA_FORMAT")
    jar,_ = run.snapshot(sdk["path"],"android.jar",(sdk["bytes"],sdk["sha256"]))
    with zipfile.ZipFile(jar) as archive:
        need({"android/opengl/EGL14.class","android/opengl/GLES31.class","android/os/Process.class"}
             <=set(archive.namelist()), "REAL_ANDROID_SDK_API_SURFACE_REQUIRED")
    selected["android_jar"] = str(jar)
    return selected

def capture(run,tools,classes,stem,head,sha,name):
    binary,meta = run.work/(name+".bindings.bin"),run.work/(name+".identity.json")
    cp = str(classes)+os.pathsep+tools["android_jar"]
    rc,_,_ = run.command(name,[tools["java"],"-cp",cp,JAVA_CLASS,stem,head,sha,binary,meta],45)
    need(rc==0, "ORIGINAL_JAVA_CAPTURE_FAILED")
    raw = read_regular(binary,BINDING_BYTES)
    parse_binding(raw)
    identity = parse_json(read_regular(meta,32768))
    need(identity["schema"]=="hepta.phone-stem.host-parser-capture.v1" and
         identity["identity_scope"]=="HOST_ONLY_CAPTURE_PROFILE_NOT_PHONE_RUNTIME" and
         identity["stem_sha256"]==STEM[1] and identity["phone_head_sha256"]==sha and
         identity["core_payload_sha256"]==CORE_SHA and
         identity["bindings_sha256"]==digest(raw) and identity["bindings_bytes"]==len(raw) and
         identity["dense_calls"]==0 and identity["inference_executed"] is False and
         identity["gpu_or_npu_executed"] is False and identity["capture_closed"] is True and
         identity["business_adoption_allowed"] is False, "ORIGINAL_CAPTURE_RECORD")
    run.record["original_java_parser_executed"] = True
    return raw,identity

def execute(run,args):
    _,apk_raw = run.snapshot(args.apk,"signed-original-026.apk",APK)
    stem_raw,original_raw = extract_assets(apk_raw)
    stem,head = run.work/"original-stem.bin",run.work/"original-head.f32le"
    create_file(stem,stem_raw)
    create_file(head,original_raw)
    request_path,request_raw = run.frozen(
        args.edit_request,"frozen-edit-request.json",args.edit_request_sha256,8*1024*1024)
    request = validate_edit_request(request_raw)
    tools = toolchain(run,args.toolchain,args.toolchain_sha256)
    sources = {}
    for name,pin in SOURCE_PINS.items():
        sources[name],_ = run.snapshot(Path(args.source_inputs)/name,name,pin)
    helper_root = Path(__file__).resolve().parents[1]/"source"
    helpers = {}
    for name,pin in HELPER_PINS.items():
        helpers[name],_ = run.snapshot(helper_root/name,"helpers/"+name,pin)
    run.record["self_source"] = identify(Path(__file__).resolve())
    run.record["asset_identity"] = {
        "signed_apk":{"bytes":APK[0],"sha256":APK[1]},
        "stem_entry":STEM_ENTRY,"stem_sha256":STEM[1],
        "phone_entry":HEAD_ENTRY,"phone_head_sha256":HEAD[1],
        "core_payload_sha256":CORE_SHA,"assets_reconstructed":False,
    }
    classes,empty_sources = run.work/"classes",run.work/"empty-sourcepath"
    classes.mkdir()
    empty_sources.mkdir()
    java_inputs = [sources[key] for key in SOURCE_PINS if key.startswith("java-original/")]
    rc,_,_ = run.command("compile-original-java",[
        tools["javac"],"-encoding","UTF-8","-proc:none","-g:none","-implicit:none",
        "-sourcepath",empty_sources,"-classpath",tools["android_jar"],"-d",classes,
        *java_inputs,helpers["HostReadoutIdentityCapture.java"]],90)
    need(rc==0, "UNCHANGED_ORIGINAL_JAVA_COMPILE_FAILED")
    native = run.work/"export-original-native"
    rc,_,_ = run.command("compile-original-native",[
        tools["cc"],"-std=c11","-O0","-fno-fast-math","-ffp-contract=off",
        "-Wall","-Wextra","-Werror","-I",sources["native-r4/lsq_model.h"].parent,
        helpers["export_original_native_bindings.c"],sources["native-r4/lsq_parameters.c"],
        "-o",native,"-lm"],90)
    need(rc==0, "ORIGINAL_NATIVE_CONSTANT_EXPORT_COMPILE_FAILED")
    rc,native_path,_ = run.command("export-original-native",[native],30)
    need(rc==0, "ORIGINAL_NATIVE_CONSTANT_EXPORT_FAILED")
    native_raw = read_regular(native_path,BINDING_BYTES)
    parse_binding(native_raw)
    run.record["native_constants_exported"] = True
    baseline_raw,baseline_identity = capture(run,tools,classes,stem,head,HEAD[1],"original-java")
    baseline_compare = compare_bindings(baseline_raw,native_raw)
    run.record["baseline_comparison"] = baseline_compare
    run.record["baseline_host_identity"] = baseline_identity
    need(baseline_compare["exact_bytes_equal"], "BASELINE_JAVA_NATIVE_BIT_MISMATCH")
    run.record["host_baseline_binding_pass"] = True
    rc,_,_ = run.command("check-pinned-numpy",[
        tools["python"],"-I","-c",
        "import numpy; print(numpy.__version__); assert numpy.__version__ == '2.4.1'"],30)
    need(rc==0, "PINNED_EDITOR_NUMPY_2_4_1_UNAVAILABLE")
    candidate,editor_report = run.work/"editor-candidate.f32le",run.work/"editor-report.json"
    rc,_,_ = run.command("original-editor-cli",[
        tools["python"],"-I",sources["editor-v2/tools/propose_edit.py"],
        "--request",request_path,"--request-sha256",args.edit_request_sha256,
        "--original",head,"--candidate",candidate,"--report",editor_report],120)
    run.record["original_editor_executed"] = True
    proposal = parse_json(read_regular(editor_report,16*1024*1024))
    run.record["editor_report"] = proposal
    need(proposal["schema"]=="hepta.phone-stem.frozen-edit-cli.v2" and
         proposal["request_sha256"]==args.edit_request_sha256 and
         proposal["original_sha256"]==HEAD[1] and
         proposal["original_written"] is False and
         proposal["business_adoption_allowed"] is False, "ORIGINAL_EDITOR_REPORT")
    need(read_regular(head,HEAD[0])==original_raw, "ORIGINAL_HEAD_CHANGED")
    if rc==2 and proposal["accepted"] is False:
        need(not candidate.exists() and proposal["candidate_written"] is False, "REJECTED_EDITOR_CANDIDATE")
        run.record.update(status="EDIT_REJECTED_ORIGINAL_PRESERVED",
                          original_head_preserved=True,rejection_code=proposal.get("rejection_code"))
        return 2
    need(rc==0 and proposal["accepted"] is True and proposal["candidate_written"] is True,
         "ORIGINAL_EDITOR_CLI_FAILED")
    candidate_raw = read_regular(candidate,HEAD[0])
    candidate_sha = digest(candidate_raw)
    need(candidate_sha==proposal["candidate_sha256"], "EDITOR_CANDIDATE_SHA")
    norm = validate_head_delta(original_raw,candidate_raw,request["max_stored_update_norm"])
    run.record.update(host_editor_accepted=True,stored_update_l2=norm,
                      max_stored_update_l2=request["max_stored_update_norm"])
    candidate_binding,candidate_identity = capture(
        run,tools,classes,stem,candidate,candidate_sha,"candidate-java")
    delta = validate_candidate_binding_delta(native_raw,candidate_binding)
    need(candidate_identity["host_core_id"]==baseline_identity["host_core_id"] and
         candidate_identity["host_runtime_profile"]==baseline_identity["host_runtime_profile"] and
         candidate_identity["host_phone_head_id"]!=baseline_identity["host_phone_head_id"] and
         candidate_identity["host_combined_model_id"]!=baseline_identity["host_combined_model_id"],
         "ORIGINAL_HOST_IDENTITY_TRANSITION")
    run.record["candidate_host_identity"] = candidate_identity
    run.record["candidate_vs_original_native"] = {k:v for k,v in delta.items() if k!="differences"}
    run.record["candidate_vs_original_native"]["first_20_differences"] = delta["differences"][:20]
    plan = {
        "schema":"hepta.phone-stem.native-rebinding-required.v1",
        "candidate_head_sha256":candidate_sha,
        "candidate_binding_sha256":digest(candidate_binding),
        "candidate_binding_bytes":len(candidate_binding),
        "original_native_parameters_sha256":SOURCE_PINS["native-r4/lsq_parameters.c"][1],
        "original_native_header_sha256":SOURCE_PINS["native-r4/lsq_model.h"][1],
        "original_native_binding_sha256":digest(native_raw),
        "original_phone_head_sha256":HEAD[1],"stem_sha256":STEM[1],
        "core_payload_sha256":CORE_SHA,"learned_or_stem_f32_count":39368,
        "additional_fixed_zero_bias_count":56,"state_f64_count":316,
        "same_original_native_bank_eligible":False,"new_runtime_generation_required":True,
        "new_native_parameter_binding_and_graphs_required":True,
        "phone_runtime_model_identity":None,
        "generator_source_or_invocation_available":False,"candidate_c_source_generated":False,
        "native_graphs_built":False,
        "generator_status":"MISSING_ORIGINAL_GENERATOR_NO_STUB_OR_GUESSED_REPLACEMENT",
        "wsp_utility":None,"wsp_observation_created":False,
        "training_and_heldout_labels_independently_proven":False,"device_heldout_pass":False,
        "atomic_adoption_implemented":False,"deployment_rollback_verified":False,
        "cold_start_continuation_verified":False,"business_adoption_allowed":False,
        "unresolved_gates":list(UNRESOLVED_GATES),
    }
    outputs = {
        "phone-readout.candidate.f32le":candidate_raw,
        "native-graph-rebuild-input.bindings.bin":candidate_binding,
        "ORIGINAL-JAVA-HOST-IDENTITY.json":json_bytes(baseline_identity),
        "CANDIDATE-JAVA-HOST-IDENTITY.json":json_bytes(candidate_identity),
        "REBINDING-REQUIRED.json":json_bytes(plan),
        "ORIGINAL-EDITOR-REPORT.json":json_bytes(proposal),
    }
    artifacts = {}
    for name,data in outputs.items():
        create_file(run.root/name,data)
        artifacts[name] = {"bytes":len(data),"sha256":digest(data)}
    run.record.update(status="HOST_CANDIDATE_PREPARED_NATIVE_GENERATOR_BLOCKED",
                      host_candidate_prepared=True,original_head_preserved=True,
                      old_native_bank_eligible=False,artifacts=artifacts)
    # A blocked exit, not an adoption receipt or a claim that all gates passed.
    return 4

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("apk","source-inputs","edit-request","toolchain","out-dir"):
        parser.add_argument("--"+field,type=Path,required=True)
    for field in ("edit-request-sha256","toolchain-sha256"):
        parser.add_argument("--"+field,required=True)
    args = parser.parse_args(argv)
    run = None
    try:
        run = Run(args.out_dir)
        code = execute(run,args)
    except (Refused,OSError,ValueError,KeyError,TypeError,OverflowError,
            zipfile.BadZipFile,subprocess.SubprocessError) as exc:
        if run is None:
            print(json.dumps({"status":"OUTPUT_SESSION_NOT_INITIALIZED","error_type":type(exc).__name__,
                              "business_adoption_allowed":False}),file=sys.stderr)
            return 3
        run.record.update(status="REFUSED_OR_INCOMPLETE",error_type=type(exc).__name__,
                          error=str(exc),host_candidate_prepared=False)
        code = 3
    try:
        code = run.finish(code)
    except (OSError,Refused,ValueError,TypeError) as exc:
        print(json.dumps({"status":"FINAL_RECORD_INCOMPLETE","error_type":type(exc).__name__,
                          "promotion_allowed":False}),file=sys.stderr)
        return 3
    print(json.dumps({"status":run.record["status"],"exit_code":code,
                      "host_candidate_prepared":run.record["host_candidate_prepared"],
                      "business_adoption_allowed":False,"phone_calls":0}))
    return code

if __name__ == "__main__":
    raise SystemExit(main())
