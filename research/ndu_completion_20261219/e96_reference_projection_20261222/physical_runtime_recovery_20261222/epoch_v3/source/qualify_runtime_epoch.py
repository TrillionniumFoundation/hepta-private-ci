"""One isolated finite runtime qualification after actual offline materialization."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys
import time

BEGAN=time.monotonic()
SOURCE=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/epoch_review_v3")
MATERIALIZATION=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/materialization_review_v4")
OLD=Path("/home/qian-qi/.cache/ndu-e96-robust-endpoint-runtime-282018167c22-v2/frozen_v1/execution")
C_PIN=dict(bytes=1532,sha256="1c2af379bf2f8c072080b5afac9d6afc8211b3730d523f629d0e34310cc5df03")
INSTALL_PIN=dict(bytes=1213,sha256="52d065a9d8daf74bf5ad8a8e4cda64f50ce1dc6e28051ffb9ca9f803ec446208")
CREATION_PIN=dict(bytes=1710,sha256="4a26c41d1d502ff682727574dadc5ef2792b3fb674843542576c06b7ead5939f")
CREATION_H=json.loads("{\"complete\":true,\"durable\":true,\"exit_code\":0,\"job_id\":\"1a2aa170d84-d253-20a73\",\"request_digest\":\"2fd54fdf44e7ddcb6a46c1570fabdca8e89f18b6800180b73b11c26b330714e2\",\"stderr_eof\":true,\"stdout_eof\":true,\"terminal_confirmed\":true}")
IO_PIN=dict(bytes=10716,sha256="5ab57994537d3296cd72e6f265ac60d8a6724146ce757f469811a34c33650474")
RECORD_PIN=dict(bytes=7867,sha256="a907d473724ec341e406e07c9dbe2305a12e89dcab5a52dc9aef8852fb1f1721")
RUNTIME_PIN=dict(bytes=7555,sha256="af63a277d4a8650bd5cf16424602a457dcde21d3c2797ecb021d4224814ac343")
EXTRA_PIN=dict(bytes=190225,sha256="e1a9c84ba624ec090e277ab9d1249df121efa291ea6cb862204afa1f3c614e93")


def bootstrap():
    if len(sys.argv)!=3 or not all(re.fullmatch("[0-9a-f]{64}",v) for v in sys.argv[1:]):
        raise ValueError("source_and_authorization_arguments")
    with (MATERIALIZATION/"recovery_install_io.py").open("rb") as stream:
        raw=stream.read(IO_PIN["bytes"]+1)
    if len(raw)!=IO_PIN["bytes"] or hashlib.sha256(raw).hexdigest()!=IO_PIN["sha256"]:
        raise ValueError("fixed_install_IO_before_import")
    path=MATERIALIZATION/"recovery_install_io.py"
    spec=importlib.util.spec_from_file_location("recovery_install_io",path)
    module=importlib.util.module_from_spec(spec); sys.modules[spec.name]=module
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return len(raw)


BOOT_BYTES=bootstrap()
from recovery_install_io import ARCHIVES, ROOT, SITE, VENV, Files, Stage, inventory, need, pin


class Epoch(Stage):
    def __init__(self):
        self.name="epoch"; self.started=BEGAN; self.cpu_started=time.process_time_ns()
        self.work_limit=240; self.final_limit=280; self.finalizing=False
        self.output=ROOT/"epoch_v3"; self.output.mkdir(exist_ok=False)
        self.first_error=None; self.cleanup=[]; self.originals=[]; self.written=set(); self.expected_outputs={}
        self.files=Files(self.check); self.runtime=None; self.attempted_output_bytes=0
        self.result=dict(schema="hepta.e96.physical-runtime-qualification.v1",passed=False,models=0,AD=0,LP=0,
                         bootstrap_read_calls=1,bootstrap_returned_bytes=BOOT_BYTES)
    def save_raw(self,name,raw):
        self.attempted_output_bytes+=len(raw)
        need(self.attempted_output_bytes<=64<<20 and len(self.written)<16,"epoch_output_pre_reservation")
        return super().save_raw(name,raw)
    def finish(self):
        code=super().finish()
        try:
            if self.runtime is not None:
                for name in ("critical_profile","extra_profile"):
                    if name in self.result:
                        self.runtime.unchanged_mapping(self.result[name])
            final=inventory(self.output,self.check)
            need(set(final["files"])==self.written and final["entries"]==len(self.written)
                 and not final["links"],"closed_qualification_output_set")
            self.check()
        except BaseException as exc:
            self.fail(exc)
            try:
                self.save("POST_FINAL_RUNTIME_FAILED.json",dict(first_error=self.first_error,
                    cleanup_errors=self.cleanup,old_RESULT_is_not_a_terminal_success=True))
            except BaseException:
                pass
            return 1
        return code


def actual_H(h,expected_exit=0):
    need(type(h) is dict and set(h)=={"job_id","request_digest","exit_code","complete","durable",
         "terminal_confirmed","stdout_eof","stderr_eof"},"actual_H_eight_fields")
    need(type(h["job_id"]) is str and h["job_id"] and re.fullmatch("[0-9a-f]{64}",h["request_digest"])
         and type(h["exit_code"]) is int and h["exit_code"]==expected_exit
         and all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")),
         "actual_prior_H_complete_with_preserved_exit")


def original_json(stage,path,expected,cap=8<<20):
    return json.loads(stage.original(path,expected,cap))


def module(stage,name,path,expected):
    raw=stage.files.content(path,expected)
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec); sys.modules[name]=obj
    exec(compile(raw,str(path),"exec"),obj.__dict__)
    return obj


def admit(stage):
    need(__debug__ and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
         "isolated_no_site_no_bytecode")
    need(sys.executable==str(VENV/"bin/python") and sys.prefix==sys.exec_prefix==str(VENV)
         and Path(__file__).resolve()==SOURCE/"qualify_runtime_epoch.py","new_qualification_epoch")
    path=SOURCE/"SOURCE_MANIFEST.json"
    mfpin=dict(bytes=path.lstat().st_size,sha256=sys.argv[1])
    manifest=original_json(stage,path,mfpin,65536)
    need(manifest["schema"]=="hepta.e96.runtime-epoch-source.v1" and len(manifest["files"])<=16,
         "fixed_epoch_source_manifest")
    for name,value in manifest["files"].items():
        need(Path(name).name==name,"fixed_source_leaf")
        stage.original(SOURCE/name,value)
    previous=original_json(stage,MATERIALIZATION/"SOURCE_MANIFEST.json",C_PIN)
    for name,value in previous["files"].items():
        stage.original(MATERIALIZATION/name,value)
    authpath=ROOT/"EPOCH_V3_AUTHORIZATION.json"
    authpin=dict(bytes=authpath.lstat().st_size,sha256=sys.argv[2])
    auth=original_json(stage,authpath,authpin,65536)
    need(auth["schema"]=="hepta.e96.runtime-epoch-authorization.v1"
         and auth["authorization_is_actual"] is True and auth["source_manifest_sha256"]==sys.argv[1]
         and auth["owned_root"]==str(ROOT)
         and auth["idempotency_key"]=="ndu-e96-physical-runtime-epoch-282018167c22-v3",
         "actual_fixed_epoch_authorization")
    actual_H(auth["verification_H"])
    need(set(auth["verification_files"])=={"RESULT.json","MANIFEST.json","INSTALLED_FILES.json","RECORD_CHECK.json"},
         "four_complete_verification_outputs")
    saved={}
    for name,value in auth["verification_files"].items():
        saved[name]=json.loads(stage.original(ROOT/"verification_v4"/name,value,32<<20))
    result=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
    need(set(mf)==set(auth["verification_files"])-{"MANIFEST.json"}
         and all(mf[name]==auth["verification_files"][name] for name in mf),"closed_verification_manifest_join")
    need(result["schema"]=="hepta.e96.post-install-verification-result.v1" and result["stage"]=="verify_install"
         and result["passed"] is True and result["first_error"] is None and not result["cleanup_errors"]
         and not result["observed"]["cleanup_errors"] and not result["denied_effects"]
         and result["source_manifest"]==C_PIN and result["runtime_qualification_completed"] is False
         and result["installation_calls"]==result["package_imports"]==0,"actual_closed_verification_only_stage")
    actual_H(result["archive_H"]); actual_H(result["creation_H"]); actual_H(result["prior_install_H"],1)
    need(result["creation_source_manifest"]==CREATION_PIN and result["creation_H"]==CREATION_H
         and result["prior_install_source_manifest"]==INSTALL_PIN
         and result["prior_install_H"]["job_id"]=="1a2aa2609eb-d253-20c3e"
         and result["prior_install_H"]["request_digest"]=="6e212f5628984ec32596f2269c3b1113468d22d5edd3e402949498c5e7fca070"
         and result["prior_install_status"]["outer_exit_code"]==1
         and result["prior_install_status"]["pip_return_code"]==0
         and result["prior_install_status"]["first_error"]["message"]=="one_wheel_RECORD",
         "C2_creation_C3_actual_failure_and_C4_verification_are_separate")
    need(result["installed_files"]==auth["verification_files"]["INSTALLED_FILES.json"]
         and result["record_check"]==auth["verification_files"]["RECORD_CHECK.json"]
         and saved["RECORD_CHECK.json"]["passed"] is True and len(saved["RECORD_CHECK.json"]["distributions"])==11,
         "whole_original_wheel_RECORD_evidence")
    archive_mf=original_json(stage,ARCHIVES/"MANIFEST.json",result["archive_files"]["MANIFEST.json"])
    archives={name:value for name,value in archive_mf.items() if name!="RESULT.json"}
    need(len(archives)==12 and all(Path(name).name==name and name.endswith(".whl") for name in archives),
         "original_twelve_complete_archives")
    runtime=original_json(stage,OLD/"RUNTIME.json",RUNTIME_PIN)
    extra=original_json(stage,OLD/"RUNTIME_EXTRA.json",EXTRA_PIN)
    files=saved["INSTALLED_FILES.json"]
    need(type(files) is dict and len(files)<=65536 and all(
         type(name) is str and not Path(name).is_absolute() and ".." not in Path(name).parts
         and type(value["bytes"]) is int and 0<=value["bytes"]<=512<<20
         and re.fullmatch("[0-9a-f]{64}",value["sha256"]) for name,value in files.items()),"closed_installed_file_table")
    old_site=Path(runtime["packages"]["numpy"]["files"][1]["path"]).parent.parent
    external=[{k:v[k] for k in ("bytes","sha256")} for v in extra["files"].values()
              if not Path(v["path"]).is_relative_to(old_site)]
    twice=list(files.values())+list(archives.values())+external+[runtime["libpython"]]
    future=twice+twice+[value for path,value in stage.originals]
    extra_bytes=stage.files.obs["reserved_bytes"]+sum(v["bytes"]+2 for v in future)+(64<<20)+(1<<20)
    extra_calls=stage.files.obs["read_calls"]+sum((v["bytes"]+1048575)//1048576+1 for v in future)+256
    extra_opens=stage.files.obs["opens"]+len(future)+32
    need(extra_bytes<=4<<30 and extra_calls<=131072 and extra_opens<=65536,"fixed_full_verification_budget_preflight")
    stage.result.update(source_manifest=mfpin,authorization=authpin,verification_H=auth["verification_H"],
        verification_files=auth["verification_files"],verification_source_manifest=C_PIN,
        prior_install_H=result["prior_install_H"],prior_install_files=result["prior_install_files"],
        prior_install_source_manifest=INSTALL_PIN,creation_source_manifest=CREATION_PIN,creation_H=CREATION_H,
        planned_verification_upper=dict(reserved_bytes=extra_bytes,
        read_calls=extra_calls,opens=extra_opens),old_runtime=RUNTIME_PIN,old_extra=EXTRA_PIN)
    records=module(stage,"recovery_record_check",MATERIALIZATION/"recovery_record_check.py",RECORD_PIN)
    current,metadata=records.installed_files(stage)
    need(current==files and metadata==result["installed_metadata"],"full_installed_epoch_unchanged")
    for name,value in files.items():
        stage.originals.append((VENV/name,value))
    for name,value in archives.items():
        stage.files.hashed(ARCHIVES/name,value)
        stage.originals.append((ARCHIVES/name,value))
    runtime_module=module(stage,"epoch_runtime",SOURCE/"epoch_runtime.py",manifest["files"]["epoch_runtime.py"])
    stage.runtime=runtime_module
    stage.result["installed_metadata"]=metadata
    return runtime_module,runtime,extra,files,manifest,previous


def readonly_guard(stage):
    import tempfile
    tempfile.tempdir=str(stage.output)
    stage.result["python_temporary_directory"]=str(stage.output)
    events=[]
    stage.result["denied_effects"]=events
    def audit(event,args):
        try:
            if event in ("socket.connect","socket.bind","socket.getaddrinfo","subprocess.Popen",
                         "os.system","os.exec","os.posix_spawn"):
                raise PermissionError("runtime_qualification_offline_no_child")
            paths=[]
            if event=="open" and isinstance(args[2],int) and args[2]&(
                    os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                if args[0] not in (1,2):
                    paths=[args[0]]
            elif event in ("os.remove","os.rmdir","os.mkdir","os.chmod","os.chown","os.utime","os.truncate"):
                paths=[args[0]]
            elif event in ("os.rename","os.link","os.symlink"):
                raise PermissionError("no_runtime_qualification_link_or_rename")
            for value in paths:
                path=Path(os.readlink("/proc/self/fd/"+str(value))) if isinstance(value,int) else Path(os.fsdecode(value))
                need(path.is_absolute() and path.resolve(strict=False).is_relative_to(stage.output)
                     and not any(p.startswith(".hepta") for p in path.parts),"qualification_only_new_output_writes")
        except BaseException as exc:
            events.append(dict(event=event,type=type(exc).__name__,message=str(exc)))
            raise
    sys.addaudithook(audit)


def main():
    stage=Epoch()
    try:
        runtime,old,extra,files,manifest,prior=admit(stage)
        readonly_guard(stage)
        profile=runtime.critical(stage,old,files)
        mapped_extra=runtime.pin703(stage,extra,files)
        stage.result.update(critical_profile=profile,extra_profile=mapped_extra)
        environment=runtime.finite_cases(stage,mapped_extra)
        paths={str(SOURCE/name) for name in manifest["files"] if name.endswith(".py")}
        paths|={str(MATERIALIZATION/name) for name in prior["files"] if name.endswith(".py")}
        loaded=runtime.loaded(stage,files,mapped_extra,paths)
        runtime.unchanged_mapping(profile); runtime.unchanged_mapping(mapped_extra)
        need(inventory(VENV,stage.check)==stage.result["installed_metadata"],"no_qualification_runtime_mutation")
        stage.result["runtime_epoch"]=stage.save("RUNTIME_EPOCH.json",profile)
        stage.result["runtime_extra"]=stage.save("RUNTIME_EXTRA.json",mapped_extra)
        stage.result["loaded_modules"]=stage.save("LOADED_MODULES.json",loaded)
        stage.result["numeric_environment"]=environment
        stage.result["synthetic_numeric_cases"]=9
        stage.result["scientific_endpoint_completed"]=False
        need(not any(row["event"] not in ("socket.connect","socket.bind","socket.getaddrinfo",
              "subprocess.Popen","os.system","os.exec","os.posix_spawn") for row in stage.result["denied_effects"]),
              "no_suppressed_runtime_mutation")
        stage.check()
    except BaseException as exc:
        stage.fail(exc)
    return stage.finish()


if __name__=="__main__":
    raise SystemExit(main())
