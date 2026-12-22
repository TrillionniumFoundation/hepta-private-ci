import os, pathlib, json, hashlib, subprocess, time, platform
B=pathlib.Path("/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc")
S=B/"source"
O=B/"candidate-v1"
assert not O.exists(), "candidate output already exists"
O.mkdir()
paths=[
"codex-rs/hepta-agentd/src/lib.rs",
"codex-rs/hepta-agentd/src/shared_ridge_continuation_sources.rs",
"codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_state.rs",
"codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_codec.rs",
"codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_codec_tests.rs",
"codex-rs/hepta-agentd/tests/support/shared_ridge_parent.rs",
"codex-rs/hepta-agentd/tests/support/shared_ridge_fixed_anchor.rs",
]
def git(*args, env=None):
 return subprocess.check_output(["/usr/bin/git","--no-optional-locks",*args],cwd=S,env=env)
head=git("rev-parse","HEAD").decode().strip()
base=git("rev-parse","HEAD^{tree}").decode().strip()
assert head=="f27b8d6cb337b4ceee0a5c31e5a290534832c3bb", head
assert base=="5729c54b10935e7030c2d6b58b2fa47c6c72dc8b", base
tracked=git("diff","--name-only","HEAD","-z").decode().split("\0")
untracked=git("ls-files","--others","--exclude-standard","-z").decode().split("\0")
actual=set(filter(None,tracked+untracked))
assert actual==set(paths), (sorted(actual), paths)
env=os.environ.copy(); env["GIT_INDEX_FILE"]=str(O/"candidate.index")
git("read-tree",base,env=env)
git("add","--force","--",*paths,env=env)
tree=git("write-tree",env=env).decode().strip()
codex=git("rev-parse",tree+":codex-rs",env=env).decode().strip()
patch=git("diff","--binary","--full-index",base,tree,env=env)
(O/"candidate.patch").write_bytes(patch)
entries=[]
for name in paths:
 data=(S/name).read_bytes()
 target=O/"source"/name
 target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
 entries.append({"path":name,"size":len(data),"sha256":hashlib.sha256(data).hexdigest(),"mode":oct((S/name).stat().st_mode & 0o777)})
manifest={"schema":"hepta.fixed-anchor-state.candidate.v1","baseline_commit":head,"baseline_tree":base,"baseline_codex_tree":"c08390009d692f44e1f194abfd721649198aba5d","candidate_tree":tree,"candidate_codex_tree":codex,"host":platform.node(),"created_unix":time.time(),"scope":"7 changed source paths, no Rust command run by this freeze","files":entries,"patch":{"path":"candidate.patch","size":len(patch),"sha256":hashlib.sha256(patch).hexdigest()}}
(O/"MANIFEST.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print(json.dumps(manifest,indent=2))
