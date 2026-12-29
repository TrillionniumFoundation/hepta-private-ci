import hashlib,json,pathlib,tarfile,sys
p=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path(__file__).resolve().parent
archive=p/"HIA_CHECKED_SHIFTS_R1_FULL_EVIDENCE.tar.xz"
digest=lambda b:hashlib.sha256(b).hexdigest()
assert archive.stat().st_size==952580
assert digest(archive.read_bytes())=="e9485d4d1be2d8c22c947c6ca34e23f80ac6e90939d454182e0f9530fd2cd4bb"
with tarfile.open(archive) as tf:
    names=tf.getnames()
    assert len(names)==len(set(names))==789
    assert all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    mb=tf.extractfile("MANIFEST.json").read()
    assert digest(mb)=="afe4077bc17519eaa525f3ec59433f365fcb550bb0b996137117559a1fb99028"
    manifest=json.loads(mb); entries={x["path"]:x for x in manifest["files"]}
    assert len(entries)==1225
    blobs={n.split("/")[-1]:tf.extractfile(n).read() for n in names if n.startswith("blobs/")}
    assert len(blobs)==787
    assert all(digest(raw)==sha for sha,raw in blobs.items())
    assert all(len(blobs[x["sha256"]])==x["bytes"] for x in entries.values())
    def get(path):return blobs[entries[path]["sha256"]]
    summary=json.loads(get("final-review/SUMMARY.json"))
    old=get("candidate-r1/hepta/hia_safe_core.py")
    new=get("candidate-r1-report-r2/hepta/hia_safe_core.py")
    old_field=b"full_core_count_checked_before_machine_count_mask=True"
    new_field=b"checked_shift_full_normalized_count_semantics_refined=True"
    assert old.count(old_field)==1 and old.replace(old_field,new_field,1)==new
    checked=0; case_rows=[]
    for case in summary["cases"]:
        queue=list(case.get("obligations",[]))
        for o in queue:
            queue.extend(o.get("subobligations",[]))
            if "query_file" not in o:continue
            query_path=case["path"]+"/queries/"+o["query_file"]
            query=get(query_path)
            assert digest(query)==o["query_sha256"]
            original=json.loads(get(query_path+".result.json"))
            assert original["result"]==o["result"] and original["query_sha256"]==o["query_sha256"]
            checked+=1
        case_rows.append({"path":case["path"],"actual":case["actual"],"seconds":case["elapsed_seconds"]})
    assert summary["complete"] is True
    pos=[r for r in case_rows if r["actual"]=="smt_validated"]
    neg=[r for r in case_rows if r["actual"]=="refuted"]
    assert len(pos)==4 and len(neg)==3
    assert len(summary["sat_model_replays"])==11
    for r in summary["sat_model_replays"]:
        assert r["new_replay_not_original_full_model"] is True and r["actual"]=="sat"
    receipt={"schema":"ce99.hia.root-evidence-review.v1","archive_sha256":digest(archive.read_bytes()),
             "manifest_sha256":digest(mb),"all_blobs_and_logical_sizes_verified":True,
             "logical_files":len(entries),"unique_blobs":len(blobs),"query_result_bindings_verified":checked,
             "metadata_change_is_exact_one_field_rename":True,"cases":case_rows,
             "new_sat_model_replays":11,"proof_execution_repeated_by_root":False,
             "installed_profile_modified":False,"production_adoption":False}
    print(json.dumps(receipt))
