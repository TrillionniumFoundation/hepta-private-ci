"""Run the closed local K -> SQL -> AV -> SQL audit. No personal inputs or device clients."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import sqlite3
import subprocess
import sys

HERE=Path(__file__).resolve().parent
EXPECT={"original":"pass","gain":"pass","clock":"cue time","speech":"speech mismatch",
        "subtitle":"caption mismatch","frame":"frame order","consistent":"archive mismatch",
        "absent":"missing","silent":"no digit","phrase":"spoken label"}


def need(ok,label):
    if not ok:
        raise RuntimeError(label)


def raw(x):
    return json.dumps(x,separators=(",",":")).encode("ascii")


def sha(x):
    return sha256(x).hexdigest()


def run(root,work):
    (work/".pcast-job").touch(exist_ok=False)
    env=dict(PATH=os.environ["PATH"],HOME=str(work),TMPDIR=str(work),XDG_CACHE_HOME=str(work),
             LC_ALL="C.UTF-8",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
             NUMEXPR_NUM_THREADS="1")
    launches=0
    def spawn(name,*argv,body=b"",exit_code=0):
        nonlocal launches
        launches+=1
        command=[sys.executable,"-IB",str(HERE/("pcast_"+name+".py")),*argv]
        p=subprocess.run(command,input=body,cwd=work,env=env,timeout=600,stdout=subprocess.PIPE)
        need(p.returncode==exit_code,(name,p.returncode,exit_code))
        if exit_code:
            need(not p.stdout,"unexpected receipt")
            return
        return json.loads(p.stdout)
    versions={exe:subprocess.check_output([exe,"-version"],cwd=work,env=env,
              timeout=20).decode().splitlines()[0].split()[2] for exe in ("ffmpeg","ffprobe")}
    versions["python"]=sys.version.split()[0]
    ref=json.loads((HERE/"pcast_ref.json").read_bytes())
    origin=spawn("source",str(root))
    data,source=origin["data"],origin["source"]
    need(source["calls"]==source["corrected"]==ref["calls"]==52 and source["traps"]==1 and source["rows"]==[23,26,23]
         and source["trace"]==ref["trace"] and source["steps"]==52*420,"HIA replay")
    need(data["plan"]==ref["plan"] and data["before"]==data["restored"],"K and archive")
    names=spawn("encode",body=raw(data))
    paths=sorted(work.glob("*.mkv"))
    need(names==list(EXPECT) and len(paths)==len(names),"test family")
    observed=spawn("receive")
    results={name:r["status"] for name,r in zip(names,observed,strict=True)}
    need(results==EXPECT,results)
    a,b=observed[:2]
    need(a["rows"]==b["rows"]==ref["request"] and a["plan"]==b["plan"]==data["plan"]
         and a["raster"]==b["raster"] and a["pcm"]!=b["pcm"] and
         (a["gain_shift"],b["gain_shift"])==(0,1),"modality agreement")
    media_bytes=sum(p.stat().st_size for p in paths)
    for path in paths:
        path.unlink()

    # Only the receiver's reconstructed request enters the second database.
    allowed=raw(a["rows"])
    again=raw(b["rows"])
    need(sha(allowed)==ref["plan"],"mobile payload")
    wrong=json.loads(allowed)
    wrong[2][2],wrong[3][2]=wrong[3][2],wrong[2][2]
    wrong=raw(wrong)
    need(sha(wrong)!=ref["plan"],"control")
    first=[[k,x] for k,x,y in a["rows"]]
    second=[[k,y] for k,x,y in a["rows"]]
    receiver=work/"receiver.sqlite"
    snapshots=[]
    def verify(phase):
        expected=dict(phase=phase,rows=second if phase==1 else first,
                      journal=a["rows"] if phase==1 else [])
        # Recovery view in a new child and separately in this parent.
        need(spawn("apply","inspect")==expected,"reopen")
        with closing(sqlite3.connect(receiver.as_uri()+"?mode=ro",uri=True)) as db:
            need(db.execute("SELECT * FROM permit").fetchall()==[(ref["plan"],phase)],"fence")
            need([list(r) for r in db.execute("SELECT * FROM ledger ORDER BY 1")]==expected["rows"]
                 and [list(r) for r in db.execute("SELECT * FROM journal ORDER BY 1")]==expected["journal"],
                 "independent ledger")
        snapshots.append(sha(receiver.read_bytes()))
    def refuse(cmd,body,status,phase):
        before=sha(receiver.read_bytes())
        need(spawn("apply",cmd,body=body)==status,"incorrect refusal")
        verify(phase)
        need(before==snapshots[-1],"refusal changed file")

    need(spawn("apply","init")=="ready","init")
    verify(0)
    refuse("apply",wrong,"not authorized",0)
    refuse("undo",allowed,"spent",0)
    spawn("apply","apply",body=allowed,exit_code=77)
    verify(1)
    refuse("apply",again,"spent",1)
    refuse("undo",wrong,"not authorized",1)
    spawn("apply","undo",body=again,exit_code=78)
    verify(2)
    refuse("undo",allowed,"spent",2)
    refuse("apply",allowed,"spent",2)
    need(len(snapshots)==9 and len(set(snapshots))==3,"disk generations")
    return dict(schema="pcast.v1",source=source,plan=ref["plan"],versions=versions,
                cases=results,clean=a,half_pcm=b["pcm"],temporary_media_bytes=media_bytes,
                ledger=dict(post_commit_exits=[77,78],refused_unchanged=6,reopens=len(snapshots),
                            distinct_files=len(set(snapshots)),phase=[0,1,2],
                            totals=[sum(data[k]) for k in ("before","saved","restored")],
                            all_rows_restored=True),
                mobile_request_only=True,device_operations=0,python_children=launches)


if __name__=="__main__":
    need(len(sys.argv)==2 and sys.flags.isolated and sys.dont_write_bytecode,"python3 -IB pcast.py VM_ROOT")
    root=Path(sys.argv[1]).resolve(strict=True)
    with TemporaryDirectory(prefix="pcast-") as name:
        work=Path(name).resolve()
        result=run(root,work)
    need(not work.exists(),"scratch cleanup")
    result["removed"]=True
    print(json.dumps(result,sort_keys=True))
