import pathlib,json,hashlib,tarfile,io,sys
p=json.loads(pathlib.Path("/home/alex/work/cell-fcf2-cj05-validation-v3-20261223/ROOT_PUBLICATION_REQUEST_V1.json").read_text())
out=pathlib.Path(p["output"]);out.mkdir(exist_ok=False)
def check(ok,msg):
    if not ok:raise RuntimeError(msg)
def ident(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def put(name,b):
    q=out/name;q.parent.mkdir(parents=True,exist_ok=True)
    with q.open("xb") as f:f.write(b)
def js(v):return (json.dumps(v,indent=2,sort_keys=True)+"\n").encode()
def read_pinned(row):
    q=pathlib.Path(row["path"]);check(q.is_file() and not q.is_symlink(),"regular")
    b=q.read_bytes();i=ident(b);check(i["bytes"]==row["bytes"] and i["sha256"]==row["sha256"],"pinned "+str(q));return b
raw=read_pinned(p["raw"]);small=read_pinned(p["source"])
with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as t:
    ms=t.getmembers();check(len(ms)==263 and len({m.name for m in ms})==263,"raw members")
    check(all(m.isfile() and not pathlib.PurePosixPath(m.name).is_absolute() and ".." not in pathlib.PurePosixPath(m.name).parts and m.size<=16777216 for m in ms),"safe members")
    check(sum(m.size for m in ms)<=67108864,"expanded cap")
    data={m.name:t.extractfile(m).read() for m in ms}
pins=json.loads(data["MEMBERS.json"]);check(set(pins)==set(data)-{"MEMBERS.json"},"pin coverage")
check(all(ident(data[n])==v for n,v in pins.items()),"all raw member identities")
check(len(p["finals"])==19,"nineteen source identities")
for name,expected in p["finals"].items():
    check(ident(data["evidence/FINAL_SOURCE/"+name])==expected,"final source "+name)
for label,count in [("TARGETED_V1",13),("FULL_NEURON_V1",386)]:
    r=json.loads(data["evidence/"+label+"_RESULT.json"])
    check(r["status"]=="PASS" and r["tests"]==r["passed"]==count and r["frame_bytes"]==1030 and r["recovery_cases"]==2062 and r["new_tests_hia_dynamic_library_calls"]==0,"original result "+label)
with tarfile.open(fileobj=io.BytesIO(small),mode="r:gz") as t:
    ms=t.getmembers();check(len(ms)==58 and len({m.name for m in ms})==58 and all(m.isfile() for m in ms),"source archive members")
parts=[]
for i,start in enumerate(range(0,len(raw),480000)):
    part=raw[start:start+480000];name="raw-parts/part-%03d.bin"%i;put(name,part)
    parts.append({"index":i,"offset":start,"name":name,**ident(part)})
put("FINAL_SOURCE_V3.tar.gz",small)
for name,row in p["original_files"].items():put(name,read_pinned(row))
put("ROOT_FINAL_FORMAT_REVIEW_V1.json",js(p["root_review"]))
report={"schema":"hepta.cj05.root-publication-pack.v1","status":"PASS_ORIGINAL_ARTIFACTS_ONLY","published":p["published"],"raw":ident(raw),"raw_members":263,"checked_member_identities":len(pins),"final_source_paths":19,"source_archive":ident(small),"source_archive_members":58,"parts":parts,"rejoined_bytes":sum(x["bytes"] for x in parts),"no_new_build_test_native_model_or_numerical_execution":True}
check(b"".join((out/x["name"]).read_bytes() for x in parts)==raw,"exact rejoin")
put("PARTS_AND_ROOT_PACK_V1.json",js(report))
files={str(q.relative_to(out)):ident(q.read_bytes()) for q in sorted(out.rglob("*")) if q.is_file()}
put("PUBLICATION_FILES_V1.json",js({"files":files,"new_executions":0,"originals_unchanged":True}))
print(json.dumps({"status":report["status"],"files":len(files)+1,"parts":len(parts),"raw_members":263,"sources":19,"source_git_blob":report["source_archive"]["git_blob"],"manifest":str(out/"PUBLICATION_FILES_V1.json")}))
