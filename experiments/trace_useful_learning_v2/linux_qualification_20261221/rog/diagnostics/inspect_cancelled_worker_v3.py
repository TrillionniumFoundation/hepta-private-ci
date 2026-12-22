import collections
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-rog-v1")
SOURCE = BASE / "source"
EXPECTED_TREE = "ee850c3f8d29da5bac7260d9399b173acfb3f6f8"
EXPECTED_CODEX = "0040786aab89b22d17cdd5331437fe5abdd838ad"
EXPECTED_MANIFEST = "c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3"
EXPECTED_ARCHIVE = "48df64144d0e5d1796778794c5f2c672e536cb67df48d93228eea3ca3b76bdc7"

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def run(argv, cwd=None, env=None, limit=20000):
    result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=45)
    return {"argv": argv, "exit_code": result.returncode, "stdout": result.stdout[:limit], "stderr": result.stderr[:limit]}

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def git_tree(entries):
    root = {}
    for entry in entries:
        cursor = root
        parts = entry["path"].split("/")
        for part in parts[:-1]:
            cursor = cursor.setdefault(part, {})
        if parts[-1] in cursor:
            raise RuntimeError("duplicate tree path " + entry["path"])
        cursor[parts[-1]] = (entry["mode"], entry["git_blob_sha1"])
    def render(node):
        data = bytearray()
        for name in sorted(node, key=lambda n: (n + "/" if isinstance(node[n], dict) else n).encode()):
            item = node[name]
            if isinstance(item, dict):
                mode, oid = "40000", render(item)
            else:
                mode, oid = item
            data.extend(mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(oid))
        return hashlib.sha1(b"tree " + str(len(data)).encode() + b"\0" + data).hexdigest()
    return render(root), render(root["codex-rs"])

def verify_source(manifest):
    actual = []
    expected_paths = {entry["path"] for entry in manifest["entries"]}
    actual_paths = set()
    for directory, dirs, files in os.walk(SOURCE, followlinks=False):
        for name in list(dirs):
            p = Path(directory) / name
            if p.is_symlink():
                actual_paths.add(p.relative_to(SOURCE).as_posix())
                dirs.remove(name)
        for name in files:
            actual_paths.add((Path(directory) / name).relative_to(SOURCE).as_posix())
    allowed_generated = {"codex-rs/target/nextest/local/junit.xml"}
    if expected_paths-actual_paths or actual_paths-expected_paths-allowed_generated:
        raise RuntimeError("source path set mismatch beyond observed JUnit " + repr({"missing": sorted(expected_paths-actual_paths), "extra": sorted(actual_paths-expected_paths)}))
    for e in manifest["entries"]:
        p = SOURCE / e["path"]
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode):
            data = os.readlink(p).encode()
            mode = "120000"
        elif stat.S_ISREG(st.st_mode):
            data = p.read_bytes()
            mode = "100755" if st.st_mode & stat.S_IXUSR else "100644"
        else:
            raise RuntimeError("unsupported source file type " + e["path"])
        row = {"path": e["path"], "type": "blob", "mode": mode, "bytes": len(data),
               "sha256": hashlib.sha256(data).hexdigest(), "git_blob_sha1": blob(data)}
        if row != e:
            raise RuntimeError("source entry mismatch " + repr({"expected": e, "actual": row}))
        actual.append(row)
    tree, codex = git_tree(actual)
    if tree != EXPECTED_TREE or codex != EXPECTED_CODEX:
        raise RuntimeError("reconstructed tree mismatch")
    return {"verified_entries": len(actual), "actual_tree": tree, "actual_codex_tree": codex, "path_type_mode_blob_sha256_all_equal": True}


import re
import sys
import xml.etree.ElementTree as ET
JOB="1a29be4cebb-d253-7a46"
OUT=BASE/"diagnostics/cancelled-v3"
OUT.mkdir()
started_inspection=time.time()
def write_json(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x") as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write("\n")
def snapshot(src,rel):
    target=OUT/rel;target.parent.mkdir(parents=True,exist_ok=True)
    before=digest(src)
    with src.open("rb") as a,target.open("xb") as b:shutil.copyfileobj(a,b)
    if digest(target)!=before or digest(src)!=before:raise RuntimeError("moving diagnostic input: "+str(src))
    return {"path":str(src),"snapshot":str(target),"bytes":target.stat().st_size,"sha256":before}
root=Path.home()/".local/state/hepta-runtime-mac-worker/jobs"/JOB
records={};record_files=[]
for name in ["request.json","launch.json","owner-intent.json","started.json","child.json",
             "cancel-request.json","exit.json","exit.witness.json","stdout.log","stderr.log"]:
    p=root/name
    if p.is_file():
        record_files.append(snapshot(p,"job_records/"+name))
        if name.endswith(".json"):records[name]=json.loads(p.read_text())
request=records["request.json"];terminal=records["exit.json"];begin=records["started.json"]
assert terminal["job_id"]==JOB and terminal["cancelled"] and terminal["exit_code"]==-15
assert terminal["launch_nonce"]==begin["launch_nonce"]==request["launch_nonce"]
assert digest(root/"exit.json")==records["exit.witness.json"]["exit_sha256"]
unit=request["unit"]
service=[]
for tag,argv in [
("unit_journal",["/usr/bin/journalctl","--user","-u",unit,"--no-pager","-o","json"]),
("unit_state",["/usr/bin/systemctl","--user","show",unit,
"--property=LoadState,ActiveState,SubState,Result,ExecMainCode,ExecMainStatus,ExecMainPID,ControlGroup,CPUUsageNSec,MemoryPeak,MemoryMax,TasksCurrent"])]:
    result=run(argv,limit=2000000)
    with (OUT/(tag+".stdout")).open("x") as f:f.write(result["stdout"])
    with (OUT/(tag+".stderr")).open("x") as f:f.write(result["stderr"])
    service.append(result)
write_json(OUT/"SERVICE_RECORDS.json",service)
journal=[]
for line in service[0]["stdout"].splitlines():
    try:
        row=json.loads(line)
        journal.append({k:row[k] for k in ["__REALTIME_TIMESTAMP","MESSAGE","CPU_USAGE_NSEC","MEMORY_PEAK","MEMORY_SWAP_PEAK","USER_UNIT","UNIT","RESULT"] if k in row})
    except json.JSONDecodeError:pass

manifest=BASE/"input/combined-source-manifest.json"
assert digest(manifest)==EXPECTED_MANIFEST
source_check=verify_source(json.loads(manifest.read_text()))
source_check["cargo_lock_sha256"]=digest(SOURCE/"codex-rs/Cargo.lock")
source_check["tracked_manifest_entries_all_equal"]=True
source_check["known_generated_extra_path"]="codex-rs/target/nextest/local/junit.xml"
source_check["full_filesystem_identical_to_export"]=False
source_check["scope"]="Every original manifest entry/type/Git-mode/blob/SHA256 and reconstructed Git tree is unchanged. One exact generated JUnit file is recorded separately; it is not silently omitted or deleted."
source_check["unchanged_lock"]=source_check["cargo_lock_sha256"]=="6e5743bd09843892112cbf1f9286e92f760f05207eeff1536802f88717c4599c"
write_json(OUT/"SOURCE_POST_CANCEL_VERIFICATION.json",source_check)
cli=BASE/"tools/bin/codex"
cli_check={"path":str(cli),"exists":cli.is_file(),"origin_host":"desktop","origin_job":"1a29b89855f-d253-73d2","rog_build_claim":False}
if cli.is_file():
    cli_check.update({"bytes":cli.stat().st_size,"sha256":digest(cli)})
    cli_check["matches_original"]=cli_check["sha256"]=="eea066652ac0eafea2e681a1728ffcd7750ab3f1bfd9dd46477f85bfd192c97a"
write_json(OUT/"CLI_POST_CANCEL_VERIFICATION.json",cli_check)

target=BASE/"target-linux-rust196"
presence={}
for rel in ["debug","debug/deps","debug/.fingerprint","nextest/local/junit.xml"]:
    p=target/rel
    presence[rel]={"exists":p.exists(),"is_directory":p.is_dir(),
                   "entries":sorted(x.name for x in p.iterdir()) if p.is_dir() and rel in ["debug"] else None}
marker=target/"GENERATED_BUILD_RETIRED_795c.json"
marker_info=None
if marker.is_file():
    marker_info=snapshot(marker,"GENERATED_BUILD_RETIRED_795c.json")
    marker_info["record"]=json.loads(marker.read_text())
metadata=Path("/tmp/hrg-d01ae8c518bc-v1/hepta-nextest-_3jm3bzh/metadata.json")
metadata_info=None
if metadata.is_file():
    metadata_info=snapshot(metadata,"original-nextest-metadata.json")
    m=json.loads(metadata.read_text())
    metadata_info.update({k:m.get(k) for k in ["target_directory","build_directory","workspace_root"]})

junit_path=SOURCE/"codex-rs/target/nextest/local/junit.xml"
junit_info=None
junit_cases=[]
if junit_path.is_file():
    junit_info=snapshot(junit_path,"actual-nextest-junit.xml")
    xml=ET.parse(junit_path)
    for e in xml.iter("testcase"):
        junit_cases.append({"name":e.attrib.get("name"),"classname":e.attrib.get("classname"),
            "attributes":e.attrib,"child_tags":[c.tag for c in e],
            "failure":e.find("failure") is not None,"error":e.find("error") is not None,
            "skipped":e.find("skipped") is not None,
            "failure_or_error_records":[{"tag":c.tag,"attributes":c.attrib,"text":c.text} for c in e if c.tag in ["failure","error","flakyFailure","rerunFailure","flakyError","rerunError"]]})
    write_json(OUT/"ACTUAL_JUNIT_CASES.json",{"artifact":junit_info,"cases":junit_cases})
log=BASE/"logs/worker-linux-attempt1.log"
log_info=snapshot(log,"worker-linux-attempt1.log")
text=log.read_text(errors="replace")
plain=re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]","",text)
passes=[];starts=[];terms=[];signal_lines=[];provider=[]
for n,line in enumerate(plain.splitlines(),1):
    p=re.match(r"^\s*PASS\s+\[[^\]]+\]\s+\(\s*(\d+)/(\d+)\)\s+(\S+)\s+(\S+)\s*$",line)
    if p:passes.append({"name":p[4],"package":p[3],"ordinal":int(p[1]),"selected_total":int(p[2]),"log_line":n,"raw":line})
    s=re.match(r"^\s*START\s+\[[^\]]+\]\s+\(\s*(\d+)/(\d+)\)\s+(\S+)\s+(\S+)\s*$",line)
    if s:starts.append({"name":s[4],"ordinal":int(s[1]),"log_line":n,"raw":line})
    t=re.match(r"^\s*(?:TRY\s+(\d+)\s+)?TERM\s+\[[^\]]+\]\s+\([^)]*\)\s+(\S+)\s+(\S+)\s*$",line)
    if t:terms.append({"name":t[3],"package":t[2],"try":t[1],"log_line":n,"raw":line})
    if re.search(r"TRY |FAIL|TIMEOUT|Cancelling due to signal|Summary \[|not run due to signal|terminated on line",line):
        signal_lines.append({"line":n,"text":line})
    if line.startswith("HEPTA_SEQUENCE_PROVIDER_EVIDENCE "):
        provider.append(json.loads(line.split(" ",1)[1]))

src=SOURCE/"codex-rs/hepta-infer-worker-host/src"
common="sequence_reader_provider_v1::tests::host_tests::"
mapping=[
("sequence_reader_provider_host_tests.rs",common,"5099b840f5ac19faa5de747701bd0e18d96112663e9d54eb3dde117662106e66"),
("sequence_reader_provider_integration_tests.rs",common+"integration::","1c18c6f689497c09bee273eb7f22788f1bc001d413d7562d0ddd1cd387802993"),
("sequence_reader_host_v2_tests.rs",common+"integration::async_host::","d8b4831896bb0b40aae667cb7a3a4bc346c17f198aa74b5ac5084ccd2806c6b1"),
("cell_sequence_bridge_tests.rs",common+"integration::async_host::cell_bridge::","3277d7f58aae29ec6760b6aeb043167c354945c3738ad47473b4b914207117ec"),
("cell_sequence_bridge_behavior_tests.rs",common+"integration::async_host::cell_bridge::behavior::","d0f3fc171535924796940a4925519af989451d96afd03360f6f52007e12b71a1")]
declarations=[];source_files=[]
for name,mod,expected_sha in mapping:
    p=src/name;raw=p.read_text()
    assert digest(p)==expected_sha
    assert "#[ignore" not in raw and "#[cfg(" not in raw
    source_files.append({"path":str(p.relative_to(SOURCE)),"sha256":expected_sha})
    for match in re.finditer(r"#\[(?:tokio::)?test\]\s*(?:async\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)",raw):
        declarations.append({"name":mod+match[1],"source_file":str(p.relative_to(SOURCE)),
                             "source_line":raw[:match.start()].count("\n")+1,"basis":"fixed Linux module declaration; no inner cfg/ignore"})
edges=[
("sequence_reader_provider_v1_tests.rs","sequence_reader_provider_host_tests.rs","host_tests"),
("sequence_reader_provider_host_tests.rs","sequence_reader_provider_integration_tests.rs","integration"),
("sequence_reader_provider_integration_tests.rs","sequence_reader_host_v2_tests.rs","async_host"),
("sequence_reader_host_v2_tests.rs","cell_sequence_bridge_tests.rs","cell_bridge"),
("cell_sequence_bridge_tests.rs","cell_sequence_bridge_behavior_tests.rs","behavior")]
edge_checks=[]
for filename,child,name in edges:
    raw=(src/filename).read_text()
    ok=re.search(r'#\[path\s*=\s*"'+re.escape(child)+r'"\]\s*mod\s+'+re.escape(name)+r'\s*;',raw) is not None
    edge_checks.append({"file":filename,"child":child,"module":name,"matches":ok})
guard=(src/"sequence_reader_provider_v1_tests.rs").read_text()
assert '#[cfg(target_os = "linux")]' in guard
assert digest(src/"sequence_reader_provider_v1_tests.rs")=="0e64abe93b3693d9a7d0dcbe9f8740c70a44ae5550baafb98f914bc97e042314"
pass_map={r["name"]:r for r in passes};start_map={r["name"]:r for r in starts};term_map={r["name"]:r for r in terms}
declaration_map={r["name"]:r for r in declarations}
selected=sorted(set(pass_map)|set(declaration_map))
rows=[]
for name in selected:
    if name in pass_map:
        status="PASS_OBSERVED";basis="actual Nextest PASS line";observed=pass_map[name]
    elif name in term_map:
        status="TERM_OBSERVED";basis="actual Nextest START/TRY 1 TERM; not PASS";observed=term_map[name]
    else:
        status="NOT_STARTED_SOURCE_RECONSTRUCTED";basis="fixed-source Linux declaration + unchanged regex selector, absent from START/PASS; not an observed runner listing";observed=None
    rows.append({"name":name,"status":status,"basis":basis,"observed":observed,"declaration":declaration_map.get(name)})
checks={"actual_pass_count_is_49":len(pass_map)==49,"actual_start_count_is_50":len(start_map)==50,
"one_terminated_test":len(term_map)==1,"source_host_declarations_are_17":len(declarations)==17,
"observed_non_host_passes_are_40":sum(not n.startswith(common) for n in pass_map)==40,
"reconstructed_selected_count_is_57":len(selected)==57,"all_started_within_selection":set(start_map)<=set(selected),
"all_declarations_match_selector":all(re.search(r"(neuron_microbatch|sequence_reader|final_use)",n) for n in declaration_map),
"all_module_edges_verified":all(e["matches"] for e in edge_checks)}
checks["actual_junit_49_names_equal_pass_lines"] = len(junit_cases)==49 and {c["name"] for c in junit_cases}==set(pass_map)
checks["actual_junit_all_pass"] = not any(c["failure"] or c["error"] or c["skipped"] or c["failure_or_error_records"] for c in junit_cases)
checks["actual_pass_ordinals_1_through_49"] = sorted(p["ordinal"] for p in passes)==list(range(1,50))
checks["actual_start_ordinals_1_through_50"] = sorted(p["ordinal"] for p in starts)==list(range(1,51))
assert all(checks.values()), checks
selection={"schema":"interrupted_worker_selection_57_v3","selection_expression":"test(/(neuron_microbatch|sequence_reader|final_use)/)",
"package":"codex-hepta-infer-worker-host","binary_kind":"lib","source_manifest_sha256":EXPECTED_MANIFEST,
"actual_nextest_starting_line":next((line for line in plain.splitlines() if "Starting 57 tests" in line),None),
"actual_nextest_summary_line":next((line for line in plain.splitlines() if "Summary [" in line),None),
"runner_full_list_available":False,"actual_junit":junit_info,"junit_cases":junit_cases,"compiled_target_retired_before_list_capture":True,
"basis":"49 observed PASS plus 17 statically verified Linux module tests, including nine already observed PASS, reconstruct exactly 57 selected names. The observed terminated test is separate; seven names are static unstarted declarations, not newly executed/listed binaries.",
"checks":checks,"rows":rows,"source_files":source_files,"module_edges":edge_checks,
"observed_starts":starts,"observed_terms":terms,"signal_and_retry_lines":signal_lines}
write_json(OUT/"SELECTION_57.json",selection)
with (OUT/"SELECTION_57.tsv").open("x") as f:
    f.write("status\ttest_name\tbasis\n")
    for row in rows:f.write(row["status"]+"\t"+row["name"]+"\t"+row["basis"]+"\n")
required=[
"actual_executable_selection_is_stable_and_source_fingerprint_is_not_an_executable_claim",
"actual_loaded_artifact_and_executable_run_numerical_reader_and_recover_both_wals",
"actual_host_executes_once_and_cold_readback_has_no_issuer_or_wal_write",
"real_cell_inputs_change_numeric_output_and_commit_original_bound_receipts"]
required_results=[{"test":n,"pass_observed":any(x.endswith("::"+n) for x in pass_map),
"terminated_observed":any(x.endswith("::"+n) for x in term_map)} for n in required]
identity_probes=[]
for role,pid in [("supervisor",begin.get("supervisor_pid")),("child",records.get("child.json",{}).get("pid"))]:
    if isinstance(pid,int):
        identity_probes.append({"role":role,"pid":pid,"proc_entry_exists_now":Path("/proc/"+str(pid)).exists(),
                                "scope":"existence only; PID reuse is not ruled out if present"})
result={"schema":"rog_cancelled_readonly_diagnostic_v3","job_id":JOB,
"terminal":terminal,"request_budget_seconds":request["timeout_seconds"],
"supervisor_start_unix_ms":begin["at_unix_ms"],"supervisor_wall_seconds":(terminal["at_unix_ms"]-begin["at_unix_ms"])/1000,
"cancel_request":records.get("cancel-request.json"),"source_verification":source_check,"cli":cli_check,
"worker_log":log_info,"junit_in_declared_target_exists_now":presence["nextest/local/junit.xml"]["exists"],"actual_junit":junit_info,"actual_junit_case_count":len(junit_cases),
"final_wrapper_receipt_exists":(BASE/"logs/worker-linux-attempt1.json").exists(),
"selected_count":len(rows),"pass_observed":len(pass_map),"term_observed":len(term_map),
"not_started_source_reconstructed":sum(r["status"]=="NOT_STARTED_SOURCE_RECONSTRUCTED" for r in rows),
"overall_linux_qualification_pass":False,"required_success_tests":required_results,
"provider_numerical_facts":provider,"source_runtime_image_note":"Executable digest is the actual Linux worker unit-test image. The separate real Codex CLI has its own desktop build identity; neither is a 9A/9B CLI.",
"async_host_marker_present":"HEPTA_ASYNC_HOST_EVIDENCE acquired=1 executed=1 recovered=1 cold_socket_contacts=0" in plain,
"real_cell_input_marker_present":"HEPTA_CELL_ASYNC_INPUT" in plain,
"native_route_started":False,"agentd_restore_circuit_started":False,"overlay_9ab_started":False,
"cargo_finished_profile_lines":[line for line in plain.splitlines() if "Finished" in line and "profile" in line],
"summary_lines":[line for line in plain.splitlines() if "Summary [" in line or "not run due to signal" in line],
"journal_job_records":journal,"target_presence":presence,"retirement_marker":marker_info,
"original_metadata":metadata_info,"original_pid_existence":identity_probes,
"inspection_wall_seconds":time.time()-started_inspection,
"diagnostic_scope":"Read-only original-job/source/log/retirement inspection; only new evidence files written. No Rust build, test execution, binary --list, cache restoration or new validation attempt.",
"cancellation_attribution":"Explicit cancel request, cancelled -15, and temporally adjacent marker/cleanup ledger are preserved. The marker/ledger assert cleanup context; no authenticated initiator or explicit cancelling-action call is established by these files alone."}
write_json(OUT/"CANCELLATION_DIAGNOSTIC_V3.json",result)
print(json.dumps({"output":str(OUT/"CANCELLATION_DIAGNOSTIC_V3.json"),
"bytes":(OUT/"CANCELLATION_DIAGNOSTIC_V3.json").stat().st_size,
"sha256":digest(OUT/"CANCELLATION_DIAGNOSTIC_V3.json"),
"source":source_check,"cli":cli_check,"actual_junit":junit_info,"junit_case_count":len(junit_cases),"junit_nonpass_cases":[c for c in junit_cases if c["failure"] or c["error"] or c["skipped"]],
"selection_checks":checks,"pass":len(pass_map),"term":len(term_map),
"unstarted":sum(r["status"]=="NOT_STARTED_SOURCE_RECONSTRUCTED" for r in rows),
"uncompleted":[r["name"] for r in rows if r["status"]!="PASS_OBSERVED"],
"required_success_tests":required_results,"journal":journal,
"supervisor_wall_seconds":result["supervisor_wall_seconds"],
"retirement_marker":marker_info,"inspection_wall_seconds":result["inspection_wall_seconds"]},ensure_ascii=False,indent=2),flush=True)
