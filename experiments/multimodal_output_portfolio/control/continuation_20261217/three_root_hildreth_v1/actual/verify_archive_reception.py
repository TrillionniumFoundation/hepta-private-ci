#!/usr/bin/env python3
"""ROOT pure-data reconstruction of all 490 original files; executes no archived source."""
from pathlib import Path, PurePosixPath
import hashlib, json, zipfile
root=Path("/tmp/hepta_ndu_20261217")
archive=root/"ndu_three_root_hildreth_originals_490_v1.zip"
raw=archive.read_bytes()
assert len(raw)==7985905 and hashlib.sha256(raw).hexdigest()=="6cc2d89126d94d0af4b6d8a1f7e8073ddf607fdca679733f2f632780f9450e9e"
records={}
with zipfile.ZipFile(archive) as z:
    assert len(z.infolist())==206 and len(set(z.namelist()))==206
    assert z.testzip() is None
    index=json.loads(z.read("INDEX.json"))
    objects=index["objects"]
    assert len(objects)==203 and len(index["entries"])==490
    base_key=index["base_sha256"]+":"+str(index["base_bytes"])
    base=z.read(objects[base_key]["member"])
    assert len(base)==3308492 and hashlib.sha256(base).hexdigest()==index["base_sha256"]
    restored={}
    xor_count=0
    for key, o in objects.items():
        encoded=z.read(o["member"])
        assert len(encoded)==o["encoded_bytes"] and hashlib.sha256(encoded).hexdigest()==o["encoded_sha256"]
        if o["kind"]=="raw":
            data=encoded
            assert o["base_sha256"] is None
        else:
            assert o["kind"]=="xor-initial-v1" and o["base_sha256"]==index["base_sha256"]
            assert len(encoded)==len(base)
            data=bytes(a^b for a,b in zip(encoded,base))
            xor_count+=1
        assert len(data)==o["bytes"] and hashlib.sha256(data).hexdigest()==o["sha256"]
        assert key==o["sha256"]+":"+str(o["bytes"])
        restored[key]=data
    seen=set()
    for e in index["entries"]:
        p=PurePosixPath(e["path"])
        assert not p.is_absolute() and ".." not in p.parts and "." not in p.parts
        assert (e["run"],e["path"]) not in seen
        seen.add((e["run"],e["path"]))
        data=restored[e["object_key"]]
        assert len(data)==e["bytes"] and hashlib.sha256(data).hexdigest()==e["sha256"]
        assert e["representation"]==objects[e["object_key"]]["kind"]
        destination=root/"hildreth_490_originals"/e["run"]/e["path"]
        destination.parent.mkdir(parents=True,exist_ok=True)
        assert not destination.is_symlink()
        if destination.exists(): assert destination.read_bytes()==data
        else: destination.write_bytes(data)
        records[e["run"]+"/"+e["path"]]={"bytes":len(data),"sha256":e["sha256"]}
    manifest_checks=[]
    for run in index["runs"]:
        rows={e["path"]:e for e in index["entries"] if e["run"]==run["run"]}
        assert len(rows)==run["files"] and sum(e["bytes"] for e in rows.values())==run["original_bytes"]
        mbytes=restored[rows["ARTIFACT_MANIFEST.json"]["object_key"]]
        assert len(mbytes)==run["manifest_bytes"] and hashlib.sha256(mbytes).hexdigest()==run["manifest_sha256"]
        assert hashlib.sha1(b"blob "+str(len(mbytes)).encode()+b"\0"+mbytes).hexdigest()==run["manifest_git_blob"]
        mf=json.loads(mbytes)["files"]
        assert set(mf)==set(rows)-{"ARTIFACT_MANIFEST.json"}
        for name, identity in mf.items():
            assert identity["bytes"]==rows[name]["bytes"] and identity["sha256"]==rows[name]["sha256"],name
        manifest_checks.append({"run":run["run"],"manifest_entries":len(mf),"all_match":True})
    assert xor_count==6
    assert sum(len(v) for v in restored.values())==30238527
    assert sum(v["bytes"] for v in records.values())==75992784
report={"schema":"root.independent.hildreth-490-reception.v1","all_originals_restored":True,
        "archive_bytes":len(raw),"archive_sha256":hashlib.sha256(raw).hexdigest(),
        "archive_git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
        "zip_crc_all_passed":True,"zip_members":206,"unique_objects":203,"xor_checkpoints":6,
        "unique_original_bytes":30238527,"original_files":490,"original_bytes":75992784,
        "manifests":manifest_checks,"candidate_execution":False,
        "original_remote_stat_claimed_unchanged_by_local_restore":False,"files":records}
(root/"HILDRETH_490_ROOT_RECEPTION.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k!="files"}))
