import base64,hashlib,json,os,stat,time,zipfile
from pathlib import Path,PurePosixPath
root=Path("/tmp/ndu-unsmoothed32-delivery-recovery-ca8ebade3ce1-v1")
carrier=json.loads((root/"CARRIER_V1.json").read_bytes())
start=time.monotonic()
def gitsha(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():
  if p.read_bytes()!=b:raise ValueError("EXISTING_DIFFERENT:"+str(p))
 else:
  with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def restore(meta,name):
 data=bytearray()
 for row in meta["chunks"]:
  raw=(root/"chunks"/(row["blob"]+".json")).read_bytes()
  assert gitsha(raw)==row["blob"],"GIT_CHUNK"
  rec=json.loads(raw);b=base64.b64decode(rec["data_base64"],validate=True)
  assert row["offset"]==rec["offset"]==len(data),"OFFSET"
  assert len(b)==row["bytes"]==rec["bytes"],"CHUNK_BYTES"
  assert hashlib.sha256(b).hexdigest()==row["native_chunk_sha256"]==rec["native_chunk_sha256"],"CHUNK_SHA"
  assert rec["original_bytes"]==meta["bytes"] and rec["original_sha256"]==meta["sha256"],"ORIGINAL"
  data.extend(b)
 assert len(data)==meta["bytes"] and hashlib.sha256(data).hexdigest()==meta["sha256"],"WHOLE_BYTES"
 put(root/name,bytes(data));return bytes(data)
archive=restore(carrier["archive_transfer"],"UNSMOOTHED32_COMPLETE_ORIGINALS_V1.zip")
receipt=restore(carrier["receipt_transfer"],"ARCHIVE_RECEIPT_V1.json")
assert json.loads(receipt)==carrier["archive_receipt"],"RECEIPT"
rows=[];total=0;names=set()
with zipfile.ZipFile(root/"UNSMOOTHED32_COMPLETE_ORIGINALS_V1.zip") as z:
 for inf in z.infolist():
  p=PurePosixPath(inf.filename)
  assert inf.filename not in names and not p.is_absolute() and ".." not in p.parts and "\\" not in inf.filename,"PATH"
  assert not inf.is_dir() and not inf.flag_bits&1 and not stat.S_ISLNK(inf.external_attr>>16),"TYPE"
  assert 0<=inf.file_size<=2*1024*1024,"FILE_CAP"
  names.add(inf.filename);parts=[];size=0
  with z.open(inf) as f:
   while True:
    b=f.read(min(65536,inf.file_size-size+1))
    if not b:break
    size+=len(b);total+=len(b)
    assert size<=inf.file_size and total<=9*1024*1024,"BOUNDED_EXPANSION"
    parts.append(b)
  b=b"".join(parts);assert len(b)==inf.file_size,"MEMBER_BYTES"
  text=b.decode("utf-8")
  assert text.encode("utf-8")==b,"UTF8"
  put(root/"originals"/inf.filename,b)
  rows.append({"path":inf.filename,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":gitsha(b),"lines":text.count("\n"),"text":text})
assert len(rows)==344 and total==7326006,"ARCHIVE_TOTAL"
packet={"schema":"hepta.unsmoothed32.original-publication-packet.v1","carrier_blob":"a6dc9ce01f0d2420f6696f6f1890a9c51b593585","original_archive_sha256":carrier["archive_transfer"]["sha256"],"files":rows}
praw=(json.dumps(packet,ensure_ascii=True,indent=2)+"\n").encode()
put(root/"PUBLICATION_PACKET_V1.json",praw)
summary={"schema":"hepta.unsmoothed32.local-exact-byte-recovery.v1","archive_bytes":len(archive),"archive_sha256":hashlib.sha256(archive).hexdigest(),"receipt_bytes":len(receipt),"receipt_sha256":hashlib.sha256(receipt).hexdigest(),"members":len(rows),"expanded_bytes":total,"all_crc_verified":True,"all_member_utf8_exact":True,"packet_bytes":len(praw),"packet_sha256":hashlib.sha256(praw).hexdigest(),"packet_git_blob":gitsha(praw),"root":str(root),"top_level_manifest_paths":[r["path"] for r in rows if "/" not in r["path"]],"candidate_executions":0,"elapsed_seconds":time.monotonic()-start}
put(root/"LOCAL_RECOVERY_RECEIPT_V1.json",(json.dumps(summary,indent=2)+"\n").encode())
print(json.dumps(summary,sort_keys=True))
