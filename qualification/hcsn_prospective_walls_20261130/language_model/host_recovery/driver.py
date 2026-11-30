"""A new CPU reproduction on the surviving ai395; never present restarted fits as Xeon continuations."""
import concurrent.futures
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

OLD=Path("/home/qq/hepta-wikiscale-037661-seed73")
BASE=Path("/home/qq/hcsn-037661-wikiscale-replication")
CORE_LANES={7:[("primary","physical",41),("primary","reference",17),("residual","lif",73)],
            9:[("primary","lif",41),("primary","hybrid",41),("residual","physical",73)],
            11:[("primary","reference",73),("primary","reference",41)]}

def record(path,event):
    with path.open("a") as f:
        f.write(json.dumps(event,allow_nan=False)+"\n");f.flush()

def lane(core,jobs):
    for kind,arm,seed in jobs:
        root=BASE/f"core-{core}";out=BASE/"out"/kind
        out.mkdir(parents=True,exist_ok=True);(root/"runtime").mkdir(parents=True,exist_ok=True)
        tag=f"{arm}-{seed}";dest=out/(tag+".json")
        if dest.exists():continue
        if (BASE/"use-original"/(kind+"-"+tag)).exists():continue
        exe="wiki_train.py" if kind=="primary" else "wiki_shortcut.py"
        args=["taskset","-c",str(core),str(OLD/"bin/python"),str(BASE/"source"/exe),
              str(OLD/"data"),str(BASE/"source/receiver.json"),arm,str(seed),str(dest)]
        start=time.time();record(out/"driver.jsonl",{"event":"start","label":"separate cold replication","arm":arm,"seed":seed,"core":core,"unix":start})
        env={**os.environ,"TMPDIR":str(root/"runtime"),"OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1",
             "OPENBLAS_NUM_THREADS":"1","MALLOC_ARENA_MAX":"2","CUDA_VISIBLE_DEVICES":"","HIP_VISIBLE_DEVICES":""}
        with (out/(tag+".log")).open("a") as log:
            rc=subprocess.run(args,env=env,stdout=log,stderr=log).returncode
        doc={"event":"exit","arm":arm,"seed":seed,"core":core,"elapsed_including_setup_and_evaluation":time.time()-start,"code":rc}
        if rc or not dest.exists():record(out/"driver.jsonl",doc);raise RuntimeError(doc)
        raw=dest.read_bytes();d=json.loads(raw);doc["output_sha256"]=hashlib.sha256(raw).hexdigest()
        if kind=="primary":
            assert d["cpu_affinity"]==[core] and d["marks"]["8M"]["full_test"]["n"]==1289088
        else:assert d["updates"]==2048
        record(out/"driver.jsonl",doc);print(json.dumps(doc),flush=True)

def unpack(inputs):
    BASE.mkdir(parents=True,exist_ok=True);out=BASE/"source";out.mkdir(exist_ok=True)
    data=json.loads(inputs.read_bytes())
    for name,item in data.items():
        body=item["content"].encode();assert Path(name).name==name
        assert hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()==item["sha"]
        if (out/name).exists():assert (out/name).read_bytes()==body
        else:(out/name).write_bytes(body)
    original=json.loads((OLD/"data/manifest.json").read_text())
    for part in ("train","validation","test"):
        assert hashlib.sha256((OLD/"data"/(part+".bytes")).read_bytes()).hexdigest()==original["partitions"][part]["stream_sha256"]
    for c in CORE_LANES:
        assert c in os.sched_getaffinity(0)
    cp=[int(Path(f"/sys/devices/system/cpu/cpu{c}/topology/core_id").read_text()) for c in CORE_LANES]
    assert len(set(cp))==len(cp)
    # Do not share an explicitly pinned CPU with a separate project. The host's
    # unrelated programs can wander on any of the 32 OS CPUs.
    for p in Path("/proc").iterdir():
        try:
            if not p.name.isdigit():continue
            af=os.sched_getaffinity(int(p.name));cmd=(p/"cmdline").read_bytes()
            if len(af)==1 and af.intersection(CORE_LANES) and b"python" in cmd:raise RuntimeError("already pinned on "+str(af))
        except (ProcessLookupError,FileNotFoundError,PermissionError):pass

if __name__=="__main__":
    import fcntl
    BASE.mkdir(exist_ok=True);lock=(BASE/"worker.lock").open("a");fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    unpack(Path(sys.argv[1]));print("STARTED_THREE_SEPARATE_CPU_LANES",CORE_LANES,flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(CORE_LANES)) as pool:
        futures=[pool.submit(lane,c,js) for c,js in CORE_LANES.items()]
        for f in concurrent.futures.as_completed(futures):f.result()
