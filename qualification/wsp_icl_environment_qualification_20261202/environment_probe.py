"""Bounded cloud environment qualification; no model, training or package installation."""
import hashlib, importlib.metadata, json, os, resource, shutil, socket, subprocess, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path
RID="wsp3faicl-envq1-20261202-v1"
HOSTS=("huggingface.co","files.pythonhosted.org","api.kaggle.com")
FETCHES=(
("https://huggingface.co/Qwen/Qwen2.5-0.5B/resolve/060db6499f32faf8b98477b0a26969ef7d8b9987/config.json",681,"479dcf0c5286339e41ad3992cd08ae88a467c4187587936248e2b7c96283484b"),
("https://files.pythonhosted.org/packages/cb/bd/1a875e0d592d447cbc02805fd3fe0f497714d6a2583f59d14fa9ebad96eb/huggingface_hub-0.36.0-py3-none-any.whl",566094,"7bcc9ad17d5b3f07b57c78e79d527102d08313caa278a641993acddcb894548d"))
def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(x):return (json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
def create(p,b):
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
    return {"bytes":len(b),"sha256":sha(b)}
def probe(kind,index):
    wall,cpu=time.monotonic(),time.process_time()
    r={"kind":kind,"index":index,"ok":False,"new_model_calls":0,"new_tensor_workloads":0,"new_fit_calls":0,"received_bytes":0}
    try:
        if kind=="dns":
            r["host"]=HOSTS[index]
            rows=socket.getaddrinfo(HOSTS[index],443,type=socket.SOCK_STREAM)
            r["addresses"]=sorted({x[4][0] for x in rows})[:16];r["ok"]=bool(rows)
        elif kind=="https":
            url,n,h=FETCHES[index];r.update(url=url,expected_bytes=n,expected_sha256=h,download_requests=1)
            request=urllib.request.Request(url,headers={"Accept-Encoding":"identity","User-Agent":"HeptaRuntime-ICL-qualification/1"})
            with urllib.request.urlopen(request,timeout=20) as response:
                r.update(http_status=response.status,final_url=response.url,http_content_length=response.headers.get("Content-Length"))
                b=response.read(n+1);r.update(received_bytes=len(b),sha256=sha(b))
                assert response.status==200 and len(b)==n and sha(b)==h
            r["ok"]=True
        elif kind=="torch":
            import torch
            r.update(version=str(torch.__version__),source=str(Path(torch.__file__).resolve()),compiled_cuda=torch.version.cuda,
                     cuda_is_available=torch.cuda.is_available(),device_count=torch.cuda.device_count(),devices=[])
            for i in range(r["device_count"]):
                p=torch.cuda.get_device_properties(i)
                r["devices"].append({"index":i,"name":p.name,"total_memory_bytes":p.total_memory,"major":p.major,"minor":p.minor})
            r["ok"]=True
        elif kind=="nvidia_smi":
            path=shutil.which("nvidia-smi");r["executable"]=path
            if path is None:raise FileNotFoundError("nvidia-smi absent")
            x=subprocess.run([path,"--query-gpu=index,name,memory.total,driver_version","--format=csv,noheader,nounits"],
                             stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=8,check=False)
            r.update(exit_code=x.returncode,stdout=x.stdout[:8192].decode("utf8","replace"),stderr=x.stderr[:8192].decode("utf8","replace"))
            assert len(x.stdout)<=8192 and len(x.stderr)<=8192 and x.returncode==0
            r["ok"]=True
        else:raise ValueError("unknown fixed probe")
    except Exception as e:r["error"]={"type":type(e).__name__,"message":str(e)[:1000]}
    r["cost"]={"wall_seconds":time.monotonic()-wall,"CPU_seconds":time.process_time()-cpu,
               "max_self_RSS_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    print(json.dumps(r,sort_keys=True,allow_nan=False),flush=True)
def main():
    wall,cpu=time.monotonic(),time.process_time();os.umask(0o077)
    work=Path(tempfile.mkdtemp(prefix="hepta-icl-env-"));output=Path("/kaggle/working");assert output.is_dir()
    source=Path(__file__).read_bytes();create(work/"environment_probe.py",source)
    r={"schema":"hepta.icl.environment-qualification.v1","request_id":RID,"source":{"bytes":len(source),"sha256":sha(source)},
       "python":sys.version,"executable":sys.executable,"new_model_calls":0,"new_tensor_workloads":0,"new_fit_calls":0,
       "installations":0,"scientific_submissions":0,"intended_shape":"NvidiaTeslaT4","intended_internet":True,
       "requested_configuration_is_not_actual_allocation_proof":True,"child_requests":0,"child_completions":0,"probes":[],"versions":{},
       "maximum_download_body_bytes":sum(x[1]+1 for x in FETCHES),"internal_wall_budget_seconds":200}
    for name in ["torch","numpy","transformers","tokenizers","huggingface-hub","safetensors","pyarrow"]:
        try:r["versions"][name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:r["versions"][name]=None
    specs=[("torch",0,35),("nvidia_smi",0,12),("dns",0,15),("dns",1,15),("dns",2,15),("https",0,25),("https",1,25)]
    for ordinal,(kind,index,limit) in enumerate(specs):
        remaining=wall+200-time.monotonic()-20
        if remaining<=0:r["budget_exhausted_before_probe"]=ordinal;break
        name="probe_%02d_%s_%d"%(ordinal,kind,index);so=work/(name+".stdout");se=work/(name+".stderr")
        item={"kind":kind,"index":index,"timeout_seconds":min(limit,remaining),"status":"REQUESTED"}
        r["child_requests"]+=1;begin=time.monotonic();unresolved=False
        try:
            with so.open("xb") as fo,se.open("xb") as fe:
                child=subprocess.Popen([sys.executable,"-I","-B",str(work/"environment_probe.py"),"--child",kind,str(index)],
                                       stdin=subprocess.DEVNULL,stdout=fo,stderr=fe,start_new_session=True)
                try:rc=child.wait(timeout=min(limit,remaining))
                except subprocess.TimeoutExpired:
                    import signal
                    try:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=5)
                    except Exception:unresolved=True
                    raise
                fo.flush();fe.flush();os.fsync(fo.fileno());os.fsync(fe.fileno())
            item["exit_code"]=rc
            assert rc==0 and so.stat().st_size<=65536 and se.stat().st_size<=65536
            item["result"]=json.loads(so.read_bytes());item["status"]="COMPLETE";r["child_completions"]+=1
        except Exception as e:item["status"]="INCOMPLETE";item["error"]={"type":type(e).__name__,"message":str(e)[:1000]}
        item["wall_seconds"]=time.monotonic()-begin;item["owned_group_unresolved"]=unresolved
        for label,p in [("stdout",so),("stderr",se)]:
            if p.exists():
                assert p.stat().st_size<=1048576
                b=p.read_bytes();item[label]={"bytes":len(b),"sha256":sha(b)}
        r["probes"].append(item)
        if unresolved:break
    probes={(x["kind"],x["index"]):x.get("result",{}) for x in r["probes"]};t=probes.get(("torch",0),{})
    try:torch_version_ok=tuple(int(x) for x in t["version"].split("+")[0].split(".")[:2])>=(2,2)
    except (KeyError,ValueError):torch_version_ok=False
    q={"all_seven_completed":r["child_completions"]==7,
       "target_dns":all(probes.get(("dns",i),{}).get("ok") is True for i in range(2)),
       "exact_HTTPS_assets":all(probes.get(("https",i),{}).get("ok") is True for i in range(2)),
       "Torch_at_least_2_2":torch_version_ok,"CUDA_available":t.get("cuda_is_available") is True and bool(t.get("compiled_cuda")),
       "device0_memory_ge_15000000000":bool(t.get("devices")) and t["devices"][0]["total_memory_bytes"]>=15000000000,
       "nvidia_smi":probes.get(("nvidia_smi",0),{}).get("ok") is True}
    r.update(qualification=q,qualified=all(q.values()),status="ENVIRONMENT_READY" if all(q.values()) else "ENVIRONMENT_BLOCKED")
    r["cost"]={"wall_seconds_before_pack":time.monotonic()-wall,"self_CPU_seconds":time.process_time()-cpu,
               "children_CPU_seconds":resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
               "max_self_RSS_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"all_reserved_GPU_and_provider_costs_external":True}
    assert Path(__file__).read_bytes()==source
    create(work/"ENVIRONMENT_RESULT.json",encoded(r))
    members={p.name:{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted(work.iterdir()) if p.is_file()}
    create(work/"MEMBER_MANIFEST.json",encoded(members))
    dest=output/"Hepta_ICL_Environment_Qualification_20261202.zip"
    with dest.open("xb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for p in sorted(work.iterdir()):z.write(p,p.name)
        f.flush();os.fsync(f.fileno())
    with zipfile.ZipFile(dest) as z:assert z.testzip() is None
    create(output/"ENVIRONMENT_STATUS.json",encoded({"request_id":RID,"status":r["status"],"qualified":r["qualified"],
                                                   "new_model_calls":0,"new_fit_calls":0,"cost":r["cost"]}))
    files=[{"path":p.name,"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in [dest,output/"ENVIRONMENT_STATUS.json"]]
    create(output/"ARTIFACT_MANIFEST.json",encoded({"schema":"hepta-artifact-manifest-v1","request_id":RID,"files":files}))
    print(json.dumps({"request_id":RID,"status":r["status"],"qualification":q,"new_model_calls":0,"new_fit_calls":0,
                      "wall_seconds":time.monotonic()-wall}),flush=True)
if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--child":probe(sys.argv[2],int(sys.argv[3]))
    else:main()
