import sys, os, json, time, hashlib, pathlib, subprocess, urllib.request, urllib.parse
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-signed-kappa-lp-deps-v1")
PY=str(ROOT/"venv/bin/python")
NAME="scipy-1.17.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
URL="https://files.pythonhosted.org/packages/d1/fe/66d73b76d378ba8cc2fe605920c0c75092e3a65ae746e1e767d9d020a75a/"+NAME
EXPECTED="9eeb9b5f5997f75507814ed9d298ab23f62cf79f5a3ef90031b1ee2506abdb5b"
START=time.monotonic()
phase="admission"
def save(name,obj):
    data=(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
    p=ROOT/name
    with p.open("xb") as f: f.write(data);f.flush();os.fsync(f.fileno())
    return {"path":str(p),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def run(args,log,timeout):
    with (ROOT/log).open("xb") as f:
        r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,check=False)
    data=(ROOT/log).read_bytes()
    return {"args":args,"exit_code":r.returncode,"log":str(ROOT/log),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
try:
    assert ROOT.is_dir() and pathlib.Path(PY).is_file()
    assert not (ROOT/"DIRECT_WHEEL_SUCCESS.json").exists()
    assert not (ROOT/"DIRECT_WHEEL_FAILURE.json").exists()
    probe_code="import sys,json,importlib.metadata as m; from importlib.util import find_spec; print(json.dumps({'python':sys.version,'prefix':sys.prefix,'numpy':m.version('numpy'),'scipy_present':find_spec('scipy') is not None},sort_keys=True))"
    probe=run([PY,"-I","-B","-c",probe_code],"direct_wheel_preflight.log",15)
    assert probe["exit_code"]==0
    before=json.loads((ROOT/"direct_wheel_preflight.log").read_text())
    assert before["prefix"]==str(ROOT/"venv") and before["numpy"]=="1.26.4"
    assert before["scipy_present"] is False
    phase="official-wheel-download"
    p=ROOT/"wheels"/NAME
    if p.exists(): raise RuntimeError("destination wheel unexpectedly exists; preserve and inspect")
    size=0
    digest=hashlib.sha256()
    with urllib.request.urlopen(URL,timeout=15) as response:
        final=urllib.parse.urlparse(response.geturl())
        assert final.scheme=="https" and final.netloc=="files.pythonhosted.org"
        assert response.status==200
        stated=response.headers.get("Content-Length")
        if stated is not None: assert int(stated)<=40*1024*1024
        with p.open("xb") as f:
            while True:
                if time.monotonic()-START>65: raise TimeoutError("bounded download deadline")
                chunk=response.read(65536)
                if not chunk: break
                size+=len(chunk)
                if size>40*1024*1024: raise RuntimeError("wheel byte ceiling")
                digest.update(chunk);f.write(chunk)
            f.flush();os.fsync(f.fileno())
    assert digest.hexdigest()==EXPECTED
    if stated is not None: assert int(stated)==size
    wheel={"path":str(p),"url":URL,"bytes":size,"sha256":digest.hexdigest(),"published_sha256":EXPECTED}
    phase="isolated-offline-install"
    install=run([PY,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","install","--no-index","--no-deps","--no-compile",str(p)],"direct_wheel_install.log",40)
    assert install["exit_code"]==0
    phase="metadata-postflight"
    after_code="import sys,json,importlib.metadata as m; print(json.dumps({'python':sys.version,'prefix':sys.prefix,'numpy':m.version('numpy'),'scipy':m.version('scipy'),'scipy_path':str(m.distribution('scipy').locate_file('scipy'))},sort_keys=True))"
    post=run([PY,"-I","-B","-c",after_code],"direct_wheel_postflight.log",15)
    assert post["exit_code"]==0
    after=json.loads((ROOT/"direct_wheel_postflight.log").read_text())
    assert after["prefix"]==str(ROOT/"venv") and after["numpy"]=="1.26.4" and after["scipy"]=="1.17.0"
    assert after["scipy_path"].startswith(str(ROOT/"venv/"))
    result={"schema":"ndu-lp-official-wheel-recovery.v1","normal":True,"prior_index_failure_preserved":True,"before":before,"after":after,"wheel":wheel,"preflight":probe,"install":install,"postflight":post,"solvers":0,"models":0,"automatic_retry":False,"wall_seconds":time.monotonic()-START}
    pin=save("DIRECT_WHEEL_SUCCESS.json",result)
    print(json.dumps({"normal":True,"receipt":pin,"solvers":0,"models":0},sort_keys=True),flush=True)
except BaseException as e:
    result={"schema":"ndu-lp-official-wheel-recovery-failure.v1","normal":False,"phase":phase,"error_type":type(e).__name__,"error":str(e),"wall_seconds":time.monotonic()-START,"solvers":0,"models":0,"automatic_retry":False}
    try: pin=save("DIRECT_WHEEL_FAILURE.json",result);result["receipt"]=pin
    except BaseException as pe: result["publication_error"]=type(pe).__name__+":"+str(pe)
    print(json.dumps(result,sort_keys=True),flush=True)
    sys.exit(1)
