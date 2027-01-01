import os,stat,json,hashlib,struct,zlib,resource,signal,pathlib
resource.setrlimit(resource.RLIMIT_CPU,(30,30))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
signal.alarm(40)
root=pathlib.Path("/tmp/ndu-natural46-existing-prefix-review-ca8ebade3ce1-v1")
source=pathlib.Path("/tmp/ndu-natural46-collected-ca8ebade3ce1-v2/NATURAL46_COMPLETE_ORIGINALS_V1.zip")
names={"CHILD_ENTRY_GATE.json","CHILD_EXIT_RECEIPT.json","ENVIRONMENT_AFTER.json","ENVIRONMENT_BEFORE.json","EXECUTION_AUTHORIZATION.json","OUTPUT_MANIFEST.json","RESULT_READBACK.json","RUN_FREEZE.json","SOURCE_AFTER.json","SOURCE_BEFORE.json","SUPERVISION.json","SUPERVISOR_COMMAND.json","TERMINAL_GATE.json"}
fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW)
st=os.fstat(fd);assert stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_size==3145728
pieces=[];count=0
try:
 while count<=4<<20:
  part=os.read(fd,min(65536,(4<<20)+1-count))
  if not part:break
  pieces.append(part);count+=len(part)
finally:os.close(fd)
raw=b"".join(pieces)
assert len(raw)==st.st_size and hashlib.sha256(raw).hexdigest()=="4a5e0bccce67acd58e462500dfb160ece34aef0e4f639b847851784defd1d4c5"
offset=0;files=[];total=0
while offset+30<=len(raw) and len(files)<13:
 header=struct.unpack_from("<IHHHHHIIIHH",raw,offset)
 sig,version,flags,method,mt,md,crc,compressed_size,size,nl,xl=header
 assert sig==0x04034b50 and flags==0 and method==8 and nl<=300 and size<=262144
 name=raw[offset+30:offset+30+nl].decode("utf-8")
 assert name.startswith("actual/") and name.count("/")==1 and name[7:] in names
 assert all(f["path"]!=name for f in files)
 begin=offset+30+nl+xl;end=begin+compressed_size
 assert end<=len(raw)
 decoder=zlib.decompressobj(-15)
 body=decoder.decompress(raw[begin:end],size+1)
 assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
 assert len(body)==size and zlib.crc32(body)&0xffffffff==crc
 value=body.decode("utf-8");json.loads(value)
 total+=len(body);assert total<=524288
 files.append({"path":name,"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest(),"crc32":crc,"header_offset":offset,"data_offset":begin,"compressed_bytes":compressed_size,"text":value})
 offset=end
assert len(files)==13 and {f["path"][7:] for f in files}==names
root.mkdir(mode=0o700)
for f in files:
 p=root/f["path"][7:]
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 body=f["text"].encode("utf-8")
 try:
  at=0
  while at<len(body):at+=os.write(fd,body[at:])
  os.fsync(fd)
 finally:os.close(fd)
packet={"schema":"hepta.natural46.already-retained-prefix-control-originals.v1","state":"THIRTEEN_COMPLETE_LOCAL_MEMBERS_ONLY_NOT_FULL_ARCHIVE","scientific_job_id":"1a2cfe303f3-17916-56a","original_archive_sha256":"a5e9db06e72421373e05e2c7902231822a2a8e64b6618ed99186f6739e0f6cde","original_archive_bytes":38893365,"original_version":"66306:29163105:38893365:1798784106638150322:1798784106638150322","original_receipt_blob":"6be0a0d482dbb302f4e3a9a5173c6aa0b3af4b1c","prefix_path":str(source),"prefix_bytes":len(raw),"prefix_sha256":hashlib.sha256(raw).hexdigest(),"prefix_first_48_previously_received_version_bound_chunks":True,"member_header_crc_size_checked":True,"full_archive_central_directory_or_crc_checked":False,"full_archive_library_delivery":False,"files":files,"files_count":13,"file_bytes":total,"new_remote_reads":0,"scientific_replays":0,"model_or_array_imports":0}
body=(json.dumps(packet,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode()
assert len(body)<=2<<20
p=root/"NATURAL46_THIRTEEN_OUTER_ORIGINALS_V1.json"
fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
try:
 at=0
 while at<len(body):at+=os.write(fd,body[at:])
 os.fsync(fd)
finally:os.close(fd)
print(body.decode(),end="")
