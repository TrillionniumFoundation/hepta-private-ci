import hashlib,json,os,resource,signal,stat,struct,time
from pathlib import Path
ROOT=Path("/home/qq/.local/share/hepta-research/laya-fixed-base-byte-recovery-cd3d-20261129-v1")
SOURCE=ROOT/"model.safetensors";OUT=ROOT/"base3_raw_v1"
EXPECTED_SHA="9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204"
EXPECTED_SIZE=643835514
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU,(20,20))
resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2))
signal.alarm(25)
started=time.monotonic()
receipt_bytes=(ROOT/"RECOVERY_RESULT_V1.json").read_bytes()
assert hashlib.sha256(receipt_bytes).hexdigest()=="2b40ba2d42ad00680c6f40407fdc18bfe2ae132e414281dab1be9d3ea43c7903"
receipt=json.loads(receipt_bytes);assert receipt["sha256"]==EXPECTED_SHA and receipt["bytes"]==EXPECTED_SIZE
fd=os.open(SOURCE,os.O_RDONLY|os.O_NOFOLLOW)
with os.fdopen(fd,"rb") as f:
 before=os.fstat(f.fileno())
 assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==EXPECTED_SIZE
 h=hashlib.sha256()
 while True:
  b=f.read(1024**2)
  if not b:break
  h.update(b)
 assert h.hexdigest()==EXPECTED_SHA
 f.seek(0);n=struct.unpack("<Q",f.read(8))[0]
 assert 2<=n<=262144 and 8+n<EXPECTED_SIZE
 header=f.read(n);assert len(header)==n
 metadata=json.loads(header)
 targets=[]
 for name,shape in [("scorer.3.weight",[1,768]),("scorer.3.bias",[1])]:
  row=metadata[name];assert row["shape"]==shape and row["dtype"] in ("F16","F32")
  first,last=row["data_offsets"];assert type(first)==int and type(last)==int and 0<=first<last<=EXPECTED_SIZE-8-n
  width={"F16":2,"F32":4}[row["dtype"]];count=1
  for d in shape:count*=d
  assert last-first==count*width
  f.seek(8+n+first);raw=f.read(last-first);assert len(raw)==last-first
  targets.append((name,row,raw,[8+n+first,8+n+last]))
 after=os.fstat(f.fileno())
 assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
OUT.mkdir(mode=0o700)
def save(name,body):
 path=OUT/name
 with path.open("xb") as f:f.write(body);f.flush();os.fsync(f.fileno())
 return {"file":name,"path":str(path),"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
head=save("BASE_SAFETENSORS_HEADER.json",header)
rows=[]
for name,row,raw,absolute in targets:
 record=save(name+".raw",raw)
 record.update({"tensor_name":name,"dtype":row["dtype"],"shape":row["shape"],"relative_data_offsets":row["data_offsets"],"absolute_data_offsets":absolute,"encoding":"original serialized tensor bytes; not converted"})
 rows.append(record)
result={"schema":"hepta.laya.base3-original-byte-extract.v1","status":"PASS_ORIGINAL_BASE3_BYTE_CUSTODY","source_path":str(SOURCE),"source_bytes":EXPECTED_SIZE,"source_sha256":EXPECTED_SHA,"source_complete_sha_rechecked_on_same_stable_fd":True,"source_stat":{"dev":str(before.st_dev),"ino":str(before.st_ino),"size":before.st_size,"mtime_ns":str(before.st_mtime_ns),"ctime_ns":str(before.st_ctime_ns)},"recovery_receipt_sha256":hashlib.sha256(receipt_bytes).hexdigest(),"header_length":n,"header":head,"tensors":rows,"seconds":time.monotonic()-started,"numeric_tensor_decodes":0,"encoder_or_nn_forwards":0,"labels_read":0,"training":0,"parent_logits_subtracted":False,"raw_only_not_fp32_suffix_qualification":True}
body=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode();r=save("BASE3_RAW_CUSTODY_V1.json",body)
fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps({"receipt":r,"result":result},sort_keys=True),flush=True)
