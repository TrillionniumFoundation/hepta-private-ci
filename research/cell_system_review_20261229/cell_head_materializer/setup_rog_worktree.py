import subprocess,json,time
from pathlib import Path
parent=Path("/var/tmp/hepta-rsi-1596-recovery/owner-cell-db722")
root=parent.parent/"materializer-e3a"
out=parent.parent/"materializer-e3a-review";out.mkdir(exist_ok=True)
target="e3a50300889b060d951a11b6919aeb951e90e157"
start=time.monotonic()
record={"target":target,"workspace":str(root),"previous_workspace_untouched":str(parent)}
exists=subprocess.run(["git","cat-file","-e",target+"^{commit}"],cwd=parent,capture_output=True)
if exists.returncode:
 p=subprocess.run(["git","fetch","--no-tags","origin",target],cwd=parent,capture_output=True,timeout=180)
 (out/"fetch.stdout.txt").write_bytes(p.stdout);(out/"fetch.stderr.txt").write_bytes(p.stderr)
 record["fetch_exit_code"]=p.returncode
 if p.returncode:
  (out/"SETUP_RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
  print(json.dumps(record));raise SystemExit(p.returncode)
if not root.exists():
 p=subprocess.run(["git","worktree","add","--no-checkout","--detach",str(root),target],cwd=parent,capture_output=True)
 (out/"worktree.stdout.txt").write_bytes(p.stdout);(out/"worktree.stderr.txt").write_bytes(p.stderr)
 record["worktree_exit_code"]=p.returncode
 if p.returncode:
  (out/"SETUP_RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
  print(json.dumps(record));raise SystemExit(p.returncode)
p=subprocess.run(["git","sparse-checkout","set","--cone","codex-rs","docs","scripts"],cwd=root,capture_output=True)
(out/"sparse.stdout.txt").write_bytes(p.stdout);(out/"sparse.stderr.txt").write_bytes(p.stderr)
record["sparse_exit_code"]=p.returncode
assert p.returncode==0
record["head"]=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
record["status"]=subprocess.check_output(["git","status","--short"],cwd=root,text=True)
assert record["head"]==target and record["status"]==""
assert (root/"codex-rs/hepta-neuron/src/cell_head.rs").is_file()
cmd=["rg","-n","CellHead.*(Parameter|Address|Layout|Payload)|Parameter.*CellHead|canonical_cell_head|weights_q24|ParameterDeltaV2|lower_bound|upper_bound","codex-rs/hepta-neuron/src","codex-rs/hepta-intelligence/src","codex-rs/hepta-plasticity/src"]
p=subprocess.run(cmd,cwd=root,capture_output=True,text=True)
(out/"PARAMETER_SEARCH.txt").write_text(p.stdout)
record["search_command"]=cmd;record["search_exit_code"]=p.returncode;record["search_lines"]=len(p.stdout.splitlines())
record["elapsed_seconds"]=time.monotonic()-start
(out/"SETUP_RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record),flush=True)
