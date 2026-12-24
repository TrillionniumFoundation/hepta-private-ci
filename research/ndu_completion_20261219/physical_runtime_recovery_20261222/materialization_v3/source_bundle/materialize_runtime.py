"""One explicit install successor, reusing the exact actual C2-created empty venv."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import runpy
import sys
import time

BEGAN=time.monotonic()
SOURCE=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/materialization_review_v3")
CREATION_SOURCE_PIN=dict(bytes=1710,sha256="4a26c41d1d502ff682727574dadc5ef2792b3fb674843542576c06b7ead5939f")
PARENT=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/source_review_v1")
PLAN_PIN=dict(bytes=6748,sha256="212dd4c3f4184e69dce7998c49420d0664ce9c506eeba2feecf55db1d7d49981")
ARCHIVE_SOURCE_PIN=dict(bytes=1786,sha256="1039e39b596a27206403de500ae87b807b799ccafb1d93377ca4dd0495046e17")
LOCK_PIN=dict(bytes=12209,sha256="d56cee42bcd026b9e51840ddbdf45a0292048facf9a5fb69a135418695b6fe53")


def bootstrap():
    if len(sys.argv)!=4 or sys.argv[1]!="install" or not all(
            re.fullmatch("[0-9a-f]{64}",v) for v in sys.argv[2:]):
        raise ValueError("phase_source_authorization_arguments")
    path=SOURCE/"SOURCE_MANIFEST.json"
    with path.open("rb") as stream:
        raw=stream.read(65537)
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=sys.argv[2]:
        raise ValueError("bootstrap_manifest")
    manifest=json.loads(raw)
    item=manifest["files"]["recovery_install_io.py"]
    path=SOURCE/"recovery_install_io.py"
    with path.open("rb") as stream:
        code=stream.read(32769)
    if len(code)!=item["bytes"] or len(code)>32768 or hashlib.sha256(code).hexdigest()!=item["sha256"]:
        raise ValueError("bootstrap_IO_pin")
    spec=importlib.util.spec_from_file_location("recovery_install_io",path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    exec(compile(code,str(path),"exec"),module.__dict__)
    return module,manifest,raw,len(raw)+len(code)


io,MANIFEST,MANIFEST_RAW,BOOT_BYTES=bootstrap()
from recovery_install_io import ARCHIVES, ROOT, SITE, VENV, Stage, inventory, need, pin


def exact_H(h,expected_exit=0):
    need(type(h) is dict and set(h)=={"job_id","request_digest","exit_code","complete","durable",
         "terminal_confirmed","stdout_eof","stderr_eof"},"eight_actual_H_fields")
    need(type(h["job_id"]) is str and h["job_id"] and re.fullmatch("[0-9a-f]{64}",h["request_digest"])
         and type(h["exit_code"]) is int and h["exit_code"]==expected_exit
         and all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")),
         "prior_actual_H_success")

def admit(stage):
    need(__debug__ and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
         "isolated_no_site_no_bytecode")
    expected=VENV/"bin/python"
    need(sys.executable==str(expected) and Path(__file__).resolve()==SOURCE/"materialize_runtime.py"
         and ROOT.resolve(strict=True)==ROOT and SOURCE.resolve(strict=True)==SOURCE,"fixed_entry_epoch")
    need(MANIFEST["schema"]=="hepta.e96.runtime-offline-materialization-source.v1"
         and len(MANIFEST["files"])<=16 and sum(v["bytes"] for v in MANIFEST["files"].values())<=256<<10,
         "fixed_source_manifest_shape")
    stage.original(SOURCE/"SOURCE_MANIFEST.json",pin(MANIFEST_RAW),65536)
    for name,value in MANIFEST["files"].items():
        need(Path(name).name==name,"source_leaf")
        stage.original(SOURCE/name,value)
    authpath=ROOT/"INSTALL_V3_AUTHORIZATION.json"
    authpin=dict(bytes=authpath.lstat().st_size,sha256=sys.argv[3])
    auth=json.loads(stage.original(authpath,authpin,65536))
    need(auth["schema"]=="hepta.e96.offline-install-successor-authorization.v1"
         and auth["stage"]==stage.name and auth["source_manifest_sha256"]==sys.argv[2]
         and auth["owned_root"]==str(ROOT) and auth["authorization_is_actual"] is True
         and auth["idempotency_key"]=="ndu-e96-physical-runtime-install-282018167c22-v3",
         "actual_fixed_stage_authorization")
    exact_H(auth["archive_H"])
    saved={}
    need(set(auth["archive_files"])=={"RESULT.json","MANIFEST.json"},"two_closed_archive_metadata")
    for name,value in auth["archive_files"].items():
        saved[name]=json.loads(stage.original(ARCHIVES/name,value))
    result=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
    need(result["passed"] is True and result["first_error"] is None and not result["cleanup_errors"]
         and not result["observed"]["cleanup_errors"]
         and result["observed"]["HTTP_completed"]==result["observed"]["HTTP_attempted"]==9
         and result["schema"]=="hepta.e96.segmented-runtime-complete.v1" and result["mode"]=="complete"
         and result["source_manifest"]==ARCHIVE_SOURCE_PIN
         and mf["RESULT.json"]==auth["archive_files"]["RESULT.json"],"complete_archive_stage")
    plan=json.loads(stage.original(PARENT/"ARTIFACT_PLAN.json",PLAN_PIN))
    lock=json.loads(stage.original(ROOT/"metadata_v1/DEPENDENCY_LOCK.json",LOCK_PIN))
    need(lock["schema"]=="hepta.e96.runtime-fixed-wheel-lock.v1" and len(lock["wheels"])==9,"fixed_dependency_lock")
    packages=[dict(name="torch",version="2.14.0+cpu",**{k:plan["torch"][k] for k in ("filename","bytes","sha256")}),
              dict(name="numpy",version="2.3.5",**{k:plan["numpy"][k] for k in ("filename","bytes","sha256")})]
    for wanted,actual in zip(plan["dependencies"],lock["wheels"]):
        need(all(actual[k]==wanted[k] for k in ("name","version","filename")),"exact_old_dependency_version")
        packages.append({k:actual[k] for k in ("name","version","filename","bytes","sha256")})
    installer=dict(filename=Path(plan["installer"]["path"]).name,
                   **{k:plan["installer"][k] for k in ("bytes","sha256")})
    archives=packages+[installer]
    need(set(mf)=={"RESULT.json",*(v["filename"] for v in archives)},"exact_twelve_archives_and_RESULT")
    need(set(result["archives"])=={v["filename"] for v in archives},"archive_result_closed_set")
    for item in archives:
        value={k:item[k] for k in ("bytes","sha256")}
        need(mf[item["filename"]]==value
             and all(result["archives"][item["filename"]][k]==value[k] for k in value),"fixed_archive_pin")
        if stage.name=="install":
            stage.files.hashed(ARCHIVES/item["filename"],value)
            stage.originals.append((ARCHIVES/item["filename"],value))
    expanded=result["observed"]["ZIP_declared_uncompressed_bytes"]
    need(type(expanded) is int and 0<expanded<=2<<30
         and 2*expanded+inventory(ROOT,stage.check)["bytes"]+(128<<20)<=4<<30,"install_peak_includes_retained_files")
    interpreter={k:plan["interpreter"][k] for k in ("bytes","sha256")}
    stage.files.hashed(expected,interpreter)
    stage.originals.append((expected,interpreter))
    stage.result.update(source_manifest=pin(MANIFEST_RAW),authorization=authpin,archive_H=auth["archive_H"],
        archive_files=auth["archive_files"],archive_source_manifest=ARCHIVE_SOURCE_PIN,
        bootstrap_read_bytes=BOOT_BYTES,bootstrap_read_calls=2,declared_expanded_bytes=expanded)
    return auth,plan,packages,installer

def restrict_mutations(stage):
    allowed=(VENV,stage.output,ROOT/"tmp_install_v3")
    events=dict(write_events=0,blocked_events=[])
    def local(path,dir_fd=None):
        if isinstance(path,int):
            if path in (1,2):
                return
            path=Path(os.readlink("/proc/self/fd/"+str(path)))
        else:
            path=Path(os.fsdecode(path))
            if not path.is_absolute():
                base=Path.cwd() if dir_fd in (None,-1) else Path(os.readlink("/proc/self/fd/"+str(dir_fd)))
                path=base/path
        resolved=path.resolve(strict=False)
        need(any(resolved==p or resolved.is_relative_to(p) for p in allowed),"write_only_new_stage_paths")
        need(not any(p.startswith(".hepta") for p in path.parts),"no_tool_control_mutation")
    def audit(event,args):
        try:
            if event in ("socket.connect","socket.bind","socket.getaddrinfo","subprocess.Popen",
                         "os.system","os.exec","os.posix_spawn"):
                raise PermissionError("offline_no_network_or_child_process")
            if event=="open":
                path,mode,flags=args
                if isinstance(flags,int) and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                    local(path); events["write_events"]+=1
            elif event in ("os.remove","os.rmdir","os.mkdir","os.chmod","os.chown","os.utime","os.truncate"):
                fd=args[-1] if event in ("os.remove","os.rmdir","os.mkdir","os.chmod","os.chown") else None
                local(args[0],fd); events["write_events"]+=1
            elif event in ("os.rename","os.link"):
                local(args[0],args[2]); local(args[1],args[3]); events["write_events"]+=1
            elif event=="os.symlink":
                need(args[0]=="lib" and Path(args[1])==VENV/"lib64","one_venv_library_alias")
                local(args[1],args[2]); events["write_events"]+=1
        except BaseException as exc:
            events["blocked_events"].append(dict(event=event,type=type(exc).__name__,message=str(exc)))
            raise
    sys.addaudithook(audit)
    stage.result["mutation_guard"]=events

def load_records(stage):
    path=SOURCE/"recovery_record_check.py"
    raw=stage.files.content(path,MANIFEST["files"][path.name])
    spec=importlib.util.spec_from_file_location("recovery_record_check",path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return module


def admit_venv(stage,auth,records):
    exact_H(auth["venv_H"])
    need(set(auth["venv_files"])=={"RESULT.json","MANIFEST.json","VENV_FILES.json"},"three_closed_venv_inputs")
    saved={}
    for name,value in auth["venv_files"].items():
        saved[name]=json.loads(stage.original(ROOT/"venv_v1"/name,value))
    previous=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
    need(set(mf)=={"RESULT.json","VENV_FILES.json"}
         and all(mf[k]==auth["venv_files"][k] for k in mf),"created_venv_manifest_join")
    need(previous["passed"] is True and previous["stage"]=="venv"
         and previous["first_error"] is None and not previous["cleanup_errors"]
         and not previous["observed"]["cleanup_errors"] and previous["source_manifest"]==CREATION_SOURCE_PIN
         and previous["archive_H"]==auth["archive_H"] and previous["archive_files"]==auth["archive_files"],
         "same_closed_creation_stage")
    need(sys.prefix==sys.exec_prefix==str(VENV) and SITE.is_dir() and not any(SITE.iterdir()),
         "exact_new_empty_venv_prefix_under_no_site")
    files,metadata=records.installed_files(stage)
    need(files==saved["VENV_FILES.json"] and metadata==previous["created_venv"],"unchanged_empty_venv")
    stage.result.update(venv_H=auth["venv_H"],venv_files=auth["venv_files"])
    return files

def prior_failed_install(stage,auth):
    exact_H(auth["failed_install_H"],1)
    need(auth["failed_install_H"]["job_id"]=="1a2aa192a61-d253-20ab3"
         and auth["failed_install_H"]["request_digest"]=="38d704f55e90a5df74c5297b916883641fdf1dfb1faf054c7c970fe462db42da",
         "original_failed_install_transport")
    expected={"RESULT.json":dict(bytes=24669,sha256="58f1c148c904803a8e8ff266f88c3ed39bb12187b65adc1133f3edecaed63de4"),
              "MANIFEST.json":dict(bytes=218,sha256="6432d64f04e1717b9fe47d75f2377eb9f92c10efd612e14c4d18bd53420e8291")}
    need(auth["failed_install_files"]==expected,"fixed_failed_install_metadata")
    saved={name:json.loads(stage.original(ROOT/"install_v1"/name,value))
           for name,value in expected.items()}
    previous=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
    need(set(mf)=={"RESULT.json","requirements.txt"} and mf["RESULT.json"]==expected["RESULT.json"]
         and previous["passed"] is False and previous["stage"]=="install"
         and previous["source_manifest"]==CREATION_SOURCE_PIN and previous["pip_return_code"]==2
         and previous["venv_H"]==auth["venv_H"] and previous["venv_files"]==auth["venv_files"]
         and previous["archive_H"]==auth["archive_H"] and previous["archive_files"]==auth["archive_files"],
         "preserved_same_failed_install_and_base")
    stage.original(ROOT/"install_v1/requirements.txt",mf["requirements.txt"],65536)
    stage.result.update(prior_failed_install_H=auth["failed_install_H"],prior_failed_install_files=expected,
                        creation_source_manifest=CREATION_SOURCE_PIN)


def configure_installer_platform(stage,installer):
    wheel=str(ARCHIVES/installer["filename"])
    package=importlib.import_module("pip._vendor.distro")
    module=importlib.import_module("pip._vendor.distro.distro")
    need(package.__file__==wheel+"/pip/_vendor/distro/__init__.py"
         and module.__file__==wheel+"/pip/_vendor/distro/distro.py"
         and package.LinuxDistribution is module.LinuxDistribution
         and all(getattr(package,n) is getattr(module,n) for n in ("name","version","codename")),
         "fixed_wheel_platform_metadata_module")
    configured=module.LinuxDistribution(include_lsb=False,include_uname=False,include_oslevel=False)
    need(all(getattr(configured,n) is False for n in ("include_lsb","include_uname","include_oslevel")),
         "no_external_platform_metadata_sources")
    module._distro=configured
    stage.result["installer_platform_configuration"]=dict(module_file=module.__file__,
        include_lsb=False,include_uname=False,include_oslevel=False,wheel_source_bytes_unchanged=True,
        scope="This installer process only; original filesystem metadata remains available; no command or audit permission added.")
    return module,configured


def install_wheels(stage,auth,packages,installer,records):
    prior_failed_install(stage,auth)
    base=admit_venv(stage,auth,records)
    temporary=ROOT/"tmp_install_v3"
    temporary.mkdir(exist_ok=False)
    removed=sorted(k for k in os.environ if k.startswith("PIP_"))
    for key in removed:
        del os.environ[key]
    os.environ["PIP_CONFIG_FILE"]=os.devnull
    os.environ["TMPDIR"]=str(temporary)
    import tempfile
    tempfile.tempdir=str(temporary)
    stage.result["installer_environment"]=dict(removed_key_names=removed,PIP_CONFIG_FILE=os.devnull,
                                               TMPDIR=str(temporary),inherited_values_not_published=True)
    requirements="\n".join((ARCHIVES/item["filename"]).as_uri()+" --hash=sha256:"+item["sha256"]
                           for item in packages)+"\n"
    path=stage.output/"requirements.txt"
    stage.save_raw(path.name,requirements.encode())
    argv=["pip","--isolated","install","--no-index","--no-deps","--require-hashes",
          "--only-binary=:all:","--no-cache-dir","--no-compile","--disable-pip-version-check",
          "--no-input","--prefix",str(VENV),"--report",str(stage.output/"PIP_REPORT.json"),"-r",str(path)]
    stage.result["pip_argv"]=argv
    stage.result["pip_archive"]={k:installer[k] for k in ("filename","bytes","sha256")}
    need(not any(name=="pip" or name.startswith("pip.") for name in sys.modules),"no_inherited_pip_module")
    old_argv=sys.argv[:]; old_path=sys.path[:]
    code=None
    try:
        sys.argv=argv
        sys.path.insert(0,str(ARCHIVES/installer["filename"]))
        platform_module,platform_instance=configure_installer_platform(stage,installer)
        try:
            runpy.run_module("pip",run_name="__main__",alter_sys=True)
            code=0
        except SystemExit as exc:
            code=exc.code
        finally:
            stage.result["pip_return_code"]=code
    finally:
        sys.argv=old_argv
        sys.path[:]=old_path
        if (stage.output/"PIP_REPORT.json").exists():
            stage.written.add("PIP_REPORT.json")
    stage.check()
    need(type(code) is int and code==0,"actual_pip_exit_zero")
    need(platform_module._distro is platform_instance and all(getattr(platform_instance,n) is False
         for n in ("include_lsb","include_uname","include_oslevel")),"fixed_platform_configuration_after_pip")
    need(getattr(sys.modules.get("pip"),"__file__",None)==str(ARCHIVES/installer["filename"])+"/pip/__init__.py",
         "loaded_installer_is_fixed_wheel")
    need("numpy" not in sys.modules and "torch" not in sys.modules,"installation_not_numeric_qualification")
    report_raw=stage.files.content(stage.output/"PIP_REPORT.json",cap=8<<20)
    stage.expected_outputs["PIP_REPORT.json"]=pin(report_raw)
    report=json.loads(report_raw)
    need(report["version"]=="1" and report["pip_version"]=="25.1.1"
         and len(report["install"])==11,"fixed_pip_report_shape")
    actual={records.canonical_name(row["metadata"]["name"]):row for row in report["install"]}
    need(set(actual)=={records.canonical_name(v["name"]) for v in packages},"report_exact_eleven_names")
    for item in packages:
        row=actual[records.canonical_name(item["name"])]
        need(row["metadata"]["version"]==item["version"] and row["requested"] is True
             and row["download_info"]["url"]==(ARCHIVES/item["filename"]).as_uri()
             and row["download_info"]["archive_info"]["hashes"]["sha256"]==item["sha256"],
             "report_exact_local_wheel_and_hash")
    files,metadata=records.installed_files(stage)
    stage.result["installed_files"]=stage.save("INSTALLED_FILES.json",files)
    check=records.validate_records(stage,packages,files,base)
    stage.result["record_check"]=stage.save("RECORD_CHECK.json",check)
    stage.result["installed_metadata"]=metadata
    stage.result["runtime_qualification_completed"]=False


def main():
    stage=Stage(sys.argv[1],BEGAN)
    try:
        auth,plan,packages,installer=admit(stage)
        restrict_mutations(stage)
        records=load_records(stage)
        install_wheels(stage,auth,packages,installer,records)
        need(not any(v["event"] not in ("socket.connect","socket.bind","socket.getaddrinfo",
                 "subprocess.Popen","os.system","os.exec","os.posix_spawn")
                 for v in stage.result["mutation_guard"]["blocked_events"]),"no_suppressed_file_mutation_rejection")
        stage.check()
    except BaseException as exc:
        stage.fail(exc)
    return stage.finish()


if __name__=="__main__":
    raise SystemExit(main())
