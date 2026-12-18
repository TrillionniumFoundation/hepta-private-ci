import pathlib,sys,json,hashlib,urllib.request,urllib.parse,signal,zipfile,io
signal.alarm(55)
url=json.loads(sys.stdin.readline(8193)); assert isinstance(url,str) and len(url)<8192 and urllib.parse.urlparse(url).scheme=="https"
root=pathlib.Path("/dev/shm/hepta-ndu-repo-audit-publication/cache_v3_actual_50373299389");root.mkdir(parents=True,exist_ok=False)
expected_size=1461857;expected_sha="33c88aafaa4994989a9b620f2df54063310734eba88799c2ada4290469772109"
def ident(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
with urllib.request.urlopen(url,timeout=25) as response:
 body=response.read(expected_size+1)
assert len(body)==expected_size and hashlib.sha256(body).hexdigest()==expected_sha
(root/"original_artifact.zip").write_bytes(body)
inventory=[]
out=root/"originals";out.mkdir()
with zipfile.ZipFile(io.BytesIO(body)) as z:
 infos=z.infolist();assert len(infos)<=4096 and len(set(x.filename for x in infos))==len(infos)
 assert sum(x.file_size for x in infos)<=67108864
 for x in infos:
  p=pathlib.PurePosixPath(x.filename);assert not p.is_absolute() and ".." not in p.parts and "\\" not in x.filename and "\0" not in x.filename
  assert ((x.external_attr>>16)&0o170000) in (0,0o100000,0o040000) and x.file_size<=16777216
  if x.is_dir():continue
  b=z.read(x);assert len(b)==x.file_size
  dst=out.joinpath(*p.parts);dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(b)
  inventory.append({"path":x.filename,"crc":x.CRC,**ident(b)})
 assert z.testzip() is None
r={"schema":"hepta.cache-v3.original-zip-reception.v1","zip":ident(body),"all_crc_verified":True,"file_count":len(inventory),"uncompressed_bytes":sum(x["bytes"] for x in inventory),"members":inventory,"candidate_executed":False,"science_executed":False,"network_source":"normal GitHub download_workflow_artifact returned exact original ZIP"}
(root/"RECEPTION_ZIP.json").write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n")
interesting=[x["path"] for x in inventory if any(k in x["path"] for k in ("receipt","junit","manifest","just_fix","just_test","build_cli","post_format"))]
print(json.dumps({"root":str(root),"zip":r["zip"],"file_count":r["file_count"],"uncompressed_bytes":r["uncompressed_bytes"],"interesting":interesting}))
