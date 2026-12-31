"""Qualify the exact observer patch in owned fixtures; never observe or mutate a live job."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import shutil
import stat
import tarfile
import zipfile
import subprocess
import sys
import time

BASE = Path.home() / "work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
RUNTIME_REF = "ee6104c5008e589a57405c9857360b9ac10e8391"
EXPECTED_TESTS = ["mcp::runtime::jobs::inventory_source::record_observe::tests::absent_root_jobs_or_record_never_creates_a_path","mcp::runtime::jobs::inventory_source::record_observe::tests::complete_private_schema_and_digest_format_are_validated","mcp::runtime::jobs::inventory_source::record_observe::tests::empty_oversized_directory_and_fifo_records_refuse_before_data_read","mcp::runtime::jobs::inventory_source::record_observe::tests::exact_original_digest_and_bytes_are_read_without_secret_projection","mcp::runtime::jobs::inventory_source::record_observe::tests::full_second_read_refuses_a_previously_dirty_shared_mapping_change","mcp::runtime::jobs::inventory_source::record_observe::tests::installed_owner_and_registry_gate_are_required_without_remote_execution","mcp::runtime::jobs::inventory_source::record_observe::tests::invalid_id_and_host_are_rejected_before_directory_open","mcp::runtime::jobs::inventory_source::record_observe::tests::legacy_absence_does_not_invent_digest_or_launch_ack","mcp::runtime::jobs::inventory_source::record_observe::tests::mutation_after_projection_never_returns_prepared_public_fields","mcp::runtime::jobs::inventory_source::record_observe::tests::named_record_replacement_after_read_is_refused","mcp::runtime::jobs::inventory_source::record_observe::tests::original_host_id_target_directory_and_mode_bindings_are_preserved","mcp::runtime::jobs::inventory_source::record_observe::tests::ownership_and_private_directory_and_file_modes_are_enforced","mcp::runtime::jobs::inventory_source::record_observe::tests::root_and_jobs_directory_replacement_are_refused","mcp::runtime::jobs::inventory_source::record_observe::tests::stored_launch_words_never_become_terminal_process_evidence","mcp::runtime::jobs::inventory_source::record_observe::tests::symlink_and_hardlink_receipts_are_refused","mcp::runtime::jobs::inventory_source::record_observe::tests::unrelated_oversized_and_corrupt_registry_members_are_not_scanned","mcp::server::server_tests::process_record_observe::observer_is_hidden_and_refused_without_runtime_configuration","mcp::server::server_tests::process_record_observe::selected_record_roundtrip_works_with_remote_execution_disabled"]
FILTER = " | ".join("test(="+name+")" for name in EXPECTED_TESTS)
DURATION = 1800
RAW6_SHA = "eaf45dd8dc21f0277a4a38c2da1924c83618e25c95926003e2767ad4a808eb9e"
NEXTEST_SHA = "38fd6275e111b200bbbed1bd2ae91cbb0d7edd28504879875cff2b3d96f3f311"
ARCHIVE = BASE / "nextest_0137_transfer_v1.tar.gz"
HEXFIX_SHA = "f57f998250057165149fcca454aebdb9313563244d48f498ec0f67958244ba7d"
FORMAT_CHECK_SHA = "a8ed1fc97dcca7a3dd2499835a2ce867df9b1081b8f2049834f4016a559280d8"

def blob(raw):
 return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def identity(path):
 raw=path.read_bytes()
 return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob=blob(raw))

def main():
 if len(sys.argv)!=2 or re.fullmatch("[0-9a-f]{64}",sys.argv[1]) is None:
  raise ValueError("Exact recovered RAW6_PREPARATION SHA256 is required")
 expected_receipt=sys.argv[1]
 if expected_receipt!=RAW6_SHA:raise ValueError("Only the frozen RAW6 receipt is eligible")
 receipt_raw=(BASE/"RAW6_PREPARATION.json").read_bytes()
 if hashlib.sha256(receipt_raw).hexdigest()!=expected_receipt:
  raise ValueError("Actual preparation receipt differs")
 prep=json.loads(receipt_raw)
 if prep["accepted"] is not False or prep["runtime_ref"]!=RUNTIME_REF or len(prep["files"])!=919:
  raise ValueError("Fixed source preparation identity")
 if len(prep["failures"])!=1 or prep["failures"][0]["type"]!="TimeoutError":
  raise ValueError("Original preparation failure must remain explicit")
 if any(row.get("returncode")!=0 or row.get("reaped") is not True for row in prep["steps"]):
  raise ValueError("Original source commands must have completed")
 if [row["name"] for row in prep["steps"]][-2:]!=["format","format_check"]:
  raise ValueError("Original formatting gates")
 revision_path=BASE/"HEXFIX_REVISION.json"
 revision_raw=revision_path.read_bytes()
 if hashlib.sha256(revision_raw).hexdigest()!=HEXFIX_SHA:
  raise ValueError("Frozen hex-format revision identity")
 revision=json.loads(revision_raw)
 if (revision["runtime_ref"]!=RUNTIME_REF or revision["source_preparation_sha256"]!=RAW6_SHA
     or set(revision["changes"])!={"src/mcp/runtime/jobs_record_observe.rs","src/mcp/runtime/jobs_record_observe_tests.rs"}):
  raise ValueError("Exact two-file compatibility revision")
 expected_formatted=dict(prep["formatted"])
 for path,change in revision["changes"].items():
  if expected_formatted[path]!=change["before"]:raise ValueError("Hex revision prior source differs")
  expected_formatted[path]=change["after"]
 repo=BASE/"raw7_hexfix_snapshot"
 output=BASE/"qualification_hexfix_v1";output.mkdir(exist_ok=False)
 logs=output/"logs";logs.mkdir()
 fixture=output/"fixtures";fixture.mkdir()
 binary_dir=output/"tool_bin";binary_dir.mkdir()
 os.umask(0o022)
 began=time.monotonic();deadline=began+DURATION
 record=dict(schema="hepta.hcsn.observer.isolated-qualification.v1",accepted=False,
  preparation_sha256=expected_receipt,preparation_accepted=False,
  source_revision_sha256=HEXFIX_SHA,prior_failed_qualification_job="1a2cd5e16a9-13a23-54be",
  standard_format_checks=[],
  source_preparation_failure_preserved=prep["failures"],runtime_ref=RUNTIME_REF,
  phases=[],failures=[],test_runs=[],live_controller_reads=0,
  remote_fixture_calls=0,original_hia_replays=0,deployments=0,
  limits=dict(total_seconds=DURATION,outer_seconds=1860,
   single_cpu=True,aggregate_cgroup_memory_max_bytes=4294967296,
   parent_rlimit_as_soft_bytes=268435456,parent_rlimit_as_hard_bytes=4026531840,
   command_rlimit_as_bytes=4026531840,
   individual_command_seconds=900,source_test_functions_per_configuration=18,
   minimum_initial_disk_free_bytes=6442450944,archive_max_bytes=33554432))
 def save():
  tmp=output/"QUALIFICATION.tmp"
  tmp.write_text(json.dumps(record,indent=2)+"\n")
  os.replace(tmp,output/"QUALIFICATION.json")
 def source_identity():
  expected_paths={row["path"] for row in prep["files"]}|set(expected_formatted)
  if len(expected_paths)!=922:raise ValueError("Frozen source membership count")
  if repo.is_symlink() or not repo.is_dir():raise ValueError("Source root must be a real directory")
  actual_paths=set()
  pending=[repo]
  while pending:
   directory=pending.pop()
   with os.scandir(directory) as entries:
    for entry in entries:
     path=Path(entry.path);mode=entry.stat(follow_symlinks=False).st_mode
     if stat.S_ISLNK(mode):raise ValueError("Source symlink is forbidden: "+str(path.relative_to(repo)))
     if stat.S_ISDIR(mode):pending.append(path)
     elif stat.S_ISREG(mode):actual_paths.add(path.relative_to(repo).as_posix())
     else:raise ValueError("Nonregular source entry: "+str(path.relative_to(repo)))
  if actual_paths!=expected_paths:
   raise ValueError("Exact source set differs: "+json.dumps(dict(extra=sorted(actual_paths-expected_paths),missing=sorted(expected_paths-actual_paths))))
  observed={}
  for row in prep["files"]:
   path=row["path"]
   expected=expected_formatted.get(path)
   actual=identity(repo/path)
   if expected is not None:
    if actual!=expected: raise ValueError("Changed formatted source: "+path)
   elif actual["git_blob"]!=row["git_blob"]:
    raise ValueError("Changed original source: "+path)
   observed[path]=actual
  for path,expected in expected_formatted.items():
   actual=identity(repo/path)
   if actual!=expected: raise ValueError("Changed added source: "+path)
   observed[path]=actual
  return dict(files=len(observed),sha256=hashlib.sha256(
   json.dumps(observed,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
   patch_sources=expected_formatted)
 def stop(signum,frame):
  raise TimeoutError("Qualification supervisor signal "+str(signum))
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 signal.signal(signal.SIGALRM,stop);signal.setitimer(signal.ITIMER_REAL,DURATION)
 env=dict(os.environ)
 record["removed_cargo_profile_override_names"]=sorted(name for name in env if name.startswith("CARGO_PROFILE_"))
 for name in record["removed_cargo_profile_override_names"]:env.pop(name,None)
 for name in ("RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS"):
  env.pop(name,None)
 env.update(PATH=str(binary_dir)+os.pathsep+str(Path.home()/".cargo/bin")+os.pathsep+env.get("PATH",""),
  CARGO_BUILD_JOBS="1",CARGO_TARGET_DIR=str(output/"target"),CARGO_TERM_COLOR="never",
  HEPTA_HIA_BUILD_CONTRACT_PROFILE="default",TMPDIR=str(fixture),
  CARGO_PROFILE_DEV_DEBUG="0",CARGO_PROFILE_TEST_DEBUG="0",
  RUST_BACKTRACE="0",NEXTEST_HIDE_PROGRESS_BAR="1",GIT_TERMINAL_PROMPT="0")
 cargo=str(Path.home()/".cargo/bin/cargo")
 def child_setup(handshake_fd,parent_pid):
  libc=ctypes.CDLL(None,use_errno=True)
  resource.setrlimit(resource.RLIMIT_AS,(4026531840,4026531840))
  resource.setrlimit(resource.RLIMIT_CPU,(1800,1805))
  if os.getppid()!=parent_pid or libc.prctl(1,signal.SIGKILL,0,0,0)!=0:
   raise RuntimeError("Parent-death signal setup")
  value=ctypes.c_int()
  if libc.prctl(2,ctypes.byref(value),0,0,0)!=0 or value.value!=signal.SIGKILL or os.getppid()!=parent_pid:
   raise RuntimeError("Parent-death signal readback/parent identity")
  message=json.dumps(dict(pid=os.getpid(),ppid=os.getppid(),pgid=os.getpgrp(),pdeathsig=value.value,
   rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
   rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),affinity=sorted(os.sched_getaffinity(0)))).encode()+b"\n"
  if os.write(handshake_fd,message)!=len(message):raise RuntimeError("Incomplete child handshake")
  os.close(handshake_fd)
 def command(name,args,kind):
  remaining=deadline-time.monotonic()
  if remaining<=0:raise TimeoutError("Fixed 1800-second qualification")
  usage=resource.getrusage(resource.RUSAGE_CHILDREN)
  row=dict(name=name,args=args,kind=kind,status="attempted",started=time.monotonic(),
   popen_attempted=False,popen_returned=False,returncode=None,reaped=None,
   execution_count=None,cleanup_errors=[],cleanup_signals=[])
  record["phases"].append(row);save()
  child=None;failure=None;read_fd=None;write_fd=None;exit_observed=None
  parent_pid=os.getpid()
  try:
   read_fd,write_fd=os.pipe2(os.O_CLOEXEC)
   with (logs/(name+".stdout")).open("xb") as out,(logs/(name+".stderr")).open("xb") as err:
    row["popen_attempted"]=True;save()
    child=subprocess.Popen(args,cwd=repo,env=env,stdin=subprocess.DEVNULL,
     stdout=out,stderr=err,start_new_session=True,pass_fds=(write_fd,),
     preexec_fn=lambda:child_setup(write_fd,parent_pid))
    row.update(pid=child.pid,pgid=os.getpgid(child.pid),popen_returned=True,execution_count=1);save()
    os.close(write_fd);write_fd=None
    row["child_handshake"]=json.loads(os.read(read_fd,4096))
    if row["child_handshake"]!=dict(pid=child.pid,ppid=parent_pid,pgid=child.pid,pdeathsig=signal.SIGKILL,
     rlimit_as=[4026531840,4026531840],rlimit_cpu=[1800,1805],affinity=record["actual_affinity"]):
     raise RuntimeError("Actual child identity and PDEATHSIG")
    os.close(read_fd);read_fd=None
    if row["pgid"]!=child.pid:raise RuntimeError("Owned command process group")
    command_deadline=min(deadline,time.monotonic()+900)
    while time.monotonic()<command_deadline:
     observed=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
     if observed is not None:
      exit_observed=observed
      row["exit_observed_without_reap"]=dict(code=observed.si_code,status=observed.si_status)
      break
     time.sleep(0.05)
    if exit_observed is None:raise TimeoutError("Fixed command or total wall deadline")
  except BaseException as exc:
   failure=exc
   row["error"]=dict(type=type(exc).__name__,message=str(exc))
  finally:
   cleanup_mask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGTERM,signal.SIGINT})
   try:
    for descriptor in (read_fd,write_fd):
     if descriptor is not None:
      try:os.close(descriptor)
      except BaseException as exc:
       row["cleanup_errors"].append(dict(stage="descriptor_close",type=type(exc).__name__,message=str(exc)))
    if child is not None:
     # WNOWAIT keeps the owned leader PID allocated until every group signal is sent.
     # Do not call poll()/wait() before these signals, and never signal a reaped PGID.
     for signum in (signal.SIGTERM,signal.SIGKILL):
      try:
       if os.getpgid(child.pid)!=child.pid:raise RuntimeError("Owned group identity changed before reap")
       os.killpg(child.pid,signum)
       row["cleanup_signals"].append(signum)
      except ProcessLookupError:pass
      except BaseException as exc:
       row["cleanup_errors"].append(dict(stage="signal",type=type(exc).__name__,message=str(exc)))
      if signum==signal.SIGTERM:time.sleep(0.1)
     try:row["returncode"]=child.wait(timeout=5)
     except BaseException as exc:
      row["cleanup_errors"].append(dict(stage="wait",type=type(exc).__name__,message=str(exc)))
     row["reaped"]=child.returncode is not None
     row["actual_exit_code"]=child.returncode
     row["group_absence_observation"]=None
     if row["reaped"]:
      for _ in range(50):
       try:os.killpg(child.pid,0)
       except ProcessLookupError:
        row["group_absence_observation"]=True;break
       except BaseException as exc:
        row["cleanup_errors"].append(dict(stage="group_observe",type=type(exc).__name__,message=str(exc)));break
       time.sleep(0.02)
      if row["group_absence_observation"] is None:row["group_absence_observation"]=False
    now=resource.getrusage(resource.RUSAGE_CHILDREN)
    row.update(elapsed_seconds=time.monotonic()-row["started"],
     children_user_seconds=now.ru_utime-usage.ru_utime,
     children_system_seconds=now.ru_stime-usage.ru_stime,
     cumulative_children_maxrss_kib=now.ru_maxrss,
     disk_free_after=shutil.disk_usage(output).free,
     status="completed" if failure is None and row.get("returncode")==0 else "failed")
    for stream in ("stdout","stderr"):
     path=logs/(name+"."+stream)
     if path.is_file():
      try:row[stream]=identity(path)
      except BaseException as exc:
       row["cleanup_errors"].append(dict(stage=stream+"_identity",type=type(exc).__name__,message=str(exc)))
    save()
   finally:
    signal.pthread_sigmask(signal.SIG_SETMASK,cleanup_mask)
  if failure is not None:raise failure
  if row["reaped"] is not True or row["group_absence_observation"] is not True or row["cleanup_errors"]:
   raise RuntimeError(name+" cleanup was not fully confirmed")
  if row["returncode"]!=0:raise RuntimeError(name+" failed")
  return (logs/(name+".stdout")).read_text()

 try:
  resource.setrlimit(resource.RLIMIT_AS,(268435456,4026531840))
  record["actual_parent_as"]=list(resource.getrlimit(resource.RLIMIT_AS))
  record["disk_free_before"]=shutil.disk_usage(output).free
  if record["disk_free_before"]<6442450944:raise RuntimeError("At least 6 GiB free is required before compiler startup")
  record["qualifier_source"]=identity(Path(__file__))
  allowed=os.sched_getaffinity(0)
  if not allowed: raise RuntimeError("CPU affinity unavailable")
  os.sched_setaffinity(0,{min(allowed)})
  record["actual_affinity"]=sorted(os.sched_getaffinity(0))
  groups=Path("/proc/self/cgroup").read_text().splitlines()
  unified=[line.split(":",2)[2] for line in groups if line.startswith("0::")]
  if len(unified)!=1: raise RuntimeError("Unified owned resource controller is required")
  group=Path("/sys/fs/cgroup")/unified[0].lstrip("/")
  memory=(group/"memory.max").read_text().strip()
  cpu=(group/"cpu.max").read_text().split()
  record["actual_cgroup_limits"]=dict(memory_max=memory,cpu_max=cpu)
  if memory!="4294967296" or len(cpu)!=2 or cpu[0]=="max" or int(cpu[0])!=int(cpu[1]):
   raise RuntimeError("Requested one CPU / 4 GiB aggregate limits were not observed")
  record["source_before"]=source_identity()
  record["expected_test_names"]=EXPECTED_TESTS
  record["build_environment"]={key:env[key] for key in ("CARGO_BUILD_JOBS","CARGO_PROFILE_DEV_DEBUG","CARGO_PROFILE_TEST_DEBUG","HEPTA_HIA_BUILD_CONTRACT_PROFILE")}
  record["profile_scope"]="Debug information omitted to bound owned artifact size; repository opt-level, debug assertions and overflow checks are unchanged. This is focused functional qualification, not a release qualification."
  record["focus_scope"]="18 library functions per feature configuration; full all-target check/clippy, not full regression or release qualification"
  record["nextest_archive"]=identity(ARCHIVE);save()
  if record["nextest_archive"]["bytes"]!=11729134 or record["nextest_archive"]["sha256"]!=NEXTEST_SHA:
   raise RuntimeError("Exact official nextest archive")
  with tarfile.open(ARCHIVE,mode="r:gz") as tf:
   members=[m for m in tf.getmembers() if m.isfile() and m.name.rsplit("/",1)[-1]=="cargo-nextest"]
   if len(members)!=1 or not 1<=members[0].size<=67108864:raise RuntimeError("Unique bounded nextest binary")
   data=tf.extractfile(members[0]).read()
  binary=binary_dir/"cargo-nextest";binary.write_bytes(data);binary.chmod(0o700)
  record["nextest_binary"]=identity(binary);record["archive_unwraps"]=1;save()
  del data
  resource.setrlimit(resource.RLIMIT_CORE,(0,0))
  record["rlimit_fsize"]=list(resource.getrlimit(resource.RLIMIT_FSIZE))
  soft,_=resource.getrlimit(resource.RLIMIT_FSIZE)
  if soft!=resource.RLIM_INFINITY and soft<(1<<40):
   raise RuntimeError("The declared 1 TiB sparse fixture would be refused by RLIMIT_FSIZE")
  rust=command("rust_version",[str(Path.home()/".cargo/bin/rustc"),"+1.95.0","--version"],"toolchain")
  if not rust.startswith("rustc 1.95.0"): raise RuntimeError("Rust toolchain")
  nxt=command("nextest_version",[str(binary),"--version"],"toolchain")
  if not nxt.startswith("cargo-nextest 0.9.137"): raise RuntimeError("Nextest toolchain")
  format_source=BASE/"hex_format_check.rs"
  record["format_check_source"]=identity(format_source);save()
  if record["format_check_source"]!=revision["standard_library_format_check"] or record["format_check_source"]["sha256"]!=FORMAT_CHECK_SHA:
   raise RuntimeError("Exact standalone standard-library formatting check")
  format_binary=binary_dir/"observer_hex_format_check"
  command("format_check_compile",[str(Path.home()/".cargo/bin/rustc"),"+1.95.0",
   "--edition=2024","--crate-name","observer_hex_format_check",str(format_source),"-o",str(format_binary)],"standard_library_format_compile")
  record["format_check_binary"]=identity(format_binary);save()
  format_result=command("format_check_run",[str(format_binary)],"standard_library_format_run")
  if format_result.strip()!="all_256_byte_encodings_and_two_32_byte_edge_cases_passed":
   raise RuntimeError("Standalone standard-format result differs")
  record["standard_format_checks"].append(dict(all_byte_values=256,thirty_two_byte_edge_cases=2,accepted=True));save()
  for mode,flag in (("no_default","--no-default-features"),("all_features","--all-features")):
   base=[cargo,"+1.95.0"]
   command(mode+"_check",base+["check","--locked","--all-targets",flag],"cargo_check")
   command(mode+"_clippy",base+["clippy","--locked","--all-targets",flag,"--","-D","warnings"],"cargo_clippy")
   common=["--locked","--lib",flag,"-E",FILTER]
   listed=json.loads(command(mode+"_list",base+["nextest","list"]+common+["--message-format","json"],"nextest_list"))
   selected=[]
   for suite in listed["rust-suites"].values():
    for name,case in suite.get("testcases",{}).items():
     if case.get("filter-match",{}).get("status")=="matches":
      if case.get("ignored",False): raise RuntimeError("Selected ignored test")
      selected.append(name)
   if sorted(selected)!=EXPECTED_TESTS:
    raise RuntimeError("Actual nextest list differs from the 18 fixed functions")
   record["test_runs"].append(dict(configuration=mode,listed_functions=selected,
    planned_count=18,started=False,completed=False));save()
   record["test_runs"][-1]["started"]=True;save()
   command(mode+"_run",base+["nextest","run"]+common+
    ["--test-threads","1","--retries","0","--no-fail-fast"],"nextest_run")
   record["test_runs"][-1]["completed"]=True;save()
  record["source_after"]=source_identity()
  if record["source_after"]!=record["source_before"]: raise RuntimeError("Source changed during qualification")
  if identity(binary)!=record["nextest_binary"]:raise RuntimeError("Nextest binary changed during qualification")
  if time.monotonic()>=deadline:raise TimeoutError("Qualification exceeded fixed wall deadline")
  record["accepted"]=True
 except BaseException as exc:
  record["failures"].append(dict(type=type(exc).__name__,message=str(exc)))
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
  record["elapsed_seconds"]=time.monotonic()-began
  record["revision_inputs_final"]={}
  for label,path,expected_sha in (("revision",BASE/"HEXFIX_REVISION.json",HEXFIX_SHA),("format_check",BASE/"hex_format_check.rs",FORMAT_CHECK_SHA)):
   try:
    actual=identity(path);record["revision_inputs_final"][label]=actual
    if actual["sha256"]!=expected_sha:raise ValueError("Frozen revision input changed: "+label)
   except BaseException as exc:
    record["failures"].append(dict(stage="revision_input_postflight",type=type(exc).__name__,message=str(exc)))
    record["accepted"]=False
  try: record["source_final"]=source_identity()
  except BaseException as exc:
   record["failures"].append(dict(stage="final_source_identity",type=type(exc).__name__,message=str(exc)))
   record["accepted"]=False
  save()
  validation_raw=(output/"QUALIFICATION.json").read_bytes()
  (output/"VALIDATION.json").write_bytes(validation_raw)
  collection=dict(schema="hepta.hcsn.observer.qualification-collection.v1",accepted=False,
   validation_accepted=record["accepted"],validation_sha256=hashlib.sha256(validation_raw).hexdigest(),
   archive_members=[],failures=[],archive_scope="VALIDATION.json, exact qualifier and revision inputs, and complete phase logs; no targets, tool binaries or sparse fixtures")
  archive=output/"OBSERVER_QUALIFICATION.zip"
  try:
   with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    entries=[("VALIDATION.json",output/"VALIDATION.json"),("qualify_observer.py",Path(__file__)),
     ("HEXFIX_REVISION.json",BASE/"HEXFIX_REVISION.json"),("hex_format_check.rs",BASE/"hex_format_check.rs")]
    entries.extend(("logs/"+p.name,p) for p in sorted(logs.iterdir()) if p.is_file())
    for name,p in entries:
     if p.stat().st_size>33554432:raise RuntimeError("One retained log exceeds fixed 32 MiB archive budget")
     data=p.read_bytes();z.writestr(name,data)
     collection["archive_members"].append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
   collection["archive"]=identity(archive)
   if collection["archive"]["bytes"]>33554432:raise RuntimeError("Fixed 32 MiB archive budget exceeded")
   collection["elapsed_including_archive_seconds"]=time.monotonic()-began
   if collection["elapsed_including_archive_seconds"]>=DURATION:raise TimeoutError("Fixed wall budget including collection")
   collection["accepted"]=record["accepted"]
  except BaseException as exc:
   collection["failures"].append(dict(type=type(exc).__name__,message=str(exc)))
   if archive.is_file():collection["retained_partial_archive"]=identity(archive)
  finally:
   signal.setitimer(signal.ITIMER_REAL,0)
   collection["elapsed_final_seconds"]=time.monotonic()-began
   collection["final_parent_maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
   collection["qualifier_final"]=identity(Path(__file__))
   if record.get("qualifier_source")!=collection["qualifier_final"]:
    collection["accepted"]=False
    collection["failures"].append(dict(type="SourceIdentityError",message="Qualifier source before/after mismatch or missing initial identity"))
   (output/"COLLECTION.json").write_text(json.dumps(collection,indent=2)+"\n")
   print(json.dumps(collection),flush=True)
 return 0 if collection["accepted"] else 1
if __name__=="__main__":
 raise SystemExit(main())
