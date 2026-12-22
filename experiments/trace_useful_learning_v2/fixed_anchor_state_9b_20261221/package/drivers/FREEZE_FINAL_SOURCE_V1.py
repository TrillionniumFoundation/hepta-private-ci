import hashlib,json,os,pathlib,subprocess,time
B=pathlib.Path("/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc");S=B/"source";O=B/"final-source-v1"
assert not O.exists()
bp=B/"BASE_SOURCE_MANIFEST.json"
assert hashlib.sha256(bp.read_bytes()).hexdigest()=="228ed3829f223e6ba63c590d6cf69fb7e6385e97f19aea488caae00158d25201"
base=json.loads(bp.read_text());expected={x["path"] for x in json.loads((B/"candidate-v1/MANIFEST.json").read_text())["files"]}
def git(*a,env=None):return subprocess.check_output(["/usr/bin/git","--no-optional-locks",*a],cwd=S,env=env)
assert git("rev-parse","HEAD^{tree}").decode().strip()==base["tree"]=="5729c54b10935e7030c2d6b58b2fa47c6c72dc8b"
changed=set(filter(None,(git("diff","--name-only","HEAD","-z")+git("ls-files","--others","--exclude-standard","-z")).decode().split("\0")))
assert changed==expected,sorted(changed)
O.mkdir();env=os.environ.copy();env["GIT_INDEX_FILE"]=str(O/"final.index")
git("read-tree",base["tree"],env=env);git("add","--force","--",*sorted(expected),env=env)
tree=git("write-tree",env=env).decode().strip();codex=git("rev-parse",tree+":codex-rs",env=env).decode().strip();entries=[]
for r in git("ls-tree","-r","-z",tree,env=env).split(b"\0"):
 if not r:continue
 header,name=r.split(b"\t",1);mode,kind,blob=header.decode().split();name=name.decode();p=S/name
 if mode=="120000":
  assert p.is_symlink(),name
  data=os.readlink(p).encode()
 elif kind=="blob" and mode in ("100644","100755"):
  assert not p.is_symlink() and p.is_file(),name
  data=p.read_bytes();assert bool(p.stat().st_mode&0o111)==(mode=="100755"),name
 else:raise AssertionError((name,mode,kind))
 assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==blob,name
 entries.append(dict(path=name,mode=mode,type=kind,blob=blob,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
old={x["path"]:x for x in base["entries"]};new={x["path"]:x for x in entries}
assert {p for p in set(old)|set(new) if old.get(p)!=new.get(p)}==expected
assert len(entries)==13594,len(entries)
patch=git("diff","--binary","--full-index",base["tree"],tree,env=env);pp=O/"fixed-anchor-state-9b.patch";pp.write_bytes(patch)
ae=os.environ.copy();ae["GIT_INDEX_FILE"]=str(O/"apply.index");git("read-tree",base["tree"],env=ae)
for opt in [["--check"],[]]:
 subprocess.run(["/usr/bin/git","apply","--cached","--binary",*opt,str(pp)],cwd=S,env=ae,check=True)
assert git("write-tree",env=ae).decode().strip()==tree
def write(p,v):
 with p.open("x") as f:json.dump(v,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
write(O/"FULL_SOURCE_MANIFEST.json",dict(tree=tree,codex_tree=codex,entries=entries))
for name in sorted(expected):
 p=O/"source"/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((S/name).read_bytes())
result=dict(schema="hepta.fixed-anchor-state.final-source.v1",baseline_tree=base["tree"],baseline_codex_tree=base["codex_tree"],final_tree=tree,final_codex_tree=codex,full_path_count=len(entries),changed_paths=[new[p] for p in sorted(expected)],full_inventory_sha256=hashlib.sha256((O/"FULL_SOURCE_MANIFEST.json").read_bytes()).hexdigest(),patch=dict(path=pp.name,bytes=len(patch),sha256=hashlib.sha256(patch).hexdigest()),all_actual_worktree_bytes_modes_and_blobs_verified=True,independent_index_patch_application_equal=True,no_compilation_or_test_by_this_proof=True,created_unix=time.time())
write(O/"MANIFEST.json",result);print(json.dumps(result,indent=2))
