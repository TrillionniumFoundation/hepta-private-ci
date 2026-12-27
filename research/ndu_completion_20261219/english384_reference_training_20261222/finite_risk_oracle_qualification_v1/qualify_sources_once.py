"""Materialize four immutable sources and run the fixed synthetic qualification once."""
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import sys

ROOT=Path("/home/qian-qi/.cache/ndu-risk-oracle-282018167c22-v1")
SRC=ROOT/"source_v1"
OUT=ROOT/"qualification_risk_oracle_run"
EXPECTED={
 "qualify_finite_risk_oracle.py":(37562,"a1a4ce5a52bcc12d4ff8ed746126ea4e1d96f29e2a9ecab65f20b35d07cb61ea"),
 "finite_risk_oracle.py":(47205,"7cbeb5b74b49b41cb3f2c529205cef49ffe308997f789b74b823250bc5cadae5"),
 "common_clock_reference.py":(18142,"7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed"),
 "RISK_ORACLE_FIXED_CASES.json":(51286,"3a134ebfaeab2f8d42df789f5f866ef26830b0c0a2edd2249c2fa090c23aeba0"),
}

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

def metadata(st):
    return [st.st_dev,st.st_ino,st.st_mode,st.st_uid,st.st_gid,st.st_nlink,
            st.st_size,st.st_mtime_ns,st.st_ctime_ns]

def read_owned(path,cap):
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and not path.is_symlink()
         and st.st_uid==1000 and st.st_nlink==1 and st.st_size<=cap,
         "bounded_owned_regular_file")
    with path.open("rb") as stream:
        need(metadata(os.fstat(stream.fileno()))==metadata(st),"opened_identity")
        data=stream.read(cap+1)
        need(len(data)==st.st_size and metadata(os.fstat(stream.fileno()))==metadata(st),
             "complete_stable_read")
    need(metadata(path.lstat())==metadata(st),"closed_identity")
    return data,{"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
                 "metadata":metadata(st)}

def emit(value):
    print(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)

def main():
    os.umask(0o077)
    need(os.getuid()==1000 and platform.node()=="qian-qi-ROG-Flow-Z13-GZ302EA-GZ302EA",
         "fixed_observed_ROG_user")
    need(ROOT.parent.resolve(strict=True)==ROOT.parent
         and not any(p.is_symlink() for p in (ROOT.parent,*ROOT.parents)),
         "canonical_existing_parent")
    need(not os.path.lexists(ROOT),"fresh_qualification_root")
    raw=sys.stdin.buffer.read(262145)
    need(len(raw)<=262144 and sys.stdin.buffer.read(1)==b"","bounded_complete_stdin")
    config=json.loads(raw)
    need(config["schema"]=="hepta.root.fixed-risk-qualification-inputs.v1"
         and set(config["files"])==set(EXPECTED),"fixed_four_source_inventory")
    bodies={}
    for name,(size,digest) in EXPECTED.items():
        data=config["files"][name]["content"].encode("utf-8")
        need(len(data)==size and hashlib.sha256(data).hexdigest()==digest
             and config["files"][name]["pin"]=={"bytes":size,"sha256":digest},
             "exact_immutable_source:"+name)
        bodies[name]=data
    need(sum(map(len,bodies.values()))==154195,"fixed_source_total")
    ROOT.mkdir(mode=0o700)
    SRC.mkdir(mode=0o700)
    before={}
    for name,data in bodies.items():
        path=SRC/name
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        returned,row=read_owned(path,len(data))
        need(returned==data,"source_full_readback:"+name)
        before[name]=row
    for directory in (SRC,ROOT):
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    emit({"schema":"hepta.root.fixed-risk-qualification-materialized.v1",
          "source_count":4,"source_bytes":154195,"source_before":before,
          "source_publication":config["source_publication"],
          "python":sys.version,"executable":sys.executable,
          "hostname":platform.node(),"uid":os.getuid()})
    runner=SRC/"qualify_finite_risk_oracle.py"
    sys.argv=[str(runner),"--oracle",str(SRC/"finite_risk_oracle.py"),
              "--clock",str(SRC/"common_clock_reference.py"),
              "--fixtures",str(SRC/"RISK_ORACLE_FIXED_CASES.json"),"--out",str(OUT)]
    code=1
    try:
        exec(compile(bodies[runner.name],str(runner),"exec"),
             {"__name__":"__main__","__file__":str(runner),"__package__":None})
        code=0
    except SystemExit as exc:
        code=0 if exc.code is None else exc.code
        need(type(code)is int and code in (0,1),"fixed_runner_exit")
    after={}
    for name,data in bodies.items():
        returned,row=read_owned(SRC/name,len(data))
        need(returned==data and row==before[name],"source_unchanged:"+name)
        after[name]=row
    outputs={}
    if OUT.exists():
        for path in sorted(OUT.iterdir()):
            need(path.name in {"DETAILS.json","RESULT.json","MANIFEST.json","FAILURE.json"},
                 "fixed_output_names")
            _,row=read_owned(path,2097152)
            outputs[path.name]=row
    need(sum(x["bytes"] for x in outputs.values())<=4194304,"failure_preservation4MiB")
    emit({"schema":"hepta.root.fixed-risk-qualification-exit.v1","runner_exit":code,
          "source_unchanged":before==after,"source_after":after,"outputs":outputs,
          "automatic_retry":False,"model_calls":0,"encoder_calls":0,"training":0})
    return code

if __name__=="__main__":
    raise SystemExit(main())
