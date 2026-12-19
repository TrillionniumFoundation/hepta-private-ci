import difflib,hashlib,json,pathlib
p=pathlib.Path("/tmp/hepta-ndu-root-20261218-recovered/currentness_packet.json")
d=json.loads(p.read_text()); checks=[]
def ck(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def git(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
files={f["path"]:f for f in d["payload"]}
for f in d["payload"]:
    raw=f["content"].encode()
    ck(f["path"]+" bytes",len(raw)==f["bytes"])
    ck(f["path"]+" sha256",hashlib.sha256(raw).hexdigest()==f["sha256"])
    ck(f["path"]+" git",git(raw)==f["git_blob"])
for f in d["preimages"]:
    ck(f["path"]+" old git",git(f["content"].encode())==f["git_blob"])
old={f["path"]:f["content"] for f in d["preimages"]}
delta=json.loads(files["EXACT_TEXT_DELTA.json"]["content"])
key="codex-rs/hepta-learning-ledger/src/production.rs"
out=old[key]
for i,(before,after) in enumerate(delta["production_unique_substitutions"]):
    ck("unique old substitution "+str(i),out.count(before)==1)
    out=out.replace(before,after)
ck("exact new production",out==files[key]["content"])
for i,(before,after) in reversed(list(enumerate(delta["production_unique_substitutions"]))):
    ck("unique new substitution "+str(i),out.count(after)==1)
    out=out.replace(after,before)
ck("reverse exact old production",out==old[key])
key="codex-rs/hepta-learning-ledger/src/production_tests.rs"
ck("exact test module wiring",old[key]+delta["tests_append"]==files[key]["content"])
delivery=json.loads(d["delivery_original"]); additions=0; deletions=0
for f in delivery["source_changes"]["files"]:
    text=files[f["path"]]["content"]; previous=old.get(f["path"],"")
    edits=list(difflib.unified_diff(previous.splitlines(keepends=True),text.splitlines(keepends=True)))
    added=sum(x.startswith("+") and not x.startswith("+++") for x in edits)
    deleted=sum(x.startswith("-") and not x.startswith("---") for x in edits)
    ck(f["path"]+" added lines",added==f["added"])
    ck(f["path"]+" deleted lines",deleted==f["deleted"])
    additions+=added; deletions+=deleted
    if f["preimage"] is None and not f["path"].endswith("_tests.rs"):
        ck("new non-test file below500",len(text.splitlines())<500)
ck("exact 234 additions no deletions",additions==234 and deletions==0)
for f in delivery["source_changes"]["files"]:
    observed=next(x["result"] for x in d["head_reads"] if x["path"]==f["path"])
    if f["preimage"] is None:
        ck(f["path"]+" absent at head",observed.get("isError") is True and "404" in observed["content"][0]["text"])
    else:
        ck(f["path"]+" actual head preimage",observed["structuredContent"]["sha"]==f["preimage"] and observed["structuredContent"]["content"]==old[f["path"]])
out={"schema":"hepta.dataset-currentness.root-reception.v1","fixed_parent":d["head"],"check_count":len(checks),"checks":checks,"source_added":additions,"source_deleted":deletions,"source_execution":False,"AST":False,"tests_run":False,"postprocessed_content_tested":False}
dest=p.with_name("currentness_ROOT_RECEPTION.json"); dest.write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"check_count":len(checks),"passed":True,"source_added":additions,"source_deleted":deletions}))
