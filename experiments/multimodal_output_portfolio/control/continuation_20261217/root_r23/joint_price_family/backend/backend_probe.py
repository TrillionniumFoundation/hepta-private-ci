"""Read existing backend identity under the normal private CPU profile; no model."""
import hashlib, importlib.metadata, json, os, resource, stat, sys, time
WALL0=time.monotonic()
def need(value,why):
    if not value: raise ValueError(why)
def sha(value): return hashlib.sha256(value).hexdigest()
def read_whole(path,size,digest):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_uid==os.getuid() and stat.S_IMODE(before.st_mode)==0o600 and before.st_nlink==1 and before.st_size==size,"private exact input")
        body=os.read(fd,size+1);after=os.fstat(fd)
        need(len(body)==size and sha(body)==digest and (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"whole stable input")
        return body
    finally: os.close(fd)
def main():
    need(len(sys.argv)==1,"zero argv")
    root=os.environ.get("HEPTA_PRIVATE_INPUT_ROOT","")
    att=os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION","")
    need(os.path.isabs(root) and os.path.realpath(root)==root and os.path.isabs(att) and os.path.basename(att)=="hepta-input-attestation.json" and os.path.realpath(att)==att,"existing private protocol")
    raw=read_whole(os.path.join(root,"BACKEND_REQUEST.json"),258,"049d108d2f784ff24158c9db95ff8cba6f5ea0242be67507d37542ad4beb298c")
    request=json.loads(raw)
    need(request["owning_task"]=="ndu-j1-colab-backend-profile-v1","fixed probe task")
    limits={k:list(resource.getrlimit(getattr(resource,"RLIMIT_"+k))) for k in ("CPU","AS","FSIZE","NOFILE","CORE")}
    need(limits=={"CPU":[45,46],"AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],"NOFILE":[64,64],"CORE":[0,0]} and len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)>=15,"unchanged actual private CPU profile")
    for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
        os.environ[key]="1"
    sys.dont_write_bytecode=True
    result={"schema":"hepta.j1.backend-profile-observation.v1","probe_completed":True,"backend_ready":False,"python":sys.version.split()[0],"torch":None,"torch_package_version":None,"device":"cpu","actual_limits":limits,"affinity":sorted(os.sched_getaffinity(0)),"model_calls":0,"encoder_calls":0,"backward_calls":0,"optimizer_calls":0,"dependency_installations":0,"source_bytes_sha256":sha(open(__file__,"rb").read()) if os.path.isfile(__file__) else None}
    try:
        result["torch_package_version"]=importlib.metadata.version("torch")
        import torch
        torch.set_num_threads(1);torch.set_num_interop_threads(1)
        x=torch.tensor([1.0,2.0],dtype=torch.float32,device="cpu")
        need(torch.equal(x+x,torch.tensor([2.0,4.0],dtype=torch.float32)),"existing CPU scalar arithmetic")
        result.update(backend_ready=True,torch=torch.__version__,torch_config_sha256=sha(torch.__config__.show().encode()),torch_threads=[torch.get_num_threads(),torch.get_num_interop_threads()],probe_scalar_elements=2)
    except Exception as error:
        result["backend_error"]={"type":type(error).__name__,"message":str(error)[:2048]}
    need(time.process_time()<38 and time.monotonic()-WALL0<48,"bounded observation publication")
    result.update(actual_cpu_seconds=time.process_time(),actual_wall_seconds=time.monotonic()-WALL0,peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    body=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")
    need(len(body)<=16384,"small runtime observation")
    path=os.path.join(os.path.dirname(att),"J1_BACKEND.json")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(body)
        while view:
            n=os.write(fd,view);need(n>0,"complete write");view=view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    need(read_whole(path,len(body),sha(body))==body,"whole runtime observation readback")
    print(json.dumps({"schema":"hepta.j1.backend-profile-terminal.v1","probe_completed":True,"backend_ready":result["backend_ready"],"result":{"name":"J1_BACKEND.json","bytes":len(body),"sha256":sha(body)}},sort_keys=True),flush=True)
if __name__=="__main__": main()
