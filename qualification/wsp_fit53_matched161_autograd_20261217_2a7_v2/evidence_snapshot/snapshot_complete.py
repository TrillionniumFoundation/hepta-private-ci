"""Freeze the completed matched161 filesystem evidence by read-only hashing."""
from pathlib import Path
import hashlib,json,os,stat,sys,time
ROOT=Path("/tmp/wsp2a7-matched161-recovery-v2")
OUT=Path("/tmp/wsp2a7-matched161-complete-snapshot-v1")
PIN="b9908e6b5b702836e787316c2d07e22ca7945b97657f35cbfedfe7418c194b78"
def sha(b):return hashlib.sha256(b).hexdigest()
def write(name,value):
    data=json.dumps(value,sort_keys=True,indent=2,allow_nan=False).encode()+b"\n"
    with (OUT/name).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    return {"path":str(OUT/name),"bytes":len(data),"sha256":sha(data)}
def main():
    start=time.monotonic()
    OUT.mkdir(parents=True,exist_ok=False)
    if sha((ROOT/"PROTOCOL_FROZEN.json").read_bytes())!=PIN:raise ValueError("protocol")
    result=json.loads((ROOT/"output/RESULT.json").read_bytes())
    supervisor=json.loads((ROOT/"SUPERVISOR_RESULT.json").read_bytes())
    if result["status"]!="completed" or supervisor["returncode"]!=0 or supervisor["stopped_by_budget"] is not None:
        raise ValueError("completed original science required")
    files=[]
    for path in sorted(ROOT.rglob("*")):
        before=path.lstat()
        if stat.S_ISLNK(before.st_mode):raise ValueError("symlink in original evidence")
        if stat.S_ISDIR(before.st_mode):continue
        if not stat.S_ISREG(before.st_mode):raise ValueError("special evidence file")
        h=hashlib.sha256();n=0
        with path.open("rb") as f:
            while True:
                b=f.read(1024*1024)
                if not b:break
                n+=len(b);h.update(b)
        after=path.lstat()
        if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
            raise ValueError("original file changed while sealing")
        files.append({"path":str(path.relative_to(ROOT)),"bytes":n,"sha256":h.hexdigest()})
    manifest={"schema":"hepta.complete-matched161-scientific-evidence.v1","root":str(ROOT),
       "protocol_sha256":PIN,"files":files,"count":len(files),"bytes":sum(x["bytes"] for x in files),
       "scope":"all files in original completed science directory, including inputs, source, controls, original logs, all four BP candidates and fixed A3 tail; snapshot outputs live outside that root"}
    pin=write("SCIENTIFIC_OUTPUT_MANIFEST.json",manifest)
    receipt={"status":"complete","manifest":pin,"files":len(files),"bytes":manifest["bytes"],
       "original_supervisor":supervisor,"original_supervisor_sha256":sha((ROOT/"SUPERVISOR_RESULT.json").read_bytes()),
       "original_RUN_stdout_sha256":sha((ROOT/"RUN.stdout").read_bytes()),
       "original_result_sha256":sha((ROOT/"output/RESULT.json").read_bytes()),
       "read_only_original_scope":True,"new_Actor":0,"new_training":0,"new_DP":0,"new_solver":0,
       "new_worlds":0,"new_entropy":0,"wall_seconds":time.monotonic()-start,"python":sys.version}
    write("SNAPSHOT_RECEIPT.json",receipt)
    print(json.dumps(receipt,sort_keys=True),flush=True)
if __name__=="__main__":main()
