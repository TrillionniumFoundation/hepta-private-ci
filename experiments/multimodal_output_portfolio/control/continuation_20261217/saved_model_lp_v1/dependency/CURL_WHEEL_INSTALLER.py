import sys, os, json, time, hashlib, pathlib, subprocess, shutil
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-signed-kappa-lp-deps-v1")
PY=str(ROOT/"venv/bin/python")
NAME="scipy-1.17.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
URL="https://files.pythonhosted.org/packages/d1/fe/66d73b76d378ba8cc2fe605920c0c75092e3a65ae746e1e767d9d020a75a/"+NAME
EXPECTED="9eeb9b5f5997f75507814ed9d298ab23f62cf79f5a3ef90031b1ee2506abdb5b"
START=time.monotonic();phase="admission";attempts=[]
def pin(path):
    s=path.stat()
    assert not path.is_symlink() and path.is_file() and s.st_size<=40*1024*1024
    h=hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b=f.read(65536)
            if not b:break
            h.update(b)
    t=path.stat()
    assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
    return {"path":str(path),"bytes":s.st_size,"sha256":h.hexdigest(),"stat":[s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]}
def save(name,obj):
    data=(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
    with (ROOT/name).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    return pin(ROOT/name)
def run(args,name,timeout):
    with (ROOT/name).open("xb") as f:
        r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,check=False)
    return {"exit_code":r.returncode,"args":args,"log":pin(ROOT/name)}
try:
    assert ROOT.is_dir() and pathlib.Path(PY).is_file() and shutil.which("curl")=="/usr/bin/curl"
    assert not (ROOT/"CURL_WHEEL_SUCCESS.json").exists() and not (ROOT/"CURL_WHEEL_FAILURE.json").exists()
    probe=run([PY,"-I","-B","-c","import sys,json,importlib.metadata as m;from importlib.util import find_spec;print(json.dumps({'prefix':sys.prefix,'numpy':m.version('numpy'),'scipy_present':find_spec('scipy') is not None},sort_keys=True))"],"curl_preflight.log",15)
    assert probe["exit_code"]==0
    before=json.loads((ROOT/"curl_preflight.log").read_text())
    assert before=={"prefix":str(ROOT/"venv"),"numpy":"1.26.4","scipy_present":False}
    version=run(["/usr/bin/curl","--version"],"curl_version.log",10);assert version["exit_code"]==0
    old=ROOT/"wheels"/NAME
    original=pin(old)
    assert original["bytes"]==4259840 and original["sha256"]=="cdb1cbcae9e7d1f162abd7f391a6eec6263325e708666e03f27e164cec892e3d"
    assert original["stat"]==[2050,56800011,4259840,1797822531684163209,1797822531684163209]
    folder=ROOT/"wheels_curl_v1";folder.mkdir()
    target=folder/NAME
    with target.open("xb") as out,old.open("rb") as inp:shutil.copyfileobj(inp,out,65536)
    phase="official-curl-resume"
    for i in range(2):
        prior=pin(target)
        args=["/usr/bin/curl","--fail","--show-error","--silent","--location","--proto","=https","--proto-redir","=https","--connect-timeout","30","--max-time","480","--speed-time","45","--speed-limit","512","--retry","0","--max-filesize","41943040","--continue-at","-","--output",str(target),"--write-out","http_code=%{http_code} size_download=%{size_download} time_total=%{time_total}\n",URL]
        row=run(args,"curl_transfer_"+str(i+1)+".log",490);row["preimage"]=prior;row["postimage"]=pin(target)
        attempts.append(row);save("CURL_TRANSFER_"+str(i+1)+".json",row)
        assert pin(old)==original
        if row["exit_code"]==0:break
        if row["exit_code"] not in {5,6,7,18,28,35,52,56,92}:raise RuntimeError("curl nonretryable exit "+str(row["exit_code"]))
        if i==1:raise RuntimeError("bounded curl transport menu exhausted")
    wheel=pin(target)
    assert row["exit_code"]==0 and wheel["sha256"]==EXPECTED and wheel["bytes"]>4259840
    phase="isolated-offline-install"
    install=run([PY,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","install","--no-index","--no-deps","--no-compile",str(target)],"curl_install.log",40)
    assert install["exit_code"]==0
    phase="metadata-postflight"
    post=run([PY,"-I","-B","-c","import sys,json,importlib.metadata as m;print(json.dumps({'prefix':sys.prefix,'numpy':m.version('numpy'),'scipy':m.version('scipy'),'scipy_path':str(m.distribution('scipy').locate_file('scipy'))},sort_keys=True))"],"curl_postflight.log",15)
    assert post["exit_code"]==0
    after=json.loads((ROOT/"curl_postflight.log").read_text())
    assert after["prefix"]==str(ROOT/"venv") and after["numpy"]=="1.26.4" and after["scipy"]=="1.17.0" and after["scipy_path"].startswith(str(ROOT/"venv/"))
    result={"schema":"ndu-lp-official-curl-wheel.v1","normal":True,"before":before,"after":after,"official_url":URL,"published_wheel_sha256":EXPECTED,"wheel":wheel,"original_prefix":original,"original_failures_and_prefix_preserved":True,"attempts":attempts,"preflight":probe,"curl_version":version,"install":install,"postflight":post,"wall_seconds":time.monotonic()-START,"solver_calls":0,"model_calls":0}
    receipt=save("CURL_WHEEL_SUCCESS.json",result)
    print(json.dumps({"normal":True,"receipt":receipt,"wheel":wheel,"attempts":len(attempts),"solver_calls":0,"model_calls":0},sort_keys=True),flush=True)
except BaseException as e:
    result={"schema":"ndu-lp-official-curl-wheel-failure.v1","normal":False,"phase":phase,"error_type":type(e).__name__,"error":str(e),"attempts":attempts,"wall_seconds":time.monotonic()-START,"solver_calls":0,"model_calls":0}
    try:result["receipt"]=save("CURL_WHEEL_FAILURE.json",result)
    except BaseException as pe:result["publication_error"]=type(pe).__name__+":"+str(pe)
    print(json.dumps(result,sort_keys=True),flush=True);sys.exit(1)
