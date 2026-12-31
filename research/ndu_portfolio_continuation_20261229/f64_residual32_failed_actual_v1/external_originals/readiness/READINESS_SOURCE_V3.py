import hashlib,json,os,stat,time
CFG=json.loads("{\"parent\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution\",\"cwd_name\":\"f64_residual32_rog_actual_v1\",\"members\":[{\"path\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/f64_residual32_rog_capsule_source_v2.py\",\"bytes\":226011,\"sha256\":\"0f8ca84a7c1099a21726396162a5137dd40d70af8d5ab8f7c8f9afb6f007b807\"},{\"path\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/f64_residual32_rog_capsule_packet_v2.json\",\"bytes\":745405,\"sha256\":\"888976f90147f5941d8bf464ae8a651af6d55d16e60805885f9a1a9f214dca5f\"},{\"path\":\"/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/f64_residual32_rog_capsule_run_v2.json\",\"bytes\":36156,\"sha256\":\"07646f8591d12da754cd5aca960dc13f33a504bb12abdda79ddf4421d3bc2b8a\"}],\"python\":{\"path\":\"/usr/bin/python3.12\",\"bytes\":8020928,\"sha256\":\"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f\"}}")
started=time.monotonic()
def deadline():
    if time.monotonic()-started>=20.0: raise TimeoutError("ADMISSION_DEADLINE")
def fingerprint(path,expected):
    deadline()
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:
            raise ValueError("REGULAR_SINGLE_LINK")
        h=hashlib.sha256();size=0
        while True:
            block=os.read(fd,65536)
            if not block: break
            size+=len(block)
            if size>expected["bytes"]: raise ValueError("SOURCE_SIZE")
            h.update(block);deadline()
        after=os.fstat(fd)
        fields=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if fields(before)!=fields(after) or size!=expected["bytes"] or h.hexdigest()!=expected["sha256"]:
            raise ValueError("SOURCE_IDENTITY")
        return dict(path=path,size=size,sha256=h.hexdigest(),version=":".join(map(str,fields(after))))
    finally: os.close(fd)
if 0 not in os.sched_getaffinity(0): raise ValueError("CPU_ZERO_UNAVAILABLE")
source=[fingerprint(m["path"],m) for m in CFG["members"]]
python=fingerprint(CFG["python"]["path"],CFG["python"])
fd=os.open("/",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
try:
    for component in CFG["parent"].split("/")[1:]:
        new=os.open(component,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
        os.close(fd);fd=new
    v=os.fstatvfs(fd);free=v.f_bavail*v.f_frsize
    if free<1073741824: raise ValueError("FREE_DISK_BELOW_ONE_GIB")
    try: os.stat(CFG["cwd_name"],dir_fd=fd,follow_symlinks=False)
    except FileNotFoundError: pass
    else: raise ValueError("ACTUAL_CWD_ALREADY_EXISTS")
    deadline()
    os.mkdir(CFG["cwd_name"],mode=0o700,dir_fd=fd)
    child=os.open(CFG["cwd_name"],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
    try:
        s=os.fstat(child)
        if os.listdir(child) or stat.S_IMODE(s.st_mode)!=0o700 or s.st_uid!=os.getuid():
            raise ValueError("FRESH_CWD_IDENTITY")
        actual=dict(path=CFG["parent"]+"/"+CFG["cwd_name"],device=s.st_dev,inode=s.st_ino,mode=stat.S_IMODE(s.st_mode),uid=s.st_uid,empty=True,created_by_this_call=True)
        os.fsync(child)
    finally: os.close(child)
    os.fsync(fd);deadline()
finally: os.close(fd)
print(json.dumps(dict(schema="hepta.f64_rog.fresh_admission.v3",passed=True,source=source,python=python,cpu_zero_available=True,free_disk_bytes=free,actual_cwd=actual,elapsed_seconds=time.monotonic()-started,scientific_executions=0,original_mirror_state="UNKNOWN"),sort_keys=True))
