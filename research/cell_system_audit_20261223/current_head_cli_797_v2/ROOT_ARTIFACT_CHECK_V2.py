import sys,json,pathlib,hashlib,tarfile,re,traceback
p=json.loads(pathlib.Path("/home/qian-qi/hepta-cell-fcf2-current-cli-20261223-v1/delivery/ROOT_ARTIFACT_CHECK_REQUEST_V2.json").read_text());root=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-current-cli-20261223-v1")
out=root/"root-review-v2";out.mkdir(exist_ok=False)
(out/"CHECKER_V1.py").write_text(p["checker_source"]);pins=p["pins"]
(out/"REQUEST_V1.json").write_text(json.dumps(pins,indent=2)+"\n")
def check(v,m):
    if not v:raise RuntimeError(m)
def ident(path,git=False):
    path=pathlib.Path(path);check(path.is_file() and not path.is_symlink(),"regular file")
    n=path.stat().st_size;h=hashlib.sha256();g=hashlib.sha1(b"blob "+str(n).encode()+b"\0")
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b);g.update(b)
    r={"bytes":n,"sha256":h.hexdigest()}
    if git:r["git_blob_sha1"]=g.hexdigest()
    return r
def load(rel,key):
    b=(root/rel).read_bytes();check(hashlib.sha256(b).hexdigest()==pins[key],"metadata "+rel);return json.loads(b)
def scan(path,expected,keep):
    found={};data={}
    with tarfile.open(path,"r|gz") as tar:
        for m in tar:
            check(m.isfile() and m.name in expected and m.name not in found,"archive member")
            h=hashlib.sha256();n=0;chunks=[];f=tar.extractfile(m)
            for b in iter(lambda:f.read(1048576),b""):
                n+=len(b);h.update(b)
                if keep:chunks.append(b)
            found[m.name]={"bytes":n,"sha256":h.hexdigest()}
            check(found[m.name]==expected[m.name],"archive bytes "+m.name)
            if keep:data[m.name]=b"".join(chunks)
    check(set(found)==set(expected),"archive complete membership");return found,data
try:
    subset=load("delivery/PUBLICATION_SUBSET_V2.json","subset_manifest_sha256")
    original=load("delivery/ARTIFACT_MANIFEST_V2.json","original_manifest_sha256")
    source=load("SOURCE_MANIFEST_V2.json","source_manifest_sha256")
    parts=load("delivery/publication-parts-v2/PARTS_MANIFEST_V2.json","parts_manifest_sha256")
    full=root/"delivery/CURRENT_HEAD_CLI_EVIDENCE_V2.tar.gz"
    pub=root/"delivery/CURRENT_HEAD_CLI_PUBLICATION_WITHOUT_ELF_V2.tar.gz"
    check(ident(full)=={"bytes":338982283,"sha256":pins["full_archive_sha256"]},"full archive")
    check(ident(pub,True)==parts["rejoined"],"publication archive")
    oe={r["member"]:{k:r[k] for k in ("bytes","sha256")} for r in original["files"]}
    oe["delivery/ARTIFACT_MANIFEST_V2.json"]=ident(root/"delivery/ARTIFACT_MANIFEST_V2.json")
    old,_=scan(full,oe,False);check(len(old)==209,"original count")
    se={r["member"]:{k:r[k] for k in ("bytes","sha256")} for r in subset["files"]}
    se["delivery/PUBLICATION_SUBSET_V2.json"]=ident(root/"delivery/PUBLICATION_SUBSET_V2.json")
    found,data=scan(pub,se,True);check(len(found)==213,"subset count")
    check(set(old)-set(found)=={"delivery/bin/codex"},"only ELF excluded")
    check(all(old[n]==found[n] for n in set(old)&set(found)),"retained original identities")
    extra={"delivery/COLLECTOR_OUTER_RECEIPTS_V2.json","delivery/README_CURRENT_HEAD_CLI_V2.md","delivery/package_without_elf_v2.py","evidence-v2/collect/RESULT.json","delivery/PUBLICATION_SUBSET_V2.json"}
    check(set(found)-set(old)==extra,"exact subset additions")
    elf=ident(root/"delivery/bin/codex")
    check(elf==old["delivery/bin/codex"]=={"bytes":1278520440,"sha256":pins["elf_sha256"]},"original external ELF")
    aggregate=hashlib.sha256();offset=0;check(len(parts["parts"])==17,"part count")
    for i,r in enumerate(parts["parts"]):
        check(r["index"]==i and r["offset"]==offset and ident(r["path"],True)=={k:r[k] for k in ("bytes","sha256","git_blob_sha1")},"part identity")
        with pathlib.Path(r["path"]).open("rb") as f:
            for b in iter(lambda:f.read(1048576),b""):aggregate.update(b)
        offset+=r["bytes"]
    check(offset==8486598 and aggregate.hexdigest()==pins["publication_archive_sha256"],"rejoin")
    commands=[];guards=[]
    for name,b in data.items():
        if name.endswith(".COMMAND.json"):
            r=json.loads(b);check(r["exit_code"]==0 and r["automatic_retry"] is False,"original command outcome")
            for k in ("stdout","stderr"):
                row=r[k];rel=str(pathlib.Path(row["path"]).relative_to(root))
                check(found[rel]=={j:row[j] for j in ("bytes","sha256")},"original output stream")
            commands.append(name)
        if name.endswith(".SOURCE.json"):
            r=json.loads(b);check((r["head"],r["tree"],r["clean_status"],r["materialized_files"],r["sparse_absent_files"])==(pins["commit"],pins["tree"],"",10866,7596),"source tuple")
            h=hashlib.sha256(json.dumps(r["entries"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
            check(h==r["entries_sha256"]==source["source_entries_sha256"],"source entries")
            guards.append({"name":name,"sha256":hashlib.sha256(b).hexdigest()})
    check(len(commands)==29 and len(guards)==9 and len({r["sha256"] for r in guards})==1,"original command/source observations")
    build=json.loads(data["evidence-v2/build/RESULT.json"]);gate=json.loads(data["evidence-v2/gate/RESULT.json"])
    check(build["status"]=="PASS" and build["source_sha256"]==pins["source_manifest_sha256"] and build["build_identity"]=="source=exact;sha="+pins["commit"]+";dirty=clean","build identity")
    check(build["matrix_artifacts_observed"]==0 and build["matrix_lock_version"]=="0.20.1","Matrix scope")
    check(gate["status"]=="PASS" and gate["passed"]==3 and gate["smokes"]==2 and gate["retries"]==0 and gate["source_edits"]==0,"gate")
    command=json.loads(data["evidence-v2/gate/three-appserver-tests.COMMAND.json"])
    check(command["argv"][-4:]==["--retries","0","--test-threads","1"],"gate retry/thread flags")
    for k in ("CARGO_BIN_EXE_codex","HEPTA_COGNITIVE_TEST_CODEX_EXE"):check(command["environment"][k]==str(root/"delivery/bin/codex"),"exact CLI override")
    text=data["evidence-v2/gate/three-appserver-tests.stdout"].decode()+"\n"+data["evidence-v2/gate/three-appserver-tests.stderr"].decode()
    lines=re.sub(r"\x1b\[[0-9;]*[A-Za-z]","",text).splitlines()
    passed=[x for x in lines if re.match(r"^\s*PASS\s+\[",x)]
    check(len(passed)==3 and all(sum(x.rstrip().endswith(t) for x in passed)==1 for t in pins["tests"]),"exact three actual PASS names")
    check(not any(re.match(r"^\s*(FAIL|RETRY|TRY \d+|LEAK|TIMEOUT|TIMED OUT)\b",x) for x in lines),"no raw failure/retry")
    summaries=[x for x in lines if re.match(r"^\s*Summary\s+\[",x)]
    check(len(summaries)==1 and "3 tests run: 3 passed, 0 skipped" in summaries[0],"raw summary")
    check(json.loads(data["evidence/prepare/RESULT.json"])["status"]=="FAIL","prior V1 preparation failure retained")
    result={"schema":"hepta.current-cli.root-artifact-review.v1","status":"PASS_ORIGINAL_ARTIFACT_REVIEW_ONLY","commit":pins["commit"],"tree":pins["tree"],"original_archive_members":len(old),"publication_archive_members":len(found),"verified_original_command_stream_receipts":len(commands),"identical_original_source_snapshots":len(guards),"materialized_files_in_each_original_snapshot":10866,"sparse_absent_files":7596,"retained_external_elf":elf,"verified_parts":17,"rejoined_sha256":aggregate.hexdigest(),"raw_appserver_passes":passed,"raw_summary":summaries[0],"prior_v1_failure_retained":True,"new_builds":0,"new_tests":0,"new_native_or_model_calls":0,"limits":["Exact 797 source identity only","Original source snapshots verified; no new source build or test","Three Linux fixtures; not Windows/default provider/utility","Matrix lock consistency only, no matrix_sdk compiler artifact"]}
    (out/"ROOT_REVIEW_V1.json").write_text(json.dumps(result,indent=2)+"\n");print(json.dumps(result))
except BaseException as e:
    (out/"FAILED_REVIEW_V1.json").write_text(json.dumps({"status":"FAIL","error":str(e),"traceback":traceback.format_exc(),"new_builds":0,"new_tests":0,"new_native_or_model_calls":0},indent=2)+"\n");raise
