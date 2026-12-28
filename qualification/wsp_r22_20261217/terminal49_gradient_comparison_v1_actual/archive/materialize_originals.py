from pathlib import Path
import base64,hashlib,json,io,zipfile,os
root=Path("/tmp/wsp-r22-gradient-actual-ef7f2d66edc9")
os.umask(0o077)
doc=json.loads((root/"PRIVATE_TRANSFER.json").read_bytes())
chunks=[];offset=0
for c in doc["chunks"]:
    b=base64.b64decode(c["data_base64"],validate=True)
    assert c["offset"]==offset and c["next_offset"]==offset+len(b)
    assert hashlib.sha256(b).hexdigest()==c["chunk_sha256"]
    chunks.append(b);offset+=len(b)
raw=b"".join(chunks)
assert len(raw)==doc["bytes"] and hashlib.sha256(raw).hexdigest()==doc["sha256"]
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    names=z.namelist();pins=doc["original_export_receipt"]["files"]
    assert names==sorted(pins) and len(names)==32 and z.testzip() is None
    extracted={}
    for name in names:
        p=Path(name)
        assert not p.is_absolute() and ".." not in p.parts
        b=z.read(name)
        assert {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}==pins[name]
        extracted[name]=b
out=root/"private_originals";out.mkdir(mode=0o700,exist_ok=False)
for name,b in extracted.items():
    p=out/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
(root/"PRIVATE_ORIGINALS.zip").write_bytes(raw)
public=root/"public";public.mkdir(mode=0o700,exist_ok=False)
for name,b in extracted.items():
    if "/" not in name:
        (public/("REMOTE_MANIFEST.json" if name=="MANIFEST.json" else name)).write_bytes(b)
summary={"archive":{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"path":str(root/"PRIVATE_ORIGINALS.zip")},
"members":len(extracted),"original_bytes":sum(map(len,extracted.values())),"all_member_sha_and_zip_crc_verified":True,
"scientific_calls":0,"public_files":[p.name for p in public.iterdir()]}
(root/"RECOVERY.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
print(json.dumps(summary,sort_keys=True))
