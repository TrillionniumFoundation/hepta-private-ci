from pathlib import Path
import hashlib,json,os,sys
os.umask(0o077)
r=Path('/home/qian-qi/wsp-bd719729-q29-meta-colab-qiqian-v1')
r.mkdir(mode=0o700,exist_ok=False)
data=sys.stdin.buffer.read(1048577)
assert len(data)==700000 and hashlib.sha256(data).hexdigest()=='993ff26cc23aeca9aecf0464fc422cea8206155da4a0413b51db9c1a4072a80d'
p=r/'source.part0'
with p.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
assert p.read_bytes()==data
print(json.dumps({'status':'STAGED_PART_NOT_EXECUTED','part':0,'path':str(p),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'cloud_dispatches':0,'target_loads':0}))
