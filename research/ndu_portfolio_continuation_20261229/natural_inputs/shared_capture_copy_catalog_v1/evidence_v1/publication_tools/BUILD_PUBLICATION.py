import hashlib,json,os,subprocess,sys
from pathlib import Path
def raw(v):
    return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def identity(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
            "git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read_json(p):
    return json.loads(Path(p).read_bytes())
def inspect_json(o,path):
    if isinstance(o,dict):
        for k,v in o.items():
            if k.lower() in {"launch_nonce","lease_key","access_token","refresh_token","password","session_key"} and v:
                raise ValueError("private credential field "+k+" in "+str(path))
            inspect_json(v,path)
    elif isinstance(o,list):
        for v in o:inspect_json(v,path)
def main(c):
    C=Path(c["continuation"]);A=C/"execution/shared_capture_copy_catalog_actual_rog_v1"
    T=C/"shared_capture_copy_catalog_transport_source_v1";B=T/"bundle_v1"
    Q=C/"shared_capture_copy_catalog_qualification_source_v2"
    Q1=C/"shared_capture_copy_catalog_qualification_source_v1";K=C/"shared_capture_copy_catalog_source_v1"
    repo=Path(c["publication_checkout"]);base=c["approved_base"]
    os.environ["GIT_NO_LAZY_FETCH"]="1";os.environ["GIT_TERMINAL_PROMPT"]="0"
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo).decode().strip()==base
    assert not subprocess.check_output(["git","status","--porcelain=v1","--untracked-files=all"],cwd=repo)
    prep=Path(c["preparation_directory"]);prep.mkdir(exist_ok=False)
    snapshot=prep/"snapshot";snapshot.mkdir();generated=prep/"generated_originals";generated.mkdir()
    core="research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_catalog_v1"
    qual="research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_catalog_qualification_v1"
    ev=core+"/evidence_v1";entries={};originals={};generated_paths=[]
    def add(path,dest,category,counted=True,expected=None,basis=None):
        p=Path(path);rel=Path(dest)
        assert p.is_file() and not p.is_symlink() and p.stat().st_nlink==1
        assert not rel.is_absolute() and ".." not in rel.parts
        assert rel.parts[:2]==("research","ndu_portfolio_continuation_20261229")
        assert rel.suffix in {".json",".jsonl",".py",".md",".patch",".tsv",".log",".txt",".stdout",".stderr"}
        b=p.read_bytes();obs=identity(b);text=b.decode("utf-8")
        if expected is not None:
            assert (obs["bytes"],obs["sha256"])==(expected["bytes"],expected["sha256"]),p
        if rel.suffix==".json":inspect_json(json.loads(text),p)
        if rel.suffix==".jsonl":
            for line in text.splitlines():
                if line:inspect_json(json.loads(line),p)
        originals[str(p)]={"path":str(p),**obs}
        if dest in entries:
            assert entries[dest]["sha256"]==obs["sha256"] and entries[dest]["bytes"]==obs["bytes"]
            entries[dest]["additional_original_paths"].append(str(p));return dest
        lines=len(text.splitlines());count=lines if counted and rel.suffix in {".py",".md",".patch"} else 0
        assert count<=500,(dest,count)
        entries[dest]={"relative_path":dest,"original_path":str(p),"additional_original_paths":[],
            **obs,"category":category,"physical_lines":lines,"counted_handwritten_lines":count,
            "line_classification":"new or historical source/document full lines" if count else
                "immutable exact data/source snapshot; provenance explicitly retained",
            "mechanical_basis":basis}
        return dest
    def generate(dest,obj,category,counted=False):
        p=generated/dest;p.parent.mkdir(parents=True,exist_ok=True)
        b=obj.encode() if isinstance(obj,str) else raw(obj)
        with p.open("xb") as f:f.write(b)
        generated_paths.append(str(p));return add(p,dest,category,counted)
    freeze=read_json(Q/"SOURCE_FREEZE_V2.json")
    assert identity((Q/"SOURCE_FREEZE_V2.json").read_bytes())["sha256"]==c["science_freeze_sha256"]
    kc=read_json(K/"CORE_CANDIDATE_V1.json");qc=read_json(Q/"QUALIFICATION_CANDIDATE_V2.json")
    core_groups={}
    for g in kc["groups"]:
        for name in g["new_files"]:core_groups[name]="core_"+g["name"]
    newpaths=set()
    for row in kc["new_files"]:
        name=Path(row["relative_path"]).name
        add(row["source_path"],row["relative_path"],core_groups.get(name,"core_protocol"),True,row)
        newpaths.add(row["relative_path"])
    for row in qc["new_files"]:
        add(row["source_path"],row["relative_path"],"qualification_"+row["group"],True,row)
        newpaths.add(row["relative_path"])
    frozenmap={};sourcebase=[]
    for row in freeze["files"]:
        rel=row["relative_path"];path=Q/"science_repo"/rel
        destination=ev+"/frozen_repo/"+rel
        frozenmap[rel]=add(path,destination,"frozen_execution_snapshot",False,row,
            {"freeze_sha256":c["science_freeze_sha256"],"canonical_new_source":rel if rel in newpaths else None,
             "original_role":row["role"]})
        observed=subprocess.run(["git","cat-file","blob",base+":"+rel],cwd=repo,capture_output=True)
        sourcebase.append({"relative_path":rel,"frozen_sha256":row["sha256"],
            "canonical_destination_modified_by_publication":rel in newpaths,
            "base_status":"absent" if observed.returncode else "same" if hashlib.sha256(observed.stdout).hexdigest()==row["sha256"] else "different",
            "base_identity":None if observed.returncode else identity(observed.stdout)})
    assert len(frozenmap)==133
    index=read_json(c["public_index_path"])
    assert identity(Path(c["public_index_path"]).read_bytes())["sha256"]==c["public_index_sha256"]
    publicmap=[]
    for row in index["public_mapping"]:
        rel=row["relative_path"]
        if rel.startswith("science_repo/"):
            srel=rel[len("science_repo/"):];dest=frozenmap[srel]
            assert entries[dest]["sha256"]==row["sha256"] and entries[dest]["bytes"]==row["bytes"]
        else:
            parts=Path(rel).parts
            category="actual_"+(parts[1] if len(parts)>2 and parts[0]=="results" else "root_records")
            dest=add(row["public_copy_path"],ev+"/actual_originals/"+rel,category,False,row,
                     {"actual_original":row["original_path"],"immutable_public_retention_row":True})
        original=Path(row["original_path"]).read_bytes()
        assert identity(original)["sha256"]==row["sha256"] and len(original)==row["bytes"]
        originals[row["original_path"]]={"path":row["original_path"],**identity(original)}
        publicmap.append({**row,"publication_relative_path":dest})
    assert len(publicmap)==683
    generate(ev+"/PUBLIC_ARTIFACT_MAP_V1.json",
        {"schema":"hepta.copy15-public-artifact-publication-map.v1","files":publicmap,"count":683,
         "science_members":133,"private_payloads_copied":0,"original_results_unchanged":True},
        "publication_metadata")
    generate(ev+"/FROZEN_VS_CANONICAL_SOURCE_V1.json",
        {"schema":"hepta.copy15-frozen-versus-main.v1","base":base,"files":sourcebase,
         "new_canonical_paths":sorted(newpaths),"frozen_snapshot_count":133,
         "old_dependencies_overwritten":False,"current_arbitrary_dependency_combination_qualified":False},
        "publication_metadata")
    for p in sorted(K.iterdir()):
        if p.is_file() and p.suffix in {".json",".patch"}:
            add(p,ev+"/source_metadata/core_v1/"+p.name,"source_metadata",False,
                basis="original core metadata or mechanically generated derivation")
    for p in sorted(Q.iterdir()):
        if p.is_file() and p.suffix in {".json",".patch",".md"} and p.name!="PRE_RUN_PROTOCOL_V1_ZH.md":
            add(p,ev+"/source_metadata/qualification_v2/"+p.name,"source_metadata",p.suffix==".md",
                basis="original qualification V2 metadata and exact delta")
    for p in sorted(Q1.iterdir()):
        if p.is_file() and p.suffix in {".json",".patch"}:
            add(p,ev+"/source_metadata/qualification_v1/"+p.name,"source_history_metadata",False,
                basis="original unexecuted V1 metadata or generated draft diff")
    add(Q1/"q_fixed_session.py",ev+"/source_history/qualification_v1/q_fixed_session.py","qualification_history",True)
    for row in index["history_files"]:
        p=Path(row["path"])
        if str(p).startswith(str(T/"source_history")):
            rel=p.relative_to(T/"source_history");cat="transport_parent_history"
            dest=ev+"/source_history/transport/"+str(rel)
        else:
            rel=p.relative_to(Q1/"source_history");cat="qualification_history"
            dest=ev+"/source_history/qualification_drafts/"+str(rel)
        add(p,dest,cat,p.suffix in {".py",".md"},row,basis="unaltered historical source")
    for p in sorted(T.iterdir()):
        if p.is_file() and p.suffix in {".json",".py",".md",".patch"}:
            count=p.suffix in {".py",".md"} and p.name!="baseline_setup_supervisor_v1.py"
            add(p,ev+"/transport/source_v1/"+p.name,"transport_source",count,
                basis="exact active transport; supervisor 8ab67 unchanged; derivation machine-generated")
    for row in index["review_references"]:
        if row["path"] in originals:continue
        rel=Path(row["path"]).relative_to(C)
        add(row["path"],ev+"/reviews/"+str(rel),"source_reviews",Path(row["path"]).suffix==".py",row)
    for item in c["extra_files"]:
        add(item["source_path"],ev+"/"+item["relative_destination"],item["category"],
            item.get("counted",False),item.get("identity"),item.get("basis"))
    generate(core+"/README_ZH.md",c["readme"],"readout",True)
    generate(qual+"/README_ZH.md",c["qualification_readme"],"readout",True)
    generate(ev+"/publication_tools/BUILD_PUBLICATION.py",c["builder_source"],"publication_builder",True)
    # Canonical edits are limited to this task's new code. Everything else is an isolated snapshot.
    for row in entries.values():
        rel=row["relative_path"]
        if not rel.startswith(ev+"/") and not rel.endswith("/README_ZH.md"):
            assert rel in newpaths
        check=subprocess.run(["git","cat-file","-e",base+":"+rel],cwd=repo,capture_output=True)
        assert check.returncode!=0 and not (repo/rel).exists(),rel
    canonical_guard={}
    preserve=list(c["preserved_canonical_paths"])
    hcsn_paths=subprocess.check_output(["git","ls-tree","-r","--name-only",base,"--","tools/hcsn"],cwd=repo).decode().splitlines()
    preserve+=sorted(p for p in hcsn_paths if p.endswith("/native_renewal.py"))
    assert any(p.endswith("/native_renewal.py") for p in preserve)
    for rel in dict.fromkeys(preserve):
        b=subprocess.check_output(["git","cat-file","blob",base+":"+rel],cwd=repo)
        canonical_guard[rel]=identity(b)
        assert rel not in entries
    generate(ev+"/CANONICAL_DEPENDENCY_PRESERVATION_V1.json",
        {"base":base,"preserved_canonical":canonical_guard,
         "old_dependencies_are_only_in_frozen_snapshot":True,"science_rerun":False},
        "publication_metadata")
    categories=[]
    for row in entries.values():
        if row["category"] not in categories:categories.append(row["category"])
    groups=[];counter=0
    for category in categories:
        selected=[r for r in entries.values() if r["category"]==category]
        parts=[];part=[];lines=0
        for row in selected:
            n=row["counted_handwritten_lines"]
            if part and lines+n>480:
                parts.append(part);part=[];lines=0
            part.append(row);lines+=n
        if part:parts.append(part)
        for part in parts:
            counter+=1;name=str(counter).zfill(2)+"_"+category
            count=sum(r["counted_handwritten_lines"] for r in part)
            assert count<=500
            for row in part:row["group"]=name
            groups.append({"name":name,"message":"research: preserve copy15 "+category.replace("_"," "),
                "file_count":len(part),"handwritten_lines":count})
    rows=[]
    for item in entries.values():
        rel=item["relative_path"];dst=snapshot/rel;dst.parent.mkdir(parents=True,exist_ok=True)
        data=Path(item["original_path"]).read_bytes()
        assert identity(data)=={k:item[k] for k in ("bytes","sha256","git_blob_sha1")}
        with dst.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        assert dst.read_bytes()==data
        row={**item,"source_path":str(dst),"publication_precondition":{"kind":"absent"}}
        rows.append(row)
    for item in originals.values():
        assert identity(Path(item["path"]).read_bytes())=={k:item[k] for k in ("bytes","sha256","git_blob_sha1")}
    manifest_name=core+"/PUBLICATION_MANIFEST_V1.json"
    self_group=next(g["name"] for g in groups if g["name"].endswith("_publication_metadata"))
    manifest={"schema":"hepta.publication-manifest.v1","status":"FROZEN_PUBLICATION_SNAPSHOT",
        "source_directory":str(snapshot),"destination_directory":"","approved_base":base,
        "manifest_self_group":self_group,"files":rows,"groups":groups,
        "file_count_excluding_manifest":len(rows),"total_bytes_excluding_manifest":sum(r["bytes"] for r in rows),
        "frozen_science_source_count":133,"canonical_new_sources":len(newpaths),
        "actual_public_originals":683,"public_original_mapping":ev+"/PUBLIC_ARTIFACT_MAP_V1.json",
        "science_execution":False,"scientific_reruns":0,"training_updates":0,
        "old_canonical_dependencies_modified":False,"private_payloads_copied":0,
        "negative_actual_findings_preserved":True,"whole_tree_memory_proof_claim":False,
        "scope":"Exact Copy15 core/qualification and original actual evidence; canonical additions do not requalify arbitrary current dependencies.",
        "line_accounting":"New canonical source, new transport, README, builder and historical source files count full lines. Frozen snapshots, original machine data and generated identity/diff records are mechanical exact copies with provenance."}
    mp=snapshot/manifest_name;mp.parent.mkdir(parents=True,exist_ok=True)
    with mp.open("xb") as f:f.write(raw(manifest))
    manifest_pin={"path":str(mp),**identity(mp.read_bytes())}
    actual_files={str(p.relative_to(snapshot)) for p in snapshot.rglob("*") if p.is_file()}
    assert actual_files=={r["relative_path"] for r in rows}|{manifest_name}
    publisher={"name":c["publication_name"],"source_directory":str(snapshot),"approved_base":base,
        "manifest_sha256":manifest_pin["sha256"],"manifest_name":manifest_name,"destination_directory":"",
        "groups":[{"group":g["name"],"message":g["message"]} for g in groups],
        "file_count":len(rows)+1,"allow_existing_directory":True}
    pc=prep/"PUBLISHER_CONFIG_V1.json"
    with pc.open("xb") as f:f.write(raw(publisher))
    receipt={"schema":"hepta.copy15-publication-preparation.v1","passed":True,"manifest":manifest_pin,
        "file_count":len(rows)+1,"groups":groups,"total_bytes":sum(r["bytes"] for r in rows),
        "all_originals_unchanged":True,"all_targets_absent_at_base":True,"canonical_dependencies_preserved":canonical_guard,
        "frozen_source_count":133,"actual_public_originals_mapped":683,"private_payloads_copied":0,
        "provider_calls":0,"scientific_runs":0,"git_mutations":0,
        "publisher_config":{"path":str(pc),**identity(pc.read_bytes())},
        "readme":next({"path":r["source_path"],"bytes":r["bytes"],"sha256":r["sha256"]} for r in rows if r["relative_path"]==core+"/README_ZH.md"),
        "originals":list(originals.values())}
    rp=prep/"PREPARE_RECEIPT_V1.json"
    with rp.open("xb") as f:f.write(raw(receipt))
    print(json.dumps({k:v for k,v in receipt.items() if k!="originals"},ensure_ascii=False))
    print(json.dumps({"prepare_receipt":{"path":str(rp),**identity(rp.read_bytes())}}))
if __name__=="__main__":
    main(json.load(sys.stdin))
