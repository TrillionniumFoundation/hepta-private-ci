import base64,hashlib,io,json,zipfile
from pathlib import Path
pins={2:("2a53145df572ee72d76c5b94c72fa55b27cdc5ce49a560d8fad42ae308aecf93",186092,18),3:("b6bd8959e14cd6d812222738e6a8820076ed72b434657da16973278e64dfde50",297951,20)}
results=[]
for v,(sha,size,nfiles) in pins.items():
 root=Path("/dev/shm/hepta-env-original-archives")/("v"+str(v))
 parts=[json.loads(p.read_text()) for p in sorted(root.glob("CHUNK_*.original.json"))]
 data=bytearray();version=parts[0]["version"]
 for i,p in enumerate(parts):
  b=base64.b64decode(p["data_base64"],validate=True)
  assert p["offset"]==len(data) and p["next_offset"]==len(data)+len(b) and p["size"]==size and p["version"]==version
  assert hashlib.sha256(b).hexdigest()==p["chunk_sha256"]
  assert p["eof"]==(i==len(parts)-1)
  data.extend(b)
 raw=bytes(data);assert len(raw)==size and hashlib.sha256(raw).hexdigest()==sha
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  items=z.infolist();assert len(items)==nfiles and len(set(x.filename for x in items))==nfiles
  receipt_raw=z.read("environment_receipt.json");receipt=json.loads(receipt_raw)
  original=Path("/workspace/hepta-ndu-research/publication_queue/desktop_encoder_environment_actual_20261218")/("v"+str(v)+"_environment")/"stdout.original.json"
  assert receipt_raw==original.read_bytes() and receipt["environment_prepared"] is False
  declared=receipt["evidence"];assert set(z.namelist())==set(declared)|{"environment_receipt.json"}
  observed={}
  for item in items:
   b=z.read(item);assert len(b)==item.file_size
   h=hashlib.sha256(b).hexdigest()
   if item.filename in declared:assert declared[item.filename]=={"bytes":len(b),"sha256":h}
   observed[item.filename]={"bytes":len(b),"sha256":h}
  row={"version":v,"archive":{"bytes":len(raw),"sha256":sha,"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()},"members":observed,"member_count":len(items),"raw_member_bytes":sum(x.file_size for x in items),"environment_prepared":False,"original_stdout_matches_receipt":True,"original_version_pinned_chunks":len(parts),"science_reexecuted":False}
 with (root/"evidence.original.zip").open("xb") as f:f.write(raw)
 (root/"ROOT_RECEPTION.json").write_text(json.dumps(row,indent=2,sort_keys=True)+"\n")
 results.append({k:row[k] for k in ("version","archive","member_count","raw_member_bytes","original_stdout_matches_receipt")})
print(json.dumps(results))
