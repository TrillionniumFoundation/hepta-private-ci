import os,sys,stat,hashlib,json,resource
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
resource.setrlimit(resource.RLIMIT_AS,(128*1024*1024,128*1024*1024))
root="/home/qq/.local/share/hepta-research/laya-s3-fixed-prefix-qualification-20261129-v2"
expected=[("FINAL_CI_BINDING_PART1_RECEIPT_V1.json",1039,"466385a9546c712d38160c9a00aea2aefd5fcffd088b6615800301bf3dd3adc9"),("FINAL_CI_BINDING_PART2_RECEIPT_V1.json",1041,"fa2718733d22408e82c7499dd460fd36878c7359666020db973a4ce0cea0db2a"),("FINAL_PROTOCOL_PLAN_PREPARATION_V1.json",799,"980f7c1014ac4cf33e66246cce2f31782a426cdccfd684fcc353372b6d11cf29")]
out=[]
for name,size,digest in expected:
    fd=os.open(root+"/"+name,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==size
        raw=os.read(fd,size+1)
        assert len(raw)==size and os.read(fd,1)==b""
        after=os.fstat(fd)
        assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
        assert hashlib.sha256(raw).hexdigest()==digest
        out.append({"name":name,"bytes":len(raw),"sha256":digest,"content":raw.decode("utf-8")})
    finally:
        os.close(fd)
print(json.dumps({"status":"PASS_READ_ONLY_FINAL_BINDING_RECEIPTS","files":out,"scientific_invocations":0},sort_keys=True),flush=True)
