import base64,hashlib,io,json,os,zipfile
from pathlib import Path,PurePosixPath
root=Path("/tmp/ndu-m20-publication-ca8ebade3ce1-v1")
inp=json.loads((root/"RECOVERY_INPUT_V1.json").read_bytes())
def pin(data): return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
by={}
for row in inp["chunks"]:
    data=row["raw_text"].encode();assert pin(data)["git_blob"]==row["meta"]["blob"]
    obj=json.loads(data); b=base64.b64decode(obj["data_base64"],validate=True)
    assert len(b)==obj["bytes"] and hashlib.sha256(b).hexdigest()==obj["native_chunk_sha256"]
    by.setdefault(obj["file"],[]).append((obj["offset"],b))
files={}
for kind,values in by.items():
    values.sort();full=bytearray()
    for offset,data in values:
        assert offset==len(full);full.extend(data)
    transfer=inp["carrier"]["archive_transfer" if kind=="archive" else "receipt_transfer"]
    assert len(full)==transfer["bytes"] and hashlib.sha256(full).hexdigest()==transfer["sha256"]
    files[kind]=bytes(full)
    with (root/("MULTIMODAL20_COMPLETE_ORIGINALS_V1.zip" if kind=="archive" else "ARCHIVE_RECEIPT_V1.json")).open("xb") as f:f.write(full)
assert pin(files["archive"])["sha256"]=="21e3077d911190f1cde5fa3b3ebfa064dd5977a202334390453434f8fd3ae8f8"
rows=[];content={}
z=zipfile.ZipFile(io.BytesIO(files["archive"]))
try:
    infos=z.infolist();assert len(infos)==259 and len({i.filename for i in infos})==259
    assert sum(i.file_size for i in infos)==1837405
    for i in infos:
        rel=PurePosixPath(i.filename)
        assert not rel.is_absolute() and ".." not in rel.parts and not i.is_dir()
        assert 0<=i.file_size<=4<<20
        f=z.open(i)
        try: data=f.read(i.file_size+1)
        finally: f.close()
        assert len(data)==i.file_size
        text=data.decode("utf-8");content[i.filename]=data
        rows.append({"path":i.filename,"text":text,"lines":len(text.splitlines()),**pin(data)})
    manifest=json.loads(content["capture/ARCHIVE_MANIFEST_V1.json"])
    assert len(manifest["originals"])==258
    assert set(content)=={r["path"] for r in manifest["originals"]}|{"capture/ARCHIVE_MANIFEST_V1.json"}
    for r in manifest["originals"]:
        p=pin(content[r["path"]]);assert (p["bytes"],p["sha256"])==(r["bytes"],r["sha256"])
finally: z.close()
result={"schema":"hepta.m20.exact-originals-publication-input.v1","carrier_blob":"0e9d101990b04a9527ce9cc125cebec5f6a3c23b",
    "archive":pin(files["archive"]),"members":259,"all_crc_sha256_exact":True,"scientific_executions_added":0,"files":rows}
body=(json.dumps(result,ensure_ascii=True,separators=(",",":"))+"\n").encode()
out=root/"PUBLICATION_INPUT_V1.json"
with out.open("xb") as f:f.write(body);f.flush();os.fsync(f.fileno())
print(json.dumps({"packet":str(out),**pin(body),"members":len(rows),"original_bytes":sum(r["bytes"] for r in rows)}),flush=True)
