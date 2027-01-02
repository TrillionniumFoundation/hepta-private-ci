#!/usr/bin/env python3
import hashlib,json,os,pathlib,signal,subprocess,sys,time
ROOT=pathlib.Path("/dev/shm/bd719729_wsp/real_anchor_fixed_recovery_v1")
assert len(sys.argv)==3 and sys.argv[1] in ("metadata","science")
mode,key=sys.argv[1:]
assert len(key)==64 and all(c in "0123456789abcdef" for c in key)
target=ROOT/"source"/("prepare_environment.py" if mode=="metadata" else "run_once.py")
wall=12 if mode=="metadata" else 40
out=ROOT/(mode+"_outer")
out.mkdir(mode=0o700)
args=[sys.executable,"-I","-B",str(target),key]
started=time.monotonic()
timed_out=False
with (out/"stdout.log").open("xb") as so,(out/"stderr.log").open("xb") as se:
    p=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=so,stderr=se,start_new_session=True,cwd=ROOT)
    try:
        rc=p.wait(timeout=max(0.001,wall-(time.monotonic()-started)))
    except subprocess.TimeoutExpired:
        timed_out=True
        os.killpg(p.pid,signal.SIGKILL)
        rc=p.wait(timeout=3)
elapsed=time.monotonic()-started
observation={"schema":"hepta.root.direct-bounded-observation.v1","execution_id":"wsp-bd719729-real-two-field-fixed-recovery-v1","mode":mode,"argv":args,"wall_limit_seconds":wall,"elapsed_through_reaped_exit_seconds":elapsed,"timed_out":timed_out,"child_exit_code":rc,"child_reaped":True,"automatic_retry":False,"stdio":{}}
for name in ("stdout.log","stderr.log"):
    raw=(out/name).read_bytes()
    assert len(raw)<=262144
    observation["stdio"][name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
raw=(json.dumps(observation,sort_keys=True,indent=2)+"\n").encode()
with (out/"OBSERVATION.json").open("xb") as f:
    f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps(observation,sort_keys=True),flush=True)
raise SystemExit(124 if timed_out else (0 if rc==0 else 1))
