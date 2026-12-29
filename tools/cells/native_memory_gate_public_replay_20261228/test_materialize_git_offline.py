"""Exercise offline Git transport failure paths with local-only fixture remotes."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import materialize_git_offline as offline
from restore import git_identity, identity, need, pin

def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--git-repository",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    need(not args.output.exists(),"regression destination absent")
    args.output.mkdir(parents=True)
    here=Path(__file__).resolve().parent
    lock=here/"SOURCE_LOCK.json"
    source_paths=[here/"materialize_git_offline.py",Path(__file__),here/"restore.py",lock,here/"materialize_git.py"]
    before={p.name:pin(p) for p in source_paths}
    (args.output/"PREEXECUTION_FREEZE.json").write_bytes(encoded({"before_all_checks":True,"sources":before,"input_repository_declared":str(args.git_repository),"fixture_remotes":"temporary local file:// paths only","new_native_calls":0,"new_training_steps":0}))
    base=os.environ.copy()
    for k in ("GIT_DIR","GIT_WORK_TREE","GIT_INDEX_FILE","GIT_OBJECT_DIRECTORY","GIT_ALTERNATE_OBJECT_DIRECTORIES","GIT_NO_LAZY_FETCH","GIT_NO_REPLACE_OBJECTS","GIT_CONFIG_PARAMETERS"):
        base.pop(k,None)
    for k in list(base):
        if k=="GIT_CONFIG_COUNT" or k.startswith(("GIT_CONFIG_KEY_","GIT_CONFIG_VALUE_")): base.pop(k,None)
    base.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_ALLOW_PROTOCOL="file",GIT_TERMINAL_PROMPT="0",GIT_AUTHOR_NAME="Offline transport fixture",GIT_AUTHOR_EMAIL="fixture@example.invalid",GIT_COMMITTER_NAME="Offline transport fixture",GIT_COMMITTER_EMAIL="fixture@example.invalid",GIT_AUTHOR_DATE="2000-01-01T00:00:00+0000",GIT_COMMITTER_DATE="2000-01-01T00:00:00+0000")
    command_log=[]
    def command(argv, input=None, env=None):
        started=time.perf_counter()
        proc=subprocess.run(argv,input=input,env=base if env is None else env,capture_output=True)
        command_log.append({"command":list(map(str,argv)),"returncode":proc.returncode,"stdout_identity":identity(proc.stdout),"stdout_text":proc.stdout.decode(errors="replace"),"stderr":proc.stderr.decode(errors="replace"),"wall_seconds":time.perf_counter()-started})
        return proc
    def good(argv,input=None):
        proc=command(argv,input=input)
        need(proc.returncode==0,"fixture setup command")
        return proc.stdout
    fixtures=args.output/"local_fixtures";fixtures.mkdir()
    origin=fixtures/"origin.git"
    good(["git","init","--bare","-q",str(origin)])
    payload=b"local transport regression original blob\n"
    blob=good(["git","-C",str(origin),"hash-object","-w","--stdin"],payload).decode().strip()
    tree=good(["git","-C",str(origin),"mktree"],("100644 blob "+blob+"\tpayload.txt\n").encode()).decode().strip()
    commit=good(["git","-C",str(origin),"-c","commit.gpgsign=false","commit-tree",tree],b"local transport regression fixture\n").decode().strip()
    good(["git","-C",str(origin),"update-ref","refs/heads/main",commit])
    good(["git","-C",str(origin),"config","uploadpack.allowFilter","true"])
    good(["git","-C",str(origin),"config","uploadpack.allowAnySHA1InWant","true"])
    origin_url=origin.resolve().as_uri()
    def missing_repo(name):
        path=fixtures/name
        good(["git","init","--bare","-q",str(path)])
        for oid in (tree,commit):
            target=path/"objects"/oid[:2]/oid[2:]
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(origin/"objects"/oid[:2]/oid[2:],target)
        good(["git","-C",str(path),"update-ref","refs/heads/main",commit])
        for key,value in (("extensions.partialClone","origin"),("remote.origin.url",origin_url),("remote.origin.promisor","true"),("remote.origin.partialclonefilter","blob:none"),("protocol.file.allow","always")):
            good(["git","-C",str(path),"config",key,value])
        need(not (path/"objects"/blob[:2]/blob[2:]).exists(),"blob starts absent")
        return path
    control=missing_repo("control.git")
    denied=missing_repo("denied.git")
    fallback=missing_repo("fallback.git")
    fixture_row={"commit":commit,"path":"payload.txt","git_blob_sha1":blob,**identity(payload)}
    checks=[]
    def check(name,fn):
        try:
            observed=fn()
            checks.append({"name":name,"passed":True,"observed":observed})
        except BaseException as exc:
            checks.append({"name":name,"passed":False,"error":{"type":type(exc).__name__,"message":str(exc)}})
        (args.output/"PARTIAL_RESULT.json").write_bytes(encoded({"passed":False,"checks":checks}))
    inherited=os.environ.get("GIT_ALLOW_PROTOCOL")
    os.environ["GIT_ALLOW_PROTOCOL"]="file"
    try:
        def env_check():
            env=offline.environment()
            need(env["GIT_ALLOW_PROTOCOL"]=="" and env["GIT_NO_LAZY_FETCH"]=="1" and env["GIT_TERMINAL_PROMPT"]=="0","explicit deny-all overrides inherited allow")
            return {"inherited_GIT_ALLOW_PROTOCOL":"file","effective_GIT_ALLOW_PROTOCOL":"","effective_GIT_NO_LAZY_FETCH":"1","effective_GIT_TERMINAL_PROMPT":"0"}
        check("inherited_file_allow_is_overridden",env_check)
        def remote_check():
            allowed=command(["git","-c","protocol.file.allow=always","ls-remote",origin_url])
            deny_env=offline.environment()
            denied_proc=command(offline.git_args(origin,"-c","protocol.file.allow=always","ls-remote",origin_url),env=deny_env)
            need(allowed.returncode==0 and commit.encode() in allowed.stdout,"local file positive control")
            need(denied_proc.returncode!=0 and b"not allowed" in denied_proc.stderr,"deny-all overrides explicit per-protocol allow")
            return {"local_control_returncode":allowed.returncode,"guarded_returncode":denied_proc.returncode,"only_remote_scheme":"file"}
        check("explicit_file_allow_control_and_denial",remote_check)
        def control_recovery():
            probe=command(offline.git_args(control,"cat-file","-e",blob),env=offline.environment())
            need(probe.returncode!=0,"actually absent before control")
            proc=command(["git","-C",str(control),"-c","protocol.file.allow=always","cat-file","blob",blob])
            need(proc.returncode==0 and proc.stdout==payload,"local promisory recovery control")
            after=command(offline.git_args(control,"cat-file","blob",blob),env=offline.environment())
            need(after.returncode==0 and after.stdout==payload,"object actually acquired")
            return {"missing_before_returncode":probe.returncode,"allowed_local_lazy_recovery_returncode":proc.returncode,"offline_read_after_returncode":after.returncode,"payload_identity":identity(payload)}
        check("real_missing_object_local_control_recovers",control_recovery)
        def reject_missing():
            trace=[]
            try:
                offline.read_blob(denied,fixture_row,trace)
            except subprocess.CalledProcessError:
                pass
            else:
                raise ValueError("missing blob unexpectedly accepted")
            need(len(trace)==2 and trace[0]["returncode"]==0 and trace[1]["returncode"]!=0,"commit/tree present, actual blob missing")
            probe=command(offline.git_args(denied,"cat-file","-e",blob),env=offline.environment())
            need(probe.returncode!=0,"blob remains missing")
            return {"git_commands":trace,"after_probe_returncode":probe.returncode}
        check("guarded_reader_rejects_real_missing_blob",reject_missing)
        def reject_without_lazy_flag():
            env=offline.environment();env.pop("GIT_NO_LAZY_FETCH")
            proc=command(offline.git_args(fallback,"-c","protocol.file.allow=always","cat-file","blob",blob),env=env)
            need(proc.returncode!=0 and b"not allowed" in proc.stderr,"transport denial independent of lazy-fetch flag")
            probe=command(offline.git_args(fallback,"cat-file","-e",blob),env=offline.environment())
            need(probe.returncode!=0,"fallback object still absent")
            return {"GIT_NO_LAZY_FETCH_for_this_control":"unset","GIT_ALLOW_PROTOCOL":"","returncode":proc.returncode,"after_probe_returncode":probe.returncode}
        check("transport_denial_also_holds_without_lazy_flag",reject_without_lazy_flag)
        def replace_check():
            alternate=b"local replace-ref control blob\n"
            replacement=good(["git","-C",str(origin),"hash-object","-w","--stdin"],alternate).decode().strip()
            good(["git","-C",str(origin),"replace",blob,replacement])
            unguarded=command(["git","-C",str(origin),"cat-file","blob",blob])
            trace=[];raw=offline.read_blob(origin,fixture_row,trace)
            need(unguarded.returncode==0 and unguarded.stdout==alternate,"replace positive control")
            need(raw==payload,"original canonical blob despite replace-ref")
            return {"unguarded_read_replacement":True,"guarded_read_original":True,"git_commands":trace}
        check("replace_objects_are_ignored",replace_check)
        def actual_materialization():
            cmd=[sys.executable,"-B",str(here/"materialize_git_offline.py"),"--git-repository",str(args.git_repository),"--output",str(args.output/"materialized_102"),"--receipt",str(args.output/"MATERIALIZATION_RECEIPT.json")]
            proc=command(cmd)
            (args.output/"materialize.stdout").write_bytes(proc.stdout);(args.output/"materialize.stderr").write_bytes(proc.stderr)
            report=json.loads((args.output/"MATERIALIZATION_RECEIPT.json").read_bytes())
            need(proc.returncode==0 and report["passed"] is True and len(report["files"])==102,"actual fixed 102 files")
            need(len(report["git_commands"])==204 and report["explicit_fetch_commands"]==0,"only pinned reads")
            need("network_fetches" not in report and report["network_activity_measured"] is False,"policy distinct from network measurement")
            return {"returncode":proc.returncode,"files":len(report["files"]),"git_commands":len(report["git_commands"]),"receipt":pin(args.output/"MATERIALIZATION_RECEIPT.json")}
        check("actual_fixed_source_lock_materializes_102",actual_materialization)
        def cli_missing():
            empty=fixtures/"empty.git";good(["git","init","--bare","-q",str(empty)])
            cmd=[sys.executable,"-B",str(here/"materialize_git_offline.py"),"--git-repository",str(empty),"--output",str(args.output/"missing_output"),"--receipt",str(args.output/"MISSING_RECEIPT.json")]
            proc=command(cmd)
            (args.output/"missing.stdout").write_bytes(proc.stdout);(args.output/"missing.stderr").write_bytes(proc.stderr)
            report=json.loads((args.output/"MISSING_RECEIPT.json").read_bytes())
            need(proc.returncode!=0 and report["passed"] is False and report["files"]==[],"CLI failure receipt cannot claim success")
            return {"returncode":proc.returncode,"receipt":pin(args.output/"MISSING_RECEIPT.json"),"partial_files":len(report["files"])}
        check("actual_cli_missing_commit_fails_closed",cli_missing)
    finally:
        if inherited is None: os.environ.pop("GIT_ALLOW_PROTOCOL",None)
        else: os.environ["GIT_ALLOW_PROTOCOL"]=inherited
    after={p.name:pin(p) for p in source_paths}
    checks.append({"name":"frozen_sources_and_original_lock_unchanged","passed":before==after,"observed":after})
    (args.output/"COMMANDS.json").write_bytes(encoded(command_log))
    (args.output/"FIXTURE_IDENTITIES.json").write_bytes(encoded({"commit":commit,"tree":tree,"blob":blob,"payload":identity(payload),"scope":"Synthetic local Git transport/control fixture, not scientific execution evidence."}))
    result={"schema":"hepta.native-memory-gate-public-replay.offline-git-regression.v1","passed":all(c["passed"] for c in checks),"checks":checks,"check_count":len(checks),"new_native_calls":0,"new_training_steps":0,"original_source_lock":pin(lock),"fixture_remote_schemes":["file"],"scope":"Transport/identity/CLI regressions and fixed public byte materialization; no replay of native scientific computation."}
    (args.output/"RESULT.json").write_bytes(encoded(result))
    print(json.dumps({"passed":result["passed"],"checks":len(checks),"failed":[c["name"] for c in checks if not c["passed"]]}))
    return 0 if result["passed"] else 1

if __name__=="__main__":
    sys.exit(main())
