"""Read-only RECORD completion after the preserved C3 pip-success/checker-failure."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import time

BEGAN=time.monotonic()
SOURCE=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/materialization_review_v4")
C3_SOURCE=SOURCE.parent/"materialization_review_v3"
C3_PIN=dict(bytes=1213,sha256="52d065a9d8daf74bf5ad8a8e4cda64f50ce1dc6e28051ffb9ca9f803ec446208")
CREATION_PIN=dict(bytes=1710,sha256="4a26c41d1d502ff682727574dadc5ef2792b3fb674843542576c06b7ead5939f")
PARENT=SOURCE.parent/"source_review_v1"
PLAN_PIN=dict(bytes=6748,sha256="212dd4c3f4184e69dce7998c49420d0664ce9c506eeba2feecf55db1d7d49981")
LOCK_PIN=dict(bytes=12209,sha256="d56cee42bcd026b9e51840ddbdf45a0292048facf9a5fb69a135418695b6fe53")
ARCHIVE_PIN=dict(bytes=1786,sha256="1039e39b596a27206403de500ae87b807b799ccafb1d93377ca4dd0495046e17")
C3_FILES=json.loads('{"INSTALLED_FILES.json":{"bytes":2713630,"sha256":"9ea33b627e8857f942e1bed52e276591cc59240b08b144855577b7bafe817d46"},"PIP_REPORT.json":{"bytes":160959,"sha256":"8b5d79cfdb97a8746299789bf53abf7be9c5165b7a6cbcbf6302c2cd9fa1adba"},"RESULT.json":{"bytes":3447853,"sha256":"b61587ef2a3f435a0426882fc674ab27c4f8af7f47e8556a008a7c17d69a4cf7"},"requirements.txt":{"bytes":2561,"sha256":"7de0bd2cfe79e556a2a32e52397b41c4bb560781753801a33fc8e75e77d37385"},"MANIFEST.json":{"bytes":448,"sha256":"9018c4c9a10367521bfd4fe2e757ba799929c504005d791a3fd78a21ebb17e24"}}')


def bootstrap():
    if len(sys.argv)!=4 or sys.argv[1]!="verify_install" or not all(
            re.fullmatch("[0-9a-f]{64}",v) for v in sys.argv[2:]):
        raise ValueError("verification_source_authorization_arguments")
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
    module=importlib.util.module_from_spec(spec); sys.modules[spec.name]=module
    exec(compile(code,str(path),"exec"),module.__dict__)
    return manifest,raw,len(raw)+len(code)


MANIFEST,MANIFEST_RAW,BOOT_BYTES=bootstrap()
from recovery_install_io import ARCHIVES, ROOT, SITE, VENV, Stage, inventory, need, pin


def actual_H(h,code):
    need(type(h) is dict and set(h)=={"job_id","request_digest","exit_code","complete","durable",
         "terminal_confirmed","stdout_eof","stderr_eof"} and type(h["exit_code"]) is int and h["exit_code"]==code
         and type(h["job_id"]) is str and h["job_id"] and re.fullmatch("[0-9a-f]{64}",h["request_digest"])
         and all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")),
         "actual_prior_H_complete_with_preserved_exit")


def document(stage,path,value,cap=8<<20):
    raw=stage.original(path,value,cap)
    return json.loads(raw)


def module(stage,name,path,value):
    raw=stage.files.content(path,value)
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec); sys.modules[name]=obj
    exec(compile(raw,str(path),"exec"),obj.__dict__)
    return obj


def admission(stage):
    need(__debug__ and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
         "isolated_no_site_no_bytecode")
    need(sys.executable==str(VENV/"bin/python") and sys.prefix==sys.exec_prefix==str(VENV)
         and Path(__file__).resolve()==SOURCE/"verify_installed_runtime.py"
         and ROOT.resolve(strict=True)==ROOT and SOURCE.resolve(strict=True)==SOURCE,"fixed_verification_epoch")
    need(MANIFEST["schema"]=="hepta.e96.runtime-install-verification-source.v1"
         and len(MANIFEST["files"])<=16 and sum(v["bytes"] for v in MANIFEST["files"].values())<=256<<10,
         "bounded_verification_source_manifest")
    stage.original(SOURCE/"SOURCE_MANIFEST.json",pin(MANIFEST_RAW),65536)
    for name,value in MANIFEST["files"].items():
        need(Path(name).name==name,"source_leaf")
        stage.original(SOURCE/name,value)
    prior=document(stage,C3_SOURCE/"SOURCE_MANIFEST.json",C3_PIN,65536)
    for name,value in prior["files"].items():
        need(Path(name).name==name,"parent_source_leaf")
        stage.original(C3_SOURCE/name,value)
    authpath=ROOT/"VERIFY_INSTALL_V4_AUTHORIZATION.json"
    authpin=dict(bytes=authpath.lstat().st_size,sha256=sys.argv[3])
    auth=document(stage,authpath,authpin,65536)
    need(auth["schema"]=="hepta.e96.post-install-verification-authorization.v1"
         and auth["authorization_is_actual"] is True and auth["source_manifest_sha256"]==sys.argv[2]
         and auth["owned_root"]==str(ROOT) and auth["stage"]=="verify_install"
         and auth["idempotency_key"]=="ndu-e96-physical-runtime-verify-install-282018167c22-v4",
         "actual_new_verification_authorization")
    actual_H(auth["prior_install_H"],1)
    need(auth["prior_install_H"]["job_id"]=="1a2aa2609eb-d253-20c3e"
         and auth["prior_install_H"]["request_digest"]=="6e212f5628984ec32596f2269c3b1113468d22d5edd3e402949498c5e7fca070"
         and auth["prior_install_files"]==C3_FILES,"fixed_failed_C3_transport_and_artifacts")
    saved={}; raw_saved={}
    for name,value in C3_FILES.items():
        raw=stage.original(ROOT/"install_v3"/name,value)
        raw_saved[name]=raw
        saved[name]=raw if name=="requirements.txt" else json.loads(raw)
    previous=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
    need(set(mf)==set(C3_FILES)-{"MANIFEST.json"} and all(mf[n]==C3_FILES[n] for n in mf),
         "same_complete_failed_C3_manifest")
    need(previous["schema"]=="hepta.e96.offline-materialization-result.v1" and previous["stage"]=="install"
         and previous["passed"] is False and previous["source_manifest"]==C3_PIN
         and previous["pip_return_code"]==0 and previous["first_error"]["type"]=="ValueError"
         and previous["first_error"]["message"]=="one_wheel_RECORD" and not previous["cleanup_errors"]
         and not previous["observed"]["cleanup_errors"] and previous["originals_verified_after"]
         and "installed_metadata" not in previous and "record_check" not in previous
         and previous["installed_files"]==C3_FILES["INSTALLED_FILES.json"],"actual_installer_success_and_checker_failure")
    need(not any(row["event"] not in ("socket.connect","socket.bind","socket.getaddrinfo","subprocess.Popen",
         "os.system","os.exec","os.posix_spawn") for row in previous["mutation_guard"]["blocked_events"]),
         "no_suppressed_C3_file_mutation_rejection")
    actual_H(previous["archive_H"],0); actual_H(previous["venv_H"],0)
    need(previous["creation_source_manifest"]==CREATION_PIN,"same_actual_C2_creation_source")
    stage.result.update(source_manifest=pin(MANIFEST_RAW),authorization=authpin,prior_install_H=auth["prior_install_H"],
        prior_install_files=C3_FILES,prior_install_source_manifest=C3_PIN,
        prior_install_status=dict(outer_exit_code=1,pip_return_code=0,first_error=previous["first_error"],
                                 observed=previous["observed"],wall_before_result_seconds=previous["wall_before_result_seconds"],
                                 CPU_before_result_ns=previous["CPU_before_result_ns"]),
        creation_source_manifest=CREATION_PIN,creation_H=previous["venv_H"],creation_files=previous["venv_files"],
        archive_H=previous["archive_H"],archive_files=previous["archive_files"],
        bootstrap_read_calls=2,bootstrap_returned_bytes=BOOT_BYTES)
    return previous,saved,raw_saved


def fixed_archives(stage,previous):
    saved={name:document(stage,ARCHIVES/name,value) for name,value in previous["archive_files"].items()}
    need(set(saved)=={"RESULT.json","MANIFEST.json"},"two_original_archive_documents")
    result=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
    need(result["schema"]=="hepta.e96.segmented-runtime-complete.v1" and result["mode"]=="complete"
         and result["passed"] is True and result["first_error"] is None and not result["cleanup_errors"]
         and not result["observed"]["cleanup_errors"] and result["source_manifest"]==ARCHIVE_PIN
         and mf["RESULT.json"]==previous["archive_files"]["RESULT.json"],"same_actual_complete_archive_chain")
    plan=document(stage,PARENT/"ARTIFACT_PLAN.json",PLAN_PIN)
    lock=document(stage,ROOT/"metadata_v1/DEPENDENCY_LOCK.json",LOCK_PIN)
    need(lock["schema"]=="hepta.e96.runtime-fixed-wheel-lock.v1" and len(lock["wheels"])==9,
         "fixed_original_dependency_lock")
    packages=[dict(name="torch",version="2.14.0+cpu",**{k:plan["torch"][k] for k in ("filename","bytes","sha256")}),
              dict(name="numpy",version="2.3.5",**{k:plan["numpy"][k] for k in ("filename","bytes","sha256")})]
    for wanted,actual in zip(plan["dependencies"],lock["wheels"]):
        need(all(actual[k]==wanted[k] for k in ("name","version","filename")),"same_nine_fixed_dependencies")
        packages.append({k:actual[k] for k in ("name","version","filename","bytes","sha256")})
    installer=dict(filename=Path(plan["installer"]["path"]).name,**{k:plan["installer"][k] for k in ("bytes","sha256")})
    archives=packages+[installer]
    need(len(packages)==11 and len(archives)==12 and set(mf)=={"RESULT.json",*(v["filename"] for v in archives)}
         and set(result["archives"])=={v["filename"] for v in archives},"all_original_twelve_archives")
    for item in archives:
        value={k:item[k] for k in ("bytes","sha256")}
        need(mf[item["filename"]]==value and all(result["archives"][item["filename"]][k]==value[k] for k in value),
             "original_archive_pin")
        stage.files.hashed(ARCHIVES/item["filename"],value)
        stage.originals.append((ARCHIVES/item["filename"],value))
    stage.result.update(archive_source_manifest=ARCHIVE_PIN,archives_verified=len(archives),
                        installer_archive_verified_but_not_imported=installer)
    return packages


def original_base(stage,previous):
    need(set(previous["venv_files"])=={"RESULT.json","MANIFEST.json","VENV_FILES.json"},"three_creation_documents")
    saved={name:document(stage,ROOT/"venv_v1"/name,value) for name,value in previous["venv_files"].items()}
    creation=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
    need(set(mf)=={"RESULT.json","VENV_FILES.json"}
         and all(mf[n]==previous["venv_files"][n] for n in mf),"creation_manifest_join")
    need(creation["passed"] is True and creation["stage"]=="venv" and creation["first_error"] is None
         and not creation["cleanup_errors"] and not creation["observed"]["cleanup_errors"]
         and creation["source_manifest"]==CREATION_PIN and creation["archive_H"]==previous["archive_H"]
         and creation["archive_files"]==previous["archive_files"],"preserved_actual_C2_creation")
    return saved["VENV_FILES.json"]


def original_pip_report(report,packages,records):
    need(report["version"]=="1" and report["pip_version"]=="25.1.1" and len(report["install"])==11,
         "original_successful_pip_report")
    actual={records.canonical_name(row["metadata"]["name"]):row for row in report["install"]}
    need(set(actual)=={records.canonical_name(v["name"]) for v in packages},"same_original_eleven_installs")
    for item in packages:
        row=actual[records.canonical_name(item["name"])]
        need(row["metadata"]["version"]==item["version"] and row["requested"] is True
             and row["download_info"]["url"]==(ARCHIVES/item["filename"]).as_uri()
             and row["download_info"]["archive_info"]["hashes"]["sha256"]==item["sha256"],
             "original_report_exact_local_wheel")


def old_venv_projection(previous):
    owned=previous["owned_before_result"]
    files={name[5:]:value for name,value in owned["files"].items() if name.startswith("venv/")}
    aliases={name[5:]:value for name,value in owned["links"].items() if name.startswith("venv/")}
    need(files and aliases=={"lib64":"lib"} and all(not Path(n).is_absolute()
         and ".." not in Path(n).parts for n in files),"actual_C3_venv_metadata_projection")
    return dict(files=files,links=aliases,bytes=sum(v["bytes"] for v in files.values()))


def verify(stage,previous,saved,raw_saved,packages,records,base):
    before=inventory(VENV,stage.check)
    projected=old_venv_projection(previous)
    need(all(before[k]==projected[k] for k in ("files","links","bytes")),
         "same_actual_C3_venv_natural_metadata")
    files,metadata=records.installed_files(stage)
    need(files==saved["INSTALLED_FILES.json"] and metadata==before,"full_current_bytes_equal_saved_C3_install")
    for name,value in files.items():
        stage.originals.append((VENV/name,value))
    stage.result["installed_metadata"]=metadata
    stage.result["installed_metadata_origin"]=dict(path="install_v3/RESULT.json",field="owned_before_result",
        prefix="venv/",prior_has_installed_metadata_field=False,
        comparison=["files","links","bytes"],entries_source="Current verification-only initial inventory, unchanged after full SHA.")
    stage.result["installed_files"]=stage.save_raw("INSTALLED_FILES.json",raw_saved["INSTALLED_FILES.json"])
    original_pip_report(saved["PIP_REPORT.json"],packages,records)
    result=records.validate_records(stage,packages,files,base)
    stage.result["record_check"]=stage.save("RECORD_CHECK.json",result)
    need(inventory(VENV,stage.check)==metadata,"no_verification_runtime_mutation")
    stage.result["verification_scope"]="All original top-level wheel RECORDs, nested vendor records as ordinary payloads, installed RECORDs, original C2 base, complete current installed SHA and natural metadata."


def restrict_readonly(stage):
    events=[]
    stage.result["denied_effects"]=events
    def audit(event,args):
        try:
            if event in ("socket.connect","socket.bind","socket.getaddrinfo","subprocess.Popen",
                         "os.system","os.exec","os.posix_spawn"):
                raise PermissionError("verification_no_network_or_child")
            paths=[]
            if event=="open" and isinstance(args[2],int) and args[2]&(
                    os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                if args[0] not in (1,2):
                    paths=[args[0]]
            elif event in ("os.remove","os.rmdir","os.mkdir","os.chmod","os.chown","os.utime","os.truncate"):
                paths=[args[0]]
            elif event in ("os.rename","os.link","os.symlink"):
                raise PermissionError("verification_no_link_or_rename")
            for value in paths:
                path=Path(os.readlink("/proc/self/fd/"+str(value))) if isinstance(value,int) else Path(os.fsdecode(value))
                need(path.is_absolute() and path.resolve(strict=False).is_relative_to(stage.output)
                     and not any(p.startswith(".hepta") for p in path.parts),"verification_only_new_output_writes")
        except BaseException as exc:
            events.append(dict(event=event,type=type(exc).__name__,message=str(exc)))
            raise
    sys.addaudithook(audit)


def main():
    stage=Stage("verify_install",BEGAN)
    stage.result.update(installation_calls=0,package_imports=0,runtime_qualification_completed=False,
                        prior_failed_install_preserved=True,temporary_directory_created=False)
    try:
        restrict_readonly(stage)
        previous,saved,raw_saved=admission(stage)
        owned=inventory(ROOT,stage.check)
        need(owned["bytes"]+(64<<20)<=4<<30 and owned["entries"]+16<=65536,"same_root_cap_with_final_metadata_headroom")
        records=module(stage,"recovery_record_check",SOURCE/"recovery_record_check.py",
                       MANIFEST["files"]["recovery_record_check.py"])
        packages=fixed_archives(stage,previous)
        base=original_base(stage,previous)
        verify(stage,previous,saved,raw_saved,packages,records,base)
        need(not stage.result["denied_effects"] and not any(n=="pip" or n.startswith("pip.")
             or n=="numpy" or n.startswith("numpy.") or n=="torch" or n.startswith("torch.") for n in sys.modules),
             "no_installer_or_scientific_import_or_suppressed_effect")
        stage.check()
    except BaseException as exc:
        stage.fail(exc)
    return stage.finish()


if __name__=="__main__":
    raise SystemExit(main())
