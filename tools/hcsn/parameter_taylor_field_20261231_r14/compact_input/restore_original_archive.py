import time
started=time.monotonic()
import signal
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,20)
import resource,os
resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
os.sched_setaffinity(0,{2})
from pathlib import Path
import base64,hashlib,io,json,sys,traceback,uuid,zipfile
root=Path("/workspace/scratch/3c210f35677b/r14-compact-input-preparation-20261231-v1")
record_path=root/"PREPARATION.json"
if record_path.exists(): raise RuntimeError("Recover existing preparation; no repeat")
result={"execution_id":str(uuid.uuid4()),"mode":"fixed archive restoration and source byte checks only",
"accepted":False,"extractor_runs":0,"verifier_runs":0,"new_ODE_solves":0,"new_financial_calls":0,
"source_freeze":"d587d0f266b79b09778a8ef3f6c47d1d39faef2e",
"wrapper_freeze":"6172d7b374b16ae3ad1fe917f956ffe04af9dc8f",
"files":{},"stage":"started","provider":"local persistent CPU preparation","affinity":sorted(os.sched_getaffinity(0)),
"AS":list(resource.getrlimit(resource.RLIMIT_AS))}
def save():
    with record_path.open("w") as f:
        json.dump(result,f,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
save()
try:
    s=os.statvfs(root);free=s.f_bavail*s.f_frsize
    result["free_bytes_before_FIELD"]=free
    assert free>=12*1024**2,"Capacity needed for restored original and fixed outputs"
    pins={"extract_compact.py":(14216,"de7d0e94ec97d6640a4f3e76d546a1f253d6fa9d36fc3b83783431776daafe7e"),
    "verify_compact.py":(20619,"9f627488203d93516077cdc2eba1c66b49c2a53f87cc5906828efb0987f42070"),
    "run_stage.py":(13692,"13448e836be6870d15e131c93b1574c68092d447d343c052ba3a8afefe33ee1f"),
    "ROOT_SAVED_FIELD_REVIEW.json":(2097,"9106aca4ab2041c538692e0e28c1a6ecdf6fc76a510825a01f3acf08dbcedbec")}
    for name,(length,digest) in pins.items():
        raw=(root/name).read_bytes()
        actual=(len(raw),hashlib.sha256(raw).hexdigest())
        assert actual==(length,digest),(name,actual)
        result["files"][name]={"bytes":length,"sha256":digest};save()
    encoded=(root/"ORIGINAL_ARCHIVE.base64").read_bytes()
    raw=base64.b64decode(b"".join(encoded.split()),validate=True)
    assert len(raw)==3400510 and hashlib.sha256(raw).hexdigest()=="6885d5672f34f99cad0fa997674742313ffe9abb7bf6b59670fcd0c2ff556f42"
    result["archive"]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                      "base64_bytes":len(encoded),"base64_sha256":hashlib.sha256(encoded).hexdigest()}
    result["stage"]="archive_identity_passed";save()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.namelist().count("science/FIELD.json")==1
        info=z.getinfo("science/FIELD.json")
        assert info.file_size==6858811
        field=z.read(info)
    assert len(field)==6858811 and hashlib.sha256(field).hexdigest()=="46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
    path=root/"FIELD.json";result["FIELD_write_attempted"]=True;save()
    with path.open("xb") as f:
        f.write(field);f.flush();os.fsync(f.fileno())
    assert path.read_bytes()==field
    result["files"]["FIELD.json"]={"bytes":len(field),"sha256":hashlib.sha256(field).hexdigest(),
                                  "restored_member":"science/FIELD.json","write_and_readback":True}
    request=root.parent/"hcsn-r14-compact-input-20261231-v1"
    request.mkdir()
    result["request_path"]=str(request);result["stage"]="completed";result["accepted"]=True
except BaseException as error:
    result["stage"]="failed";result["error"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
finally:
    result["seconds_before_final_write"]=time.monotonic()-started
    u=resource.getrusage(resource.RUSAGE_SELF)
    result["rusage"]={"user":u.ru_utime,"system":u.ru_stime,"maximum_rss_bytes":u.ru_maxrss*1024}
    s=os.statvfs(root);result["free_bytes_after"]=s.f_bavail*s.f_frsize
    save()
print(json.dumps(result))
raise SystemExit(0 if result["accepted"] else 2)
