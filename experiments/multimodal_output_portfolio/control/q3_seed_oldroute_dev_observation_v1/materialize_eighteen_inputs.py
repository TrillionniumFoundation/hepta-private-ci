"""Create or verify eighteen exact training input files; no candidate execution."""
import base64
import hashlib
import json
import os
import signal
import stat
import sys
import time
ALLOWED = frozenset(["/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/control/run_training_parent.py","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/control/admit_training_inputs.py","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/control/frozen_phase.py","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/sources/neural_media_codecs.py","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/sources/neural_media_model.py","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/sources/neural_media_tree.py","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/sources/neural_media_worker.py","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/sources/empirical_entropic_interval.py","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/sources/SOURCE_MANIFEST.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-training-origins-20261218-v11/preparation_terminal.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-training-origins-20261218-v11/encoding_terminal.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-training-origins-20261218-v11/preparation_start.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-training-origins-20261218-v11/encoding_start.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-training-origins-20261218-v11/runtime_installation_history.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-training-origins-20261218-v11/runtime_installation_start.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-training-origins-20261218-v11/runtime_installation_terminal.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-training-origins-20261218-v11/root_bank_reception.json","/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-q3-seed-oldroute-dev-observation-20261218-v1/RUN_BOUND.json"])
ROOT = "/home/qian-qi/HeptaRuntimeTasks"
D = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
R = {"schema":"hepta.training-input-materialization.v1","complete":False,
     "candidate_or_science_executed":False,"existing_files_overwritten":False,
     "source_files_created":[],"existing_identical_files":[],"pending":None}
def need(ok, why):
    if not ok:
        raise ValueError(why)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def pairs(rows):
    out = {}
    for k,v in rows:
        need(k not in out,"duplicate JSON key")
        out[k] = v
    return out
def parent(path):
    need(path in ALLOWED and path.startswith(ROOT+"/"),"exact fixed path")
    parts = path.split("/")
    fd = os.open("/",D)
    try:
        for part in parts[1:-1]:
            nxt = os.open(part,D,dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd,parts[-1]
    except BaseException:
        os.close(fd)
        raise
def read_exact(fd,name,item):
    f = os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    with os.fdopen(f,"rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == item["bytes"],
             "single-link complete regular file")
        raw = stream.read(item["bytes"]+1)
        after = os.fstat(stream.fileno())
    stamp = lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
    need(stamp(before)==stamp(after) and len(raw)==item["bytes"] and sha(raw)==item["sha256"],
         "complete unchanged exact file bytes")
    return raw
def stop(_s,_f):
    raise TimeoutError("50-second input materialization limit")
code = 1
signal.signal(signal.SIGALRM,stop)
signal.setitimer(signal.ITIMER_REAL,50)
try:
    need(sys.orig_argv[1:6]==["-I","-S","-B","-u","-c"] and len(sys.argv)==3,
         "fixed isolated data-only invocation")
    need(sha(sys.orig_argv[6].encode())==sys.argv[1],"exact stager code")
    body = sys.stdin.buffer.read(1048577)
    need(len(body)<=1048576 and sha(body)==sys.argv[2],"exact bounded stdin")
    request = json.loads(body,object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
    need(type(request) is dict and set(request)=={"schema","files"} and
         request["schema"]=="hepta.training-input-materialization-input.v1","exact input schema")
    rows = request["files"]
    need(type(rows) is list and len(rows)==18 and {x["path"] for x in rows}==ALLOWED,"exact 18 files")
    total = 0
    decoded = []
    for item in rows:
        need(type(item) is dict and set(item)=={"path","bytes","sha256","data_base64"} and
             type(item["bytes"]) is int and 0<item["bytes"]<=262144 and
             type(item["sha256"]) is str and len(item["sha256"])==64,"bounded file identity")
        raw = base64.b64decode(item["data_base64"],validate=True)
        need(base64.b64encode(raw).decode()==item["data_base64"] and len(raw)==item["bytes"] and
             sha(raw)==item["sha256"],"canonical full input bytes")
        total += len(raw)
        need(total<=524288,"512 KiB total staging input")
        decoded.append((item,raw))
    for item,raw in decoded:
        R["pending"] = item["path"]
        fd,name = parent(item["path"])
        try:
            try:
                target = os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
            except FileExistsError:
                need(read_exact(fd,name,item)==raw,"existing file differs; no overwrite")
                R["existing_identical_files"].append(item["path"])
            else:
                with os.fdopen(target,"wb") as stream:
                    need(stream.write(raw)==len(raw),"complete write")
                    stream.flush()
                    os.fsync(stream.fileno())
                need(read_exact(fd,name,item)==raw,"new file readback")
                R["source_files_created"].append(item["path"])
        finally:
            os.close(fd)
        R["pending"] = None
    R.update(complete=True,input_bytes=total,request_sha256=sha(body),source_sha256=sys.argv[1],
             file_count=18,power_loss_durability_claimed=False)
    code = 0
except BaseException as exc:
    R.update(error_type=type(exc).__name__,error=str(exc)[:1024],partial_files_preserved=True)
finally:
    signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps(R,sort_keys=True,allow_nan=False),flush=True)
raise SystemExit(code)
