"""Archive two actual native fixture qualifications, including earlier failures."""
import base64, hashlib, io, json, os, resource, shutil, subprocess, sys, tarfile, time, urllib.request, zipfile
from pathlib import Path, PurePosixPath
started=time.perf_counter(); before=resource.getrusage(resource.RUSAGE_SELF)
payload=json.load(sys.stdin); url=payload.pop("download_url")
root=Path("/tmp/hepta-calibrated-native-evidence-desktop-d965")
root.mkdir(exist_ok=False); files=root/"payload"; files.mkdir()
def sha(raw): return hashlib.sha256(raw).hexdigest()
def need(ok,msg):
    if not ok: raise ValueError(msg)
def put(name,raw):
    rel=PurePosixPath(name)
    need(not rel.is_absolute() and ".." not in rel.parts and "\\" not in name,"path")
    path=files.joinpath(*rel.parts); path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as s: s.write(raw)
def read(path): return json.loads(path.read_bytes())
for name,text in payload["preserved_texts"].items(): put(name,text.encode())
origin=Path("/tmp/hepta-calibrated-native-desktop-d965")
for path in sorted(origin.glob("*")):
    if path.is_file() and (path.name.endswith(".log") or path.suffix==".json"):
        put("desktop/outer/"+path.name,path.read_bytes())
for path in sorted((origin/"EXECUTION-v2").rglob("*")):
    need(not path.is_symlink(),"desktop symlink")
    if path.is_file(): put("desktop/EXECUTION/"+str(path.relative_to(origin/"EXECUTION-v2")),path.read_bytes())
tick=time.perf_counter()
with urllib.request.urlopen(url,timeout=60) as response: raw=response.read(2*1024*1024)
download_seconds=time.perf_counter()-tick
need(len(raw)==38816 and sha(raw)=="1ea812c2d2d25b05093e3d6e1c7082279b93fbcd0c45ab1bc18481f1a30b0582","CI original ZIP pin")
put("CI_ORIGINAL.zip",raw)
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    entries=archive.infolist()
    need(len(entries)<=100 and len({x.filename for x in entries})==len(entries),"CI count")
    need(sum(x.file_size for x in entries)<=4*1024*1024,"CI expansion")
    for item in entries:
        need(not item.is_dir() and ((item.external_attr>>16)&0o170000)!=0o120000,"CI file type")
        put("ci/EXECUTION/"+item.filename,archive.read(item))
def verify_execution(kind,expected_manifest):
    base=files/kind/"EXECUTION"; mraw=(base/"MANIFEST.json").read_bytes(); need(sha(mraw)==expected_manifest,"execution manifest")
    manifest=json.loads(mraw)
    present={str(p.relative_to(base)) for p in base.rglob("*") if p.is_file()}
    need(present==set(manifest)|{"MANIFEST.json"},"execution coverage")
    for name,pin in manifest.items():
        data=(base/name).read_bytes(); need(len(data)==pin["bytes"] and sha(data)==pin["sha256"],"entry "+name)
    result=read(base/"EXECUTION.json")
    need(result["status"]=="passed" and not result["public_data_read"] and not result["final_source_read"] and not result["tests_after_fix_or_format"],"qualification outcome")
    commands=result["commands"]; need([x["name"] for x in commands]==["example-controls","crate-tests","release-build","old-command-nongrid","new-command-out-of-range","scoped-fix","final-format","diff-check"],"command sequence")
    need(all(x["exit_code"]==x["expected_exit_code"] for x in commands),"command exits")
    need("7 tests run: 7 passed, 0 skipped" in (base/"logs/example-controls.log").read_text(),"actual 7")
    need("239 tests run: 239 passed, 0 skipped" in (base/"logs/crate-tests.log").read_text(),"actual 239")
    for name,reason in (("old-command-nongrid","route outside frozen protocol"),("new-command-out-of-range","route outside calibrated protocol")):
        need(reason in (base/"logs"/(name+".log")).read_text(),"specific CLI refusal")
        need(not (base/name/"RESULT.json").exists(),"refused result")
    source=read(base/"SOURCE.json");need(source["commit"]=="ab5d15b93dc148e6afac88d36c9c52d0d5dca3db","source")
    return dict(manifest_sha256=sha(mraw),manifest_entries=len(manifest),commands=commands,wall_seconds=result["complete_wall_seconds"],binary=read(base/"BINARY.json"))
desktop=verify_execution("desktop","a7d2daf39c7ccc6a37cfa1f37cc7fac872174f82616f9c01c49af67ea0476234")
ci=verify_execution("ci","d64bf771706156996d6f8d5875943467e7c59d510b10467bbf69bd480f5c40f9")
source=read(files/"desktop/EXECUTION/SOURCE.json")
repo=origin/"source-direct"
need(subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip()==source["commit"],"source checkout identity")
for name,pin in source["files"].items():
    data=subprocess.check_output(["git","show",source["commit"]+":"+name],cwd=repo)
    need(sha(data)==pin,"pinned source "+name); put("source-before-tools/"+name,data)
for name in ("digits_kernel_router.rs","calibrated_tests.rs"):
    left=(files/"desktop/EXECUTION/SOURCE_AFTER_TOOLS"/name).read_bytes()
    right=(files/"ci/EXECUTION/SOURCE_AFTER_TOOLS"/name).read_bytes()
    need(left==right,"formatter cross-host bytes")
binary=(repo/"codex-rs/target/release/examples/digits_kernel_router").read_bytes()
need(len(binary)==desktop["binary"]["bytes"] and sha(binary)==desktop["binary"]["sha256"],"actual local executable")
put("binaries/desktop-digits_kernel_router",binary)
report=dict(schema="hepta.calibrated-native.cross-host-readback.v1",status="passed",source_commit=source["commit"],post_format_commit="af4784cdbdc057e9664c48dc3033f961f758d154",desktop=desktop,ci=ci,actual_tests_per_execution=dict(example=7,crate=239,skipped=0),post_format_sources_exact=True,source_files_pinned=len(source["files"]),actual_desktop_elf_copied=True,ci_elf_retained=False,ci_zip=dict(bytes=len(raw),sha256=sha(raw),members=len(entries),artifact_id=15446336720),download_wall_seconds=download_seconds,public_data_read=False,final_source_read=False,native_models_reexecuted=False)
put("CROSS_HOST_READBACK.json",(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
manifest={str(p.relative_to(files)):dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in sorted(files.rglob("*")) if p.is_file()}
mraw=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode();put("MANIFEST.json",mraw)
archive=root/"complete-calibrated-native-evidence.tar.xz"
with tarfile.open(archive,"w:xz",preset=6) as tar:
    for path in sorted(files.rglob("*")):
        if path.is_file():
            data=path.read_bytes(); info=tarfile.TarInfo(str(path.relative_to(files))); info.size=len(data); info.mode=0o644;info.mtime=0
            tar.addfile(info,io.BytesIO(data))
result=dict(schema="hepta.calibrated-native.evidence-package.v1",archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive.read_bytes()),manifest_sha256=sha(mraw),manifest_entries=len(manifest),tar_members=len(manifest)+1,uncompressed_bytes=sum(x["bytes"] for x in manifest.values())+len(mraw),complete_wall_seconds=time.perf_counter()-started,cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime-before.ru_utime-before.ru_stime,public_data_read=False,final_source_read=False,native_models_reexecuted=False)
(root/"PACKAGING.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps(result),flush=True)
print(json.dumps(report),flush=True)
