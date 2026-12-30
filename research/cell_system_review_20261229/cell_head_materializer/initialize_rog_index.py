from pathlib import Path
import json,subprocess,hashlib,time
root=Path("/var/tmp/hepta-rsi-1596-recovery/materializer-e3a")
review=Path("/var/tmp/hepta-rsi-1596-recovery/materializer-e3a-review")
target="e3a50300889b060d951a11b6919aeb951e90e157"
def run(args):
 return subprocess.run(args,cwd=root,capture_output=True,text=True)
assert run(["git","rev-parse","HEAD"]).stdout.strip()==target
assert run(["git","ls-files","--stage"]).stdout==""
assert not (root/"codex-rs/hepta-neuron/src/cell_head.rs").exists()
result=run(["git","read-tree","-mu","HEAD"])
(review/"initialize_index.stdout").write_text(result.stdout)
(review/"initialize_index.stderr").write_text(result.stderr)
assert result.returncode==0,(result.returncode,result.stderr)
status=run(["git","status","--short"])
assert status.returncode==0 and status.stdout=="",status.stdout[:1000]
search=run(["rg","-n","CellHead.*(Parameter|Address|Layout|Payload|[Cc]odec)|Parameter.*CellHead|canonical_cell_head|ParameterDeltaV2|weights_q24","codex-rs"])
(review/"layout_search.txt").write_text(search.stdout)
record={"base_commit":target,"worktree":str(root),"status":status.stdout,"index_initialize_exit":result.returncode,"search_exit":search.returncode,"search_lines":len(search.stdout.splitlines()),"search_sha256":hashlib.sha256(search.stdout.encode()).hexdigest(),"prior_failure":"Fresh --no-checkout worktree had an empty index; filled index/worktree with read-tree -mu HEAD after asserting no index entries."}
(review/"SETUP_RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
