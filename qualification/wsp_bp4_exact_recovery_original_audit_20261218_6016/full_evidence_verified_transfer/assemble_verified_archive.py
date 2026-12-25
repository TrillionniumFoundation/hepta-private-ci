"""Verify original read-only transfer bytes. Does not import archived source."""
import base64, hashlib, json, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path(__file__).resolve().parent
def unpack(response):
    if response.get("structuredContent"): return response["structuredContent"]
    for c in response.get("content",[]):
        if c.get("type")=="text":
            try:return json.loads(c["text"])
            except json.JSONDecodeError:pass
    return {}
def main():
    p=json.loads((ROOT/"TRANSFER_PROTOCOL.json").read_bytes()); chunks={}; attempts=[]; failures=[]
    for f in sorted(ROOT.glob("read_batch_*.private.json")):
        for a in json.loads(f.read_bytes()):
            attempts.append(a);r=a["response"];req=a["request"]
            assert req["host"]==p["host"] and req["path"]==p["path"] and req["expected_version"]==p["version"]
            if r.get("isError"):failures.append({"batch":f.name,"chunk_index":a["chunk_index"],"attempt":a.get("attempt",1),"response":r});continue
            q=unpack(r);off=req["offset"];b=base64.b64decode(q["data_base64"],validate=True)
            assert q["version"]==p["version"] and q["size"]==p["bytes"] and q["offset"]==off
            assert len(b)==min(p["chunk_bytes"],p["bytes"]-off) and q["next_offset"]==off+len(b)
            assert q["eof"]==(off+len(b)==p["bytes"]) and hashlib.sha256(b).hexdigest()==q["chunk_sha256"]
            assert off%p["chunk_bytes"]==0 and off//p["chunk_bytes"]==a["chunk_index"]
            if off in chunks:assert chunks[off]==b
            chunks[off]=b
    needed=list(range(0,p["bytes"],p["chunk_bytes"]));assert sorted(chunks)==needed
    data=b"".join(chunks[o] for o in needed)
    assert len(data)==p["bytes"] and hashlib.sha256(data).hexdigest()==p["sha256"]
    dest=ROOT/"Hepta_Fit53_BP4_Centered_Pair_Original_Actor_Full_Evidence_20261218.private.zip"
    if dest.exists():assert dest.read_bytes()==data
    else:
        with dest.open("xb") as f:f.write(data)
    with zipfile.ZipFile(dest) as z:
        names=z.namelist();assert len(names)==len(set(names))==p["expected_zip_members"]
        assert sum(v.file_size for v in z.infolist())<=512*1024*1024
        for item in z.infolist():
            rel=PurePosixPath(item.filename)
            assert not rel.is_absolute() and ".." not in rel.parts and "\\" not in item.filename
            assert (item.external_attr>>16)&0o170000!=0o120000
        candidates=[n for n in names if PurePosixPath(n).name=="ALL_EVIDENCE_MANIFEST.json"]
        detail=[]
        for n in candidates:
            raw=z.read(n);j=json.loads(raw)
            detail.append({"path":n,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"keys":list(j) if isinstance(j,dict) else None,"first_rows":j.get("files",[])[:2] if isinstance(j,dict) else j[:2]})
    result={"schema":"hepta.readonly-transfer-assembly.v1","archive_path":str(dest),"archive_bytes":len(data),"archive_sha256":hashlib.sha256(data).hexdigest(),"unique_chunks":len(chunks),"read_attempts":len(attempts),"read_failures":len(failures),"zip_members":len(names),"manifest_candidates":detail,"model_forwards":0,"optimizer_calls":0,"scientific_results_recomputed":False}
    (ROOT/"TRANSFER_ASSEMBLY.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    (ROOT/"READ_FAILURES.private.json").write_text(json.dumps(failures,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result))
if __name__=="__main__":main()

