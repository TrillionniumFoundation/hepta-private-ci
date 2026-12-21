import hashlib,json,os,resource,signal,stat,sys,time
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
signal.alarm(10)
started=time.monotonic()
spec=json.loads(sys.stdin.buffer.read(8193))
assert set(spec)=={"task_root","original_job_dir","files"}
assert spec["task_root"]=="/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-round2-v1"
assert spec["original_job_dir"]=="/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a297693a1a-d253-2b53"
rows=[]
for name in (spec["task_root"]+"/actual_one",spec["original_job_dir"]):
    try: st=os.lstat(name)
    except FileNotFoundError: rows.append({"path":name,"observed_present":False});continue
    row={"path":name,"observed_present":True,"directory":stat.S_ISDIR(st.st_mode),"mode":stat.S_IMODE(st.st_mode),"uid":st.st_uid,"inode":st.st_ino}
    if stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode):
        names=[]
        with os.scandir(name) as entries:
            for e in entries:
                names.append(e.name)
                if len(names)>=33:break
        row["entry_names"]=sorted(names[:32]);row["entry_list_complete"]=len(names)<33
    rows.append(row)
pins=[]
assert len(spec["files"])==4
for entry in spec["files"]:
    path=spec["task_root"]+"/"+entry["name"]
    assert os.path.realpath(path)==path and entry["bytes"]<=131072
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink==1
        with os.fdopen(fd,"rb",closefd=False) as f:data=f.read(131073)
        after=os.fstat(fd)
        assert (before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
        digest=hashlib.sha256(data).hexdigest()
        assert len(data)==entry["bytes"] and digest==entry["sha256"]
        pins.append({"path":path,"bytes":len(data),"sha256":digest})
    finally:os.close(fd)
print(json.dumps({"schema":"ROOT-round2-read-only-launch-observation.v1","observations":rows,"unchanged_source_and_input":pins,"interpreter":sys.executable,"python":sys.version,"workload_models":0,"science":0,"writes_outside_runtime_logs":0,"historical_nonexecution_proved":False,"wall_seconds":time.monotonic()-started},sort_keys=True),flush=True)
