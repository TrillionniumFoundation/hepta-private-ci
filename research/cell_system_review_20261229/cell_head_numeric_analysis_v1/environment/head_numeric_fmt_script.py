from pathlib import Path
import os,subprocess,time,json,hashlib,datetime,difflib,zipfile
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-numeric-76985")
review=Path("/var/tmp/hepta-rsi-1596-recovery/head-numeric-76985-review")
out=review/"fmt_v1";out.mkdir(exist_ok=False)
env=os.environ.copy();env.update({"PATH":"/home/qian-qi/.cargo/bin:"+env.get("PATH",""),"RUSTUP_TOOLCHAIN":"1.96.0"})
paths=["codex-rs/hepta-intelligence/src/cell_head_candidate_tests.rs","codex-rs/hepta-neuron/src/cell_head.rs","codex-rs/hepta-neuron/src/cell_head_analysis.rs","codex-rs/hepta-neuron/src/cell_head_analysis_tests.rs","codex-rs/hepta-neuron/src/lib.rs","codex-rs/hepta-neuron/src/shared_encoder.rs"]
before={p:(root/p).read_bytes() for p in paths}
command=["just","fmt"];start=time.monotonic()
with (out/"stdout.txt").open("wb") as stdout,(out/"stderr.txt").open("wb") as stderr:
 p=subprocess.run(command,cwd=root/"codex-rs",env=env,stdout=stdout,stderr=stderr)
record={"command":command,"cwd":str(root/"codex-rs"),"exit_code":p.returncode,"elapsed_seconds":time.monotonic()-start,"finished_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"files":{}}
for name in ["stdout.txt","stderr.txt"]:
 blob=(out/name).read_bytes();record["files"][name]={"size":len(blob),"sha256":hashlib.sha256(blob).hexdigest()}
status=subprocess.check_output(["git","status","--short"],cwd=root,text=True)
record["status"]=status
unexpected=[line[3:] for line in status.splitlines() if line[3:] not in paths]
record["unexpected_paths"]=unexpected
patch="".join("".join(difflib.unified_diff(before[path].decode().splitlines(True),(root/path).read_text().splitlines(True),fromfile="pre-format/"+path,tofile="final/"+path)) for path in paths)
(review/"post_test_format.patch").write_text(patch)
tested=zipfile.ZipFile(review/"full_tests_v1/TESTED_SOURCE.zip")
record["fix_source_change_paths"]=[path for path in paths if tested.read(path)!=before[path]]
fix_patch="".join("".join(difflib.unified_diff(tested.read(path).decode().splitlines(True),before[path].decode().splitlines(True),fromfile="tested/"+path,tofile="pre-format/"+path)) for path in paths)
(review/"post_test_fix.patch").write_text(fix_patch)
with zipfile.ZipFile(review/"FINAL_SOURCE.zip","w",zipfile.ZIP_DEFLATED) as final_zip:
 for path in paths:final_zip.writestr(path,(root/path).read_bytes())
record["final_sources"]=[{"path":path,"size":len((root/path).read_bytes()),"sha256":hashlib.sha256((root/path).read_bytes()).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len((root/path).read_bytes())).encode()+b"\0"+(root/path).read_bytes()).hexdigest()} for path in paths]
check=subprocess.run(["git","diff","--check"],cwd=root,capture_output=True)
(out/"diff_check.stdout.txt").write_bytes(check.stdout);(out/"diff_check.stderr.txt").write_bytes(check.stderr)
record["diff_check_exit_code"]=check.returncode
(out/"RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
assert p.returncode==0 and check.returncode==0 and not unexpected
