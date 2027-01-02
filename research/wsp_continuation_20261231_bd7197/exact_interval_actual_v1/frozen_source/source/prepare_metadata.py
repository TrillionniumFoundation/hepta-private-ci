"""Metadata-only: frozen bytes, AST/compile and actual stdlib identity; no target imports."""
import os, sys, signal, resource, time, json, hashlib, stat, types
from pathlib import Path
BOOT=time.monotonic()
def hard_stop(signum,frame):
    os._exit(124 if signum==signal.SIGALRM else 143 if signum==signal.SIGTERM else 152)
for _sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU):
    signal.signal(_sig,hard_stop)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU})
signal.alarm(20)
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(12<<20,12<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
_aff=sorted(os.sched_getaffinity(0))
if not _aff:raise RuntimeError("NO_ALLOWED_CPU")
os.sched_setaffinity(0,{_aff[0]})
sys.dont_write_bytecode=True

def bootstrap(config_path,config_sha):
    root=Path(__file__).resolve(strict=True).parent.parent
    p=Path(config_path)
    if p.parent!=root or not p.is_absolute() or p.resolve(strict=True)!=p:
        raise ValueError("BOOT_CONFIG_PATH")
    b=p.read_bytes()
    if len(b)>1<<20 or hashlib.sha256(b).hexdigest()!=config_sha:
        raise ValueError("BOOT_CONFIG_IDENTITY")
    cfg=json.loads(b);fb=(root/"SOURCE_FREEZE.json").read_bytes()
    if len(fb)>1<<20 or hashlib.sha256(fb).hexdigest()!=cfg["source_freeze_sha256"]:
        raise ValueError("BOOT_FREEZE_IDENTITY")
    sf=json.loads(fb);ds={x["path"]:x for x in sf["files"]}
    for rel in ("source/control.py","source/prepare_metadata.py"):
        q=root/rel
        if q.resolve(strict=True)!=q or q.is_symlink():raise ValueError("BOOT_SOURCE_PATH")
        raw=q.read_bytes();d=ds[rel]
        if len(raw)!=d["bytes"] or hashlib.sha256(raw).hexdigest()!=d["sha256"]:
            raise ValueError("BOOT_SOURCE_IDENTITY")
    cp=root/"source/control.py";cb=cp.read_bytes()
    mod=types.ModuleType("control");mod.__file__=str(cp);sys.modules["control"]=mod
    exec(compile(cb,str(cp),"exec",dont_inherit=True),mod.__dict__)
    return mod

def main():
    if len(sys.argv)!=3:raise ValueError("ARGV_CONFIG_SHA")
    config_path,config_sha=sys.argv[1:];C=bootstrap(config_path,config_sha)
    root,cfg,sf,bindings=C.read_config(config_path,config_sha)
    C.need(sys.flags.isolated==1 and sys.flags.dont_write_bytecode==1,"ISOLATED_NO_PYC")
    outroot=root/"metadata_once";outroot.mkdir(mode=0o700);C.fsync_dir(root)
    out=C.Output(outroot);phase="PREPARE";before=C.runtime(root)
    try:
        out.create("METADATA_INTENT.json",C.wire(dict(
            schema="hepta.exact-interval-consumer.metadata-intent.v1",
            execution_id=C.KEY,bindings=bindings,target_calls=0,
            metadata_limits=dict(cpu_seconds=[10,12],address_space_bytes=512<<20,
                signal_seconds=20,external_seconds=25,success_seconds=18))))
        out.create("RUNTIME_BEFORE.json",C.wire(before))
        ast_records=[];phase="SOURCE_AST_ONLY"
        for d in sf["files"]:
            C.need(time.monotonic()-BOOT<15,"METADATA_WORK_DEADLINE")
            if not d["path"].endswith(".py"):continue
            b=C.read_bytes(root/d["path"],2<<20)
            C.ast.parse(b,filename=str(root/d["path"]))
            compile(b,str(root/d["path"]),"exec",dont_inherit=True)
            ast_records.append(dict(path=d["path"],**C.identity(b),ast_parse=True,
                code_object_compile=True,code_object_executed=False))
        after=C.runtime(root)
        source_after=C.source_inventory(root,sf)
        req=C.document(C.read_bytes(root/"INPUT_REQUIREMENTS.json",65536))
        inputs_after=C.input_inventory(cfg,req)
        diff=dict(runtime_equal=before==after,source_equal=source_after==bindings["source_files"],
                  input_equal=inputs_after==bindings["input_files"])
        out.create("RUNTIME_AFTER.json",C.wire(after))
        out.create("CLOSURE_AFTER.json",C.wire(dict(source=source_after,inputs=inputs_after)))
        out.create("CLOSURE_DIFF.json",C.wire(diff))
        out.create("SOURCE_AST.json",C.wire(ast_records))
        C.need(all(diff.values()),"METADATA_UNCHANGED")
        C.need(not any(n in sys.modules for n in
            ("fixed_inputs","interval_math","evaluate_saved","numpy","torch","scipy")),
            "NO_TARGET_OR_NUMERIC_IMPORT")
        result=out.create("RESULT.json",C.wire(dict(
            schema="hepta.exact-interval-consumer.metadata-result.v1",status="metadata_completed",
            execution_id=C.KEY,bindings=bindings,runtime=before,closure=diff,
            source_AST_compile_count=len(ast_records),target_calls=0,
            input_array_or_archive_decodes=0,Fraction_target_calls=0,
            all_actual_input_access_was_bytes_hash_only=True,
            elapsed_before_result_fsync=time.monotonic()-BOOT)))
        files=[dict(path=p.name,**C.identity(C.read_bytes(p))) for p in sorted(outroot.iterdir())]
        out.create("EVIDENCE_MANIFEST.json",C.wire(dict(files=files,
            excludes=["EVIDENCE_MANIFEST.json","OWNER_TERMINAL.json"])))
        out.create("OWNER_TERMINAL.json",C.wire(dict(status="metadata_completed",
            result=result,exit_code_intent=0,external_exit_zero_required=True,
            elapsed_before_terminal_fsync=time.monotonic()-BOOT)))
        C.need(time.monotonic()-BOOT<18,"METADATA_DURABLE_SUCCESS_DEADLINE")
        return 0
    except Exception as exc:
        try:out.create("FAILURE.json",C.wire(dict(status="metadata_failed",phase=phase,
            error_type=type(exc).__name__,message=str(exc)[:4096],
            traceback=C.traceback.format_exc()[-12000:],target_calls=0,
            elapsed=time.monotonic()-BOOT,automatic_retry=False)))
        except Exception:pass
        return 1

if __name__=="__main__":
    sys.exit(main())
