import base64,gzip,hashlib,json,os,stat,sys,tempfile
from pathlib import Path
def ident(raw):
 return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())
def check(value,message):
 if not value: raise ValueError(message)
def save(path,raw):
 with path.open("xb") as f: f.write(raw)
 os.chmod(path,0o600)
request=json.loads(sys.stdin.read())
root=Path(tempfile.mkdtemp(prefix="hepta-owner-native-gzip-15494426978-fadf-")).resolve()
os.chmod(root,0o700)
save(root/"CONTAINER_READER.py",request["reader"].encode())
records=[]
for entry in request["files"]:
 check(Path(entry["name"]).name==entry["name"],"unexpected output name")
 if "data_base64" in entry:
  raw=base64.b64decode(entry["data_base64"],validate=True)
 else:
  with open(entry["path"],"rb") as stream: raw=stream.read(entry["bytes"]+1)
 check(ident(raw)=={k:entry[k] for k in ["bytes","sha256","git_blob"]},"raw input identity differs")
 packed=gzip.compress(raw,compresslevel=9,mtime=0)
 check(gzip.decompress(packed)==raw,"standard gzip roundtrip differs")
 save(root/(entry["name"]+".gz"),packed)
 records.append(dict(name=entry["name"]+".gz",raw=ident(raw),gzip=ident(packed)))
private=root/"PRIVATE_PROCESS"
private.mkdir(mode=0o700)
private_records=[]
for entry in request["private"]:
 raw=base64.b64decode(entry["data_base64"],validate=True)
 check(Path(entry["name"]).name==entry["name"] and ident(raw)=={k:entry[k] for k in ["bytes","sha256","git_blob"]},"private receipt identity differs")
 save(private/entry["name"],raw)
 private_records.append(dict(name=entry["name"],**ident(raw)))
receipt=dict(status="verified",records=records,private_records=private_records,native_or_model_or_archive_code_execution=False,container_reader=ident(request["reader"].encode()))
save(root/"CONTAINER_READBACK.json",(json.dumps(receipt,indent=2)+"\n").encode())
print(json.dumps(dict(output=str(root),**receipt)))
