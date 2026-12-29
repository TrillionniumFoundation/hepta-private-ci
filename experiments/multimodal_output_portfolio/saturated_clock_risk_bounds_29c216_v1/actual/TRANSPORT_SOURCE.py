import gzip,hashlib,json,os,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(20,25))
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
base=Path("/home/qian-qi/work/ndu-saturated-clock-risk-29c21622-v1")
src=base/"risk_bounds_first_v1.original.zip"
dst=base/"risk_bounds_first_v1.original.zip.transport.gz"
before=src.stat()
raw=src.read_bytes()
assert len(raw)==7286965
digest=hashlib.sha256(raw).hexdigest()
assert digest=="4cdc951b6756738617ac595233ddf50fe71f8788f2da228e38952513e2c71a4d"
assert src.stat()==before
with dst.open("xb") as out:
    with gzip.GzipFile(filename="",mode="wb",fileobj=out,mtime=0,compresslevel=6) as g:
        g.write(raw)
    out.flush();os.fsync(out.fileno())
with gzip.open(dst,"rb") as g:
    restored=g.read(7286966)
assert restored==raw
packed=dst.read_bytes()
assert src.read_bytes()==raw and src.stat()==before
print(json.dumps({"schema":"ndu.lossless-original-transport.v1","source":{"path":str(src),"bytes":len(raw),"sha256":digest},"transport":{"path":str(dst),"bytes":len(packed),"sha256":hashlib.sha256(packed).hexdigest()},"roundtrip_full_bytes_equal":True,"science_calls":0}))
