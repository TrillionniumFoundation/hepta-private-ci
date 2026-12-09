"""One two-file CPU study; records partial evidence and all source failures."""
from pathlib import Path
import base64,hashlib,io,json,os,subprocess,sys,tarfile,tempfile,time,traceback,zipfile
FROZEN="__PAYLOAD__"
HASH="__HASH__"
def main():
    here=Path.cwd();root=here/"anchored-source";root.mkdir(exist_ok=False)
    record={"attempted_science":0,"completed_science":0,"child_returncode":None,"error":None}
    started=time.perf_counter()
    try:
        b=base64.b64decode(FROZEN,validate=True);assert hashlib.sha256(b).hexdigest()==HASH
        with tarfile.open(fileobj=io.BytesIO(b)) as t:
            for m in t:
                assert m.isfile() and Path(m.name).name==m.name
                (root/m.name).write_bytes(t.extractfile(m).read())
        pins=json.loads((root/"MANIFEST.json").read_bytes())
        assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==p["sha256"] for n,p in pins.items())
        env=dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
        # Preflight imports only NumPy; science starts exactly once after the numerical stack is checked.
        check=subprocess.run([sys.executable,"-c","import numpy as n;assert n.__version__.split('.')[0]=='2';print(n.__version__)"],env=env,check=True,capture_output=True,timeout=10)
        record["numpy_preflight"]=check.stdout.decode().strip()
        with (root/"science.stdout").open("xb") as out,(root/"science.stderr").open("xb") as err:
            record["attempted_science"]=1
            r=subprocess.run([sys.executable,str(root/"experiment.py")],cwd=root,env=env,stdout=out,stderr=err,timeout=150)
            record["completed_science"]=1;record["child_returncode"]=r.returncode
    except BaseException:
        record["error"]=traceback.format_exc()
    record["wall_before_pack_s"]=time.perf_counter()-started;record["source_hash"]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report=root/"raw"/"report.json";parts=[]
    for label,indices in zip(("a","b"),((0,1),(2,3))):
        name="anchored-"+label+".zip";buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr("execution.json",json.dumps(record,sort_keys=True));z.writestr("report.json",report.read_bytes() if report.exists() else b'{"complete":false}')
            for log in ("science.stdout","science.stderr"):
                if (root/log).is_file():z.writestr(log,(root/log).read_bytes())
            for idx in indices:
                d=root/"raw"/("repeat-"+str(idx))
                for f in ("raw.json","ordinary.npz","pred.npz"):
                    if (d/f).is_file():z.writestr(d.name+"/"+f,(d/f).read_bytes())
        data=buf.getvalue();full=len(data)<=131072
        if not full:
            fail={"full":False,"too_large_bytes":len(data),"original_sha256":hashlib.sha256(data).hexdigest(),"part":label,"run":record}
            short=io.BytesIO()
            with zipfile.ZipFile(short,"w") as z:z.writestr("failure.json",json.dumps(fail))
            data=short.getvalue()
        with (here/name).open("xb") as f:f.write(data)
        parts.append({"name":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"full":full})
    print(json.dumps({"bootstrap":record,"artifacts":parts,"total_wall_s":time.perf_counter()-started},sort_keys=True),flush=True)
    return 0 if record["child_returncode"]==0 and all(p["full"] for p in parts) else 1
if __name__=="__main__":raise SystemExit(main())
