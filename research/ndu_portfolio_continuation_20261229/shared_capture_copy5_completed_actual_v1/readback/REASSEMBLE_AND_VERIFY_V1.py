"""Reassemble native-read bytes and verify retained archive members; no scientific imports."""
import base64,hashlib,json,os,zipfile
from pathlib import Path
ROOT=Path("/tmp/ndu-runtime-ca8ebade3ce1/copy5_original_transfer_v2")
OUT=ROOT/"originals"
OUT.mkdir(mode=0o700)
expected={
"READBACK_SUMMARY_V1.json":(1822,"a793878bfdfa6611951c71149b22657401e1bacc4365924017404c45768eb26d"),
"PUBLIC_ORIGINALS_MANIFEST_V1.json":(62300,"33d3f7df703c941780f94191ed74ab163bcff6a085bb21813b156b211baba057"),
"PRIVATE_NEW_OUTPUTS_MANIFEST_V1.json":(13704,"cc6298e7730fa3c752e81d1121a99eff3f6d9b5467566ee462b0dd08fd147945"),
"PUBLIC_ORIGINALS_V1.zip":(795877,"7a76a8858b6356f4d48fe69bf307395da0064030a2f3b566f8dece65330442ea"),
"PRIVATE_NEW_OUTPUTS_V1.zip":(137935,"2a87e7ac3c9382e92395037435f8a6a4d895ab85c97f56a33c427eda44734218"),
"ORIGINAL_IDENTITIES_V1.json":(353719,"c38406d9411f197f55f2cab5509957b6aa6e566cc655e2c0a98295666733f182")}
small=json.loads((ROOT/"native_small_original_response_v1.json").read_bytes())
data={Path(f["path"]).name:f["text"].encode() for f in small["files"]}
groups={}
for p in (ROOT/"chunks").glob("*.json"):
 row=json.loads(p.read_bytes());raw=base64.b64decode(row["data_base64"],validate=True)
 assert hashlib.sha256(raw).hexdigest()==row["chunk_sha256"]
 assert len(raw)==row["next_offset"]-row["offset"]
 groups.setdefault(Path(row["path"]).name,[]).append((row,raw))
chunk_rows=[]
for name,rows in groups.items():
 rows.sort(key=lambda x:x[0]["offset"]);offset=0;parts=[];version=rows[0][0]["version"]
 for row,raw in rows:
  assert row["offset"]==offset and row["version"]==version
  offset=row["next_offset"];parts.append(raw);chunk_rows.append({k:v for k,v in row.items() if k!="data_base64"})
 assert rows[-1][0]["eof"] and offset==rows[-1][0]["size"]
 data[name]=b"".join(parts)
assert set(data)==set(expected)
identities=[]
for name,raw in data.items():
 size,sha=expected[name];assert len(raw)==size and hashlib.sha256(raw).hexdigest()==sha
 with (OUT/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 os.chmod(OUT/name,0o600);identities.append({"path":name,"bytes":size,"sha256":sha})
summ=json.loads(data["READBACK_SUMMARY_V1.json"])
pub=json.loads(data["PUBLIC_ORIGINALS_MANIFEST_V1.json"])
priv=json.loads(data["PRIVATE_NEW_OUTPUTS_MANIFEST_V1.json"])
archives=[]
for name in ("PUBLIC_ORIGINALS_V1.zip","PRIVATE_NEW_OUTPUTS_V1.zip"):
 with zipfile.ZipFile(OUT/name) as z:
  names=z.namelist();assert len(set(names))==len(names)
  rows=[]
  for i in z.infolist():
   assert not i.is_dir() and not Path(i.filename).is_absolute() and ".." not in Path(i.filename).parts
   b=z.read(i.filename);rows.append({"relative_path":i.filename,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"crc32":i.CRC})
  archives.append({"path":name,"members":rows,"count":len(rows),"uncompressed_bytes":sum(x["bytes"] for x in rows),"crc_checked":True})
checkpub={r["relative_path"]:(r["bytes"],r["sha256"]) for r in pub["files"]}
assert len(checkpub)==260
assert {r["relative_path"]:(r["bytes"],r["sha256"]) for r in archives[0]["members"]}==checkpub
result={"schema":"hepta.copy5-native-transfer-readback.v1","passed":True,"files":identities,
 "native_chunks":chunk_rows,"archives":archives,"public260_exact":True,
 "source_scientific_reexecuted":False,"database_deserialized":False,
 "private_manifest":priv,"original_summary":summ}
b=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
with (ROOT/"TRANSFER_READBACK_V1.json").open("xb") as f:f.write(b)
print(json.dumps({"passed":True,"original_count":len(data),"original_bytes":sum(map(len,data.values())),
 "chunks":len(chunk_rows),"archives":[{k:v for k,v in x.items() if k!="members"} for x in archives],
 "report_bytes":len(b),"report_sha256":hashlib.sha256(b).hexdigest(),"private_keys":list(priv)}))
