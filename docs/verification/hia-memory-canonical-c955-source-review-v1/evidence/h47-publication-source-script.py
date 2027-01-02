from pathlib import Path
import datetime,hashlib,json,os,subprocess,time
root=Path("/home/agent/hia-memory-c955-source-publication-h47-v1")
repo=root/"source-review.git"
out=root/"ordinary-publication-v1"
out.mkdir(exist_ok=False)
package=root/"package"
base="4b57c1453560a66949d45326486d9ef0542af2da"
base_tree="a097ae01797ed3bffc01225bb80e885b146ff686"
prefix="docs/verification/hia-memory-canonical-c955-source-review-v1/"
branch="refs/heads/rewrite/hia-memory-canonical190-5ff1fe7-v1"
env=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0",GIT_INDEX_FILE=str(out/"index"))
if os.environ.get("SSL_CERT_FILE"):
    env["GIT_SSL_CAINFO"]=os.environ["SSL_CERT_FILE"]
steps=[]
def git(args,*,data=None,timeout=60):
    argv=["git","--git-dir",str(repo),*args]
    start=time.monotonic()
    p=subprocess.run(argv,input=data,env=env,capture_output=True,timeout=timeout)
    index=len(steps)
    (out/f"{index:03d}.stdout").write_bytes(p.stdout)
    (out/f"{index:03d}.stderr").write_bytes(p.stderr)
    row={"argv":argv,"returncode":p.returncode,"seconds":time.monotonic()-start,
         "stdout_sha256":hashlib.sha256(p.stdout).hexdigest(),"stderr_sha256":hashlib.sha256(p.stderr).hexdigest()}
    steps.append(row)
    (out/"commands.json").write_text(json.dumps(steps,indent=2)+"\n")
    if p.returncode: raise RuntimeError(f"git step {index} failed: "+p.stderr.decode(errors="replace"))
    return p.stdout
assert git(["rev-parse",base+"^{tree}"]).decode().strip()==base_tree
assert git(["ls-tree",base,prefix.rstrip("/")])==b""
git(["read-tree",base])
manifest=json.loads((root/"PACKAGE_MANIFEST.json").read_bytes())
entries=[]
for item in manifest["files"]:
    path=package/item["path"]
    raw=path.read_bytes()
    assert len(raw)==item["bytes"] and hashlib.sha256(raw).hexdigest()==item["sha256"]
    blob=git(["hash-object","-w","--stdin"],data=raw).decode().strip()
    assert blob==item["git_blob"]
    entries.append("100644 "+blob+"\t"+prefix+item["path"]+"\n")
git(["update-index","--index-info"],data="".join(entries).encode())
tree=git(["write-tree"]).decode().strip()
message=(
    "Preserve complete c955 Memory source author and exact inverse for review\n\n"
    "Add the complete retained H42 input, exact standalone author, c955 output,\n"
    "static buffer-flow checker, full inverse and observed source receipts.\n"
    "The original dc7c assembly evidence remains separately pinned in Library.\n\n"
    "This child changes only the source-review directory. Production HIA, Rust,\n"
    "contracts, source DAG and CI are unchanged. New native/Rust/performance/\n"
    "capacity qualification remains pending; preserve all original 60-second\n"
    "capacity failures, resource holds and stopped-owner unknown state.\n"
)
(out/"commit-message.txt").write_text(message)
commit=git(["-c","user.name=Codex","-c","user.email=codex@openai.com","commit-tree",tree,"-p",base,"-F",str(out/"commit-message.txt")]).decode().strip()
raw_commit=git(["cat-file","commit",commit])
assert hashlib.sha1(b"commit "+str(len(raw_commit)).encode()+b"\0"+raw_commit).hexdigest()==commit
lines=raw_commit.decode().splitlines()
assert [x for x in lines if x.startswith("parent ")]==["parent "+base]
assert lines[0]=="tree "+tree
changes=git(["diff-tree","--no-commit-id","--name-status","-r",base,commit]).decode().splitlines()
expected=["A\t"+prefix+item["path"] for item in manifest["files"]]
assert changes==expected,(changes,expected)
readback=git(["ls-tree","-r",commit,prefix]).decode().splitlines()
observed={}
for line in readback:
    fields,path=line.split("\t",1);mode,kind,oid=fields.split()
    observed[path]={"mode":mode,"kind":kind,"oid":oid}
assert set(observed)=={prefix+x["path"] for x in manifest["files"]}
for item in manifest["files"]:
    assert observed[prefix+item["path"]]=={"mode":"100644","kind":"blob","oid":item["git_blob"]}
receipt={"schema":"MemoryC955OrdinarySourceReviewPublicationV1","parent":base,"parent_tree":base_tree,
         "commit":commit,"tree":tree,"branch":branch,"changed_files":len(changes),
         "all_changes_additions_under":prefix,"all_27_exact_file_blobs_readback":True,
         "production_files_changed":0,"qualification_workflows_changed":0,"native_calls":0,
         "rust_tests":0,"performance_qualified":False,"capacity_qualified":False,
         "created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"push_attempts":0,"published":False}
(out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt),flush=True)
fresh=git(["ls-remote","--exit-code","origin",branch]).decode().strip().split()
assert fresh==[base,branch],fresh
receipt["remote_before"]=fresh[0]
receipt["push_attempts"]=1
(out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
git(["push","--porcelain","origin",commit+":"+branch],timeout=60)
after=git(["ls-remote","--exit-code","origin",branch]).decode().strip().split()
assert after==[commit,branch],after
receipt.update(published=True,remote_after=after[0],normal_nonforce_push=True)
(out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt),flush=True)
