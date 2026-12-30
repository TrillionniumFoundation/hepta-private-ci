from pathlib import Path
import subprocess,json,hashlib,time
parent=Path("/var/tmp/hepta-rsi-1596-recovery/materializer-e3a")
root=parent.parent/"head-coordinate-511"
out=parent.parent/"head-coordinate-511-review";out.mkdir(exist_ok=True)
target="511b648473c7c4adf1e1a2b227de03ae0963ac9c"
assert not root.exists(),"new isolated workspace required"
commands=[]
def run(args,cwd=parent,label="command"):
 p=subprocess.run(args,cwd=cwd,capture_output=True)
 (out/(label+".stdout.txt")).write_bytes(p.stdout)
 (out/(label+".stderr.txt")).write_bytes(p.stderr)
 commands.append({"argv":args,"cwd":str(cwd),"exit_code":p.returncode})
 return p
if subprocess.run(["git","cat-file","-e",target+"^{commit}"],cwd=parent,capture_output=True).returncode:
 p=run(["git","fetch","--no-tags","origin",target],label="fetch");assert p.returncode==0
p=run(["git","worktree","add","--no-checkout","--detach",str(root),target],label="worktree");assert p.returncode==0
p=run(["git","sparse-checkout","set","--cone","codex-rs","docs","scripts"],cwd=root,label="sparse");assert p.returncode==0
assert subprocess.check_output(["git","ls-files","--stage"],cwd=root)==b""
p=run(["git","read-tree","-mu","HEAD"],cwd=root,label="initialize");assert p.returncode==0
assert subprocess.check_output(["git","status","--short"],cwd=root)==b""
base_paths=["codex-rs/hepta-intelligence/src/lib.rs","codex-rs/hepta-neuron/src/head_learning_contract.rs","codex-rs/hepta-neuron/src/cell_head.rs","codex-rs/hepta-neuron/src/cell_head_analysis.rs","codex-rs/hepta-intelligence/src/cell_head_candidate.rs","AGENTS.md"]
record={"base_commit":target,"workspace":str(root),"commands":commands,"status":"","source_blobs":{path:subprocess.check_output(["git","rev-parse","HEAD:"+path],cwd=root,text=True).strip() for path in base_paths}}
p=run(["rg","--files","codex-rs/hepta-neuron/src","-g","*codec*","-g","*decode*","-g","*cursor*"],cwd=root,label="decoder_styles")
record["codec_paths"]=p.stdout.decode().splitlines()
record["allocation_probe_exists"]=(root/"codex-rs/hepta-neuron/tests/plasticity_allocation_probe.rs").exists()
record["bazel_build_exists"]=(root/"codex-rs/hepta-neuron/BUILD.bazel").exists()
(out/"SETUP_RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
