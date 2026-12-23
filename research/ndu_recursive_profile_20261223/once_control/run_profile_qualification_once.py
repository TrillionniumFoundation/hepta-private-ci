"""One native-bounded, prospective recursive-profile hand qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types

ROOT = Path(__file__).resolve().parent
OWN = {"profile_once_inputs.py","profile_once_process.py","profile_once_artifact.py",
       "run_profile_qualification_once.py","PROSPECTIVE_CONTROL.json","RETENTION_SCOPE_ZH.md"}
BOOTSTRAP = """import hashlib,json,os,runpy,stat,sys
from pathlib import Path
root,plan_path,expected,*arguments=sys.argv[1:]
assert sys.flags.isolated==1 and sys.dont_write_bytecode and sys.flags.optimize==0
raw=Path(plan_path).read_bytes();assert hashlib.sha256(raw).hexdigest()==expected
plan=json.loads(raw);root=Path(root)
assert root.resolve()==root and len(plan['files'])==5
seen=set()
def failed(error):raise error
for parent,children,names in os.walk(root,followlinks=False,onerror=failed):
    parent=Path(parent);assert stat.S_ISDIR(parent.lstat().st_mode)
    assert all(stat.S_ISDIR((parent/d).lstat().st_mode) for d in children)
    for name in names:
        path=parent/name;relative=path.relative_to(root).as_posix()
        assert relative in plan['files'] and path.resolve()==path
        info=path.lstat();assert stat.S_ISREG(info.st_mode) and info.st_nlink==1
        word=path.read_bytes()
        assert {'bytes':len(word),'sha256':hashlib.sha256(word).hexdigest()}==plan['files'][relative]
        seen.add(relative)
assert seen==set(plan['files'])
assert plan['qualifier']=='qualify_recursive_profile.py'
target=root/'qualify_recursive_profile.py'
sys.path.insert(0,str(target.parent))
sys.argv=[str(target),*arguments]
runpy.run_path(str(target),run_name='__main__')
"""

def raw_source(path):
    if path.resolve()!=path:
        raise ValueError("Canonical controller source")
    before=path.lstat()
    keys=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
    stamp=lambda x:tuple(getattr(x,k) for k in keys)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>262144:
        raise ValueError("Bounded regular controller source")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        if stamp(os.fstat(stream.fileno()))!=stamp(before):
            raise ValueError("Opened source identity")
        raw=stream.read(262145)
        if stamp(os.fstat(stream.fileno()))!=stamp(before):
            raise ValueError("Controller source changed during read")
    if len(raw)!=before.st_size or stamp(path.lstat())!=stamp(before):
        raise ValueError("Complete source read")
    return raw,dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),stat=list(stamp(before)))

def own_sources(expected):
    if sys.flags.isolated!=1 or not sys.dont_write_bytecode or sys.flags.optimize:
        raise ValueError("Use one Python -I -B process")
    raw,item=raw_source(ROOT/"SOURCE_MANIFEST.json")
    if item["sha256"]!=expected:
        raise ValueError("External complete controller source pin")
    manifest=json.loads(raw)
    if manifest["schema"]!="recursive-profile-once-control-source-v1" or set(manifest["files"])!=OWN:
        raise ValueError("Complete controller namespace")
    words={"SOURCE_MANIFEST.json":raw};observed={"SOURCE_MANIFEST.json":item}
    for name,pin in manifest["files"].items():
        word,row=raw_source(ROOT/name)
        if {k:row[k] for k in ("bytes","sha256")}!=pin:
            raise ValueError("Controller source word mismatch")
        words[name],observed[name]=word,row
    if {p.name for p in ROOT.iterdir()}!=set(words):
        raise ValueError("No extra controller source entry")
    return words,observed

def load_helper(name, words):
    if name in sys.modules:
        raise ValueError("Fresh controller helper instance")
    path=ROOT/(name+".py")
    module=types.ModuleType(name);module.__file__=str(path)
    sys.modules[name]=module
    try:
        exec(compile(words[name+".py"],str(path),"exec"),module.__dict__)
    except BaseException:
        sys.modules.pop(name,None)
        raise
    return module

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--control-manifest-sha256",required=True)
    parser.add_argument("--preexecution-commit",required=True)
    args=parser.parse_args()
    own,own_before=own_sources(args.control_manifest_sha256)
    io=load_helper("profile_once_inputs",own)
    process=load_helper("profile_once_process",own)
    artifact=load_helper("profile_once_artifact",own)
    io.need(len(args.preexecution_commit)==40 and all(c in "0123456789abcdef" for c in args.preexecution_commit),
            "Actual published source commit, never an invented placeholder")
    research=args.source_root.absolute();output=args.output.absolute()
    io.need(research.resolve()==research and research.is_dir()
            and output.resolve()==output and not output.exists(),"Canonical sources and new output")
    for source in (research,ROOT):
        io.need(not output.is_relative_to(source) and not source.is_relative_to(output),
                "Output disjoint from both original source trees")
    os.umask(0o077);output.mkdir(mode=0o700,parents=True,exist_ok=False)
    started=time.monotonic_ns()
    errors=[];words={};before={};staged={};stage_ids={};completion=None
    child=dict(launched=False,launch_attempted=False,actual_exit_code=None,
               leader_and_group_absent=True,automatic_retry=False)
    def failure(error,stage):
        trace="".join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        sys.stderr.write(trace);sys.stderr.flush()
        row=dict(stage=stage,type=type(error).__name__);errors.append(row)
        try:
            row["original_trace"]=io.put(output,"FAILURE_%03d.original.txt"%len(errors),trace.encode())
        except BaseException:
            traceback.print_exc()

    stage=output/"stage"/"research"
    try:
        for name,word in own.items():
            io.put(output,"controller_source/"+name,word)
        io.put(output,"CONTROLLER_SOURCE_IDENTITIES_BEFORE.json",io.canonical(own_before))
        words,before=io.source_plan(research)
        io.need(artifact.inventory(research,4*1024**2,128)["files"]
                =={n:io.identity(w) for n,w in words.items()},
                "Original workspace contains exactly all five fixed source files")
        io.put(output,"ORIGINAL_SOURCE_IDENTITIES_BEFORE.json",io.canonical(before))
        for name,word in words.items():
            io.put(stage,name,word)
            staged[name],stage_ids[name]=io.read(stage/name)
        plan=io.canonical(dict(schema="recursive-profile-complete-source-stage-v1",
            qualifier="qualify_recursive_profile.py",candidate_manifest_sha256=io.NEW_SHA,
            files={name:io.identity(word) for name,word in words.items()}))
        io.put(output,"STAGED_SOURCE_PLAN.json",plan)
        io.put(output,"STAGED_SOURCE_IDENTITIES_BEFORE.json",io.canonical(stage_ids))
        io.put(output,"POSTPROCESS_BOOTSTRAP.py",BOOTSTRAP.encode("ascii"))
        command=[sys.executable,"-I","-B","-c",BOOTSTRAP,str(stage),
            str(output/"STAGED_SOURCE_PLAN.json"),io.identity(plan)["sha256"],
            "--source-manifest-sha256",io.NEW_SHA,
            "--preexecution-commit",args.preexecution_commit,
            "--output",str(output/"CHILD_OUTPUT")]
        io.put(output,"CONTROL_REQUEST.json",io.canonical(dict(
            schema="recursive-profile-prospective-once-request-v1",
            preexecution_commit=args.preexecution_commit,
            candidate_manifest_sha256=io.NEW_SHA,
            control_manifest_sha256=args.control_manifest_sha256,argv=command,python_version=sys.version,
            child_timeout_seconds=20,cleanup_total_budget_seconds=10,
            expected_native_timeout_seconds=60,expected_native_memory_max_bytes=268435456,
            maximum_child_launches=1,automatic_retry=False,actual_graphs_requested=False,
            ML_bank_training_codec_or_RNG_inputs=False,
            native_limits_must_be_verified_from_original_runtime_receipt=True)))
        io.put(output,"PRELAUNCH_CLOCK.json",io.canonical(dict(
            elapsed_nanoseconds=time.monotonic_ns()-started,child_not_yet_launched=True,
            excludes_outer_source_admission_before_create_only_output=True)))
        process.run_child(command,output,io,child,failure,"qualification")
        completion=artifact.child_completion(output/"CHILD_OUTPUT",words,child,
            output/"CHILD_STDOUT.original.bin",output/"CHILD_STDERR.original.bin",
            args.preexecution_commit)
        io.put(output,"CHILD_COMPLETION_CHECK.json",io.canonical(completion))
    except BaseException as error:
        failure(error,"source-staging-or-single-qualification-completion")

    quiescent=(not child.get("launch_attempted",False)
               or child.get("leader_and_group_absent") is True)
    source_ok=stage_ok=controller_ok=False
    if quiescent:
        if words:
            try:
                io.recheck(research,words,before,output)
                io.need(artifact.inventory(research,4*1024**2,128)["files"]
                        =={n:io.identity(w) for n,w in words.items()},
                        "Entire original source namespace unchanged")
                source_ok=True
            except BaseException as error:
                failure(error,"all-original-source-postchecks")
        stage_after={};stage_error_count=len(errors)
        for name,word in staged.items():
            try:
                current,row=io.read(stage/name)
                stage_after[name]=row
                if current!=word:
                    io.put(output,"changed_stage_sources/"+name,current)
                io.need(current==word and row==stage_ids[name],
                        "Every staged source word and descriptor observation unchanged")
            except BaseException as error:
                failure(error,"staged-source:"+name)
        try:
            io.put(output,"STAGED_SOURCE_IDENTITIES_AFTER.json",io.canonical(stage_after))
            io.need(len(staged)==5 and artifact.inventory(stage,4*1024**2,128)["files"]
                    =={n:io.identity(w) for n,w in staged.items()},
                    "Whole five-file staged namespace unchanged")
            stage_ok=len(errors)==stage_error_count
        except BaseException as error:
            failure(error,"complete-staged-source-postcheck")
        own_after={};controller_error_count=len(errors)
        for name,word in own.items():
            try:
                current,row=raw_source(ROOT/name)
                own_after[name]=row
                if current!=word:
                    io.put(output,"changed_controller_sources/"+name,current)
                io.need(current==word and row==own_before[name],
                        "Every controller source word and descriptor observation unchanged")
            except BaseException as error:
                failure(error,"controller-source:"+name)
        try:
            io.put(output,"CONTROLLER_SOURCE_IDENTITIES_AFTER.json",io.canonical(own_after))
            io.need({p.name for p in ROOT.iterdir()}==set(own),
                    "Whole closed controller source namespace unchanged")
            controller_ok=len(errors)==controller_error_count
        except BaseException as error:
            failure(error,"complete-controller-source-postcheck")
    else:
        failure(RuntimeError("HOLD: child leader/group absence unknown; no complete archive"),
                "unresolved-child-retain-raw-prefix")
    complete=(not errors and completion is not None and quiescent
              and source_ok and stage_ok and controller_ok)

    content=dict(schema="recursive-profile-once-control-content-v1",passed=False,
        verification_passed=complete,finalization_pending=True,hold_runtime=not quiescent,
        preexecution_commit=args.preexecution_commit,source_manifest_sha256=io.NEW_SHA,
        control_manifest_sha256=args.control_manifest_sha256,child=child,
        child_completion=completion,source_postcheck=source_ok,
        staged_source_postcheck=stage_ok,controller_source_postcheck=controller_ok,
        failures=errors,child_launches=int(child.get("launched",False)),
        automatic_retry=False,actual_graphs_executed=False,
        ML_bank_training_codec_or_RNG_executed=False,
        source_files=len(words),staged_source_files=len(staged),
        source_postchecks_skipped_for_live_or_unknown_group=not quiescent,
        elapsed_nanoseconds_before_archive=time.monotonic_ns()-started,
        archive_and_finalization_not_in_child_budget=True,
        native_outer_stdout_stderr_and_status_must_be_retained_separately=True)
    try:
        io.put(output,"CONTROL_CONTENT.private.json",io.canonical(content))
        if not quiescent:
            terminal=dict(schema="recursive-profile-once-hold-v1",passed=False,
                finalization_complete=False,hold_runtime=True,child=child,failures=errors,
                complete_archive_not_attempted=True,raw_prefix_preserved=True,
                automatic_retry=False)
            io.put(output,"HOLD_RUNTIME.private.json",io.canonical(terminal))
        else:
            archive_started=time.monotonic_ns()
            archive=artifact.archive_all(output)
            terminal=dict(schema="recursive-profile-once-control-terminal-v1",
                passed=complete,finalization_complete=True,archive=archive,
                preexecution_commit=args.preexecution_commit,source_manifest_sha256=io.NEW_SHA,
                control_manifest_sha256=args.control_manifest_sha256,
                archive_phase_nanoseconds=time.monotonic_ns()-archive_started,
                outer_elapsed_nanoseconds_through_archive=time.monotonic_ns()-started,
                child_real_exit_code=child.get("actual_exit_code"),
                completed_cases=0 if completion is None else completion["cases"],
                retained_child_files=0 if completion is None else completion["files"],
                process_absence_established=True,hold_runtime=False,
                actual_native_outer_exit0_required=True,
                no_failure_override="FINALIZATION_FAILURE.private.json",
                actual_graphs_executed=False,ML_bank_training_codec_or_RNG_executed=False,
                recursive_CE_backend_not_executed_by_outer=True,
                automatic_retry=False)
            io.put(output,"CONTROL_TERMINAL.json",io.canonical(terminal))
    except BaseException as error:
        failure(error,"complete-outer-finalization")
        terminal=dict(schema="recursive-profile-once-finalization-failure-v1",
            passed=False,finalization_complete=False,hold_runtime=not quiescent,
            failures=errors,all_existing_raw_or_partial_originals_retained=True,
            native_nonzero_exit_required=True,automatic_retry=False)
        try:
            io.put(output,"FINALIZATION_FAILURE.private.json",io.canonical(terminal))
        except BaseException:
            traceback.print_exc()
    print(json.dumps(terminal,sort_keys=True))
    return 0 if terminal["passed"] is True and terminal["finalization_complete"] is True else 1

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as error:
        sys.stderr.write("".join(traceback.TracebackException.from_exception(
            error,capture_locals=False,max_group_width=sys.maxsize,
            max_group_depth=sys.maxsize).format()))
        raise SystemExit(1)
