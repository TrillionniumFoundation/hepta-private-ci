"""Build all archives from A and B. Measure one new process per mode and repetition."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryFile,TemporaryDirectory
from time import perf_counter_ns

from archive_cell import FRAME,K,build_code,load,unpack
from archive_cold import HEAD,packed,run as recover
from archive_proof import Learner,archive,nyc,seattle,session
from lineage_source import GEN,check,digest,wire

ORDER=("MWD","MDW","WMD","WDM","DMW","DWM")


def save(folder,name,body):
    with (folder/name).open("xb") as fh:
        fh.write(body)
    return sha256(body).hexdigest()


def store(folder,index,name,head,raw,digits,n,versions,push):
    dims=[n]*4
    code,space=build_code(dims,digits,push)
    body=head+raw+code.to_bytes(((space-1).bit_length()+7)//8,"little")
    index[name]=dict(catalog=dims,packet=save(folder,name,body),versions=versions)


def make(tmp,sea,ny,native):
    prior=json.loads(Path(__file__).with_name("archive_proof.json").read_bytes())["cold"]
    bank=set()
    chosen={}
    dirs={k:tmp/k for k in "MWD"}
    indices={k:{} for k in dirs}
    for path in dirs.values():
        path.mkdir()
    keep,push,read=load(native)
    check(keep)
    for src,api in ((sea,seattle),(ny,nyc)):
        for s in api.SITES:
            name,rec,report,answers=archive(dirs["M"],src,s,api,push,read)
            check(answers==prior["answers"][name])
            indices["M"][name]=rec
            buf=(dirs["M"]/name).read_bytes()
            heads=[]
            labels=[]
            wanted=[]
            learner=Learner(retain=False)
            for g in GEN:
                start=5+(g-1)*FRAME.size
                body=buf[start:start+FRAME.size]
                values,_,ids=unpack(body)
                y=values[report["digits"][g-1]]
                check(digest(y)==answers[g-1])
                decision=learner.step(session(api.events(src,s,g))[2])
                check(ids[decision["center"]]==decision["selected"])
                labels.append(decision["selected"])
                heads.append(body[1:1+HEAD.size])
                wanted.append(y)
                bank.add(y)
            store(dirs["W"],indices["W"],name,b"WGHT1",b"".join(heads),labels,K,rec["versions"],push)
            chosen[name]=wanted
    bank=sorted(bank)
    check(1<=len(bank)<=36)
    table=b"MAPS1"+b"".join(map(packed,bank))
    indices["D"]["_table"]=dict(count=len(bank),packet=save(dirs["D"],"maps.bin",table))
    for name,maps in chosen.items():
        digits=[bank.index(y) for y in maps]
        store(dirs["D"],indices["D"],name,b"DICT1",b"",digits,len(bank),
              indices["M"][name]["versions"],push)
    roots={k:save(dirs[k],"index.json",wire(v)) for k,v in indices.items()}
    check(roots["M"]==prior["root"])
    expected={}
    for k in dirs:
        info=recover(k,dirs[k],native,roots[k],True)
        check(info["answers"]==digest(prior["answers"]) and info["distinct"]==len(bank))
        check(info["refused"]==(47 if k=="D" else 45))
        expected[k]=info
    return dirs,roots,expected


def timed(mode,folder,native,root):
    with TemporaryFile() as out,TemporaryFile() as err:
        start=perf_counter_ns()
        with subprocess.Popen([sys.executable,"-B",str(Path(__file__).with_name("archive_cold.py")),
                               mode,folder,native,root],
                              stdout=out,stderr=err,stdin=subprocess.DEVNULL,cwd=folder) as p:
            pid,status,u=os.wait4(p.pid,0)
            wall=perf_counter_ns()-start
            check(pid==p.pid)
            p.returncode=os.waitstatus_to_exitcode(status)
            if p.returncode:
                err.seek(0)
                raise ValueError(err.read().decode(errors="replace")[-1100:])
        out.seek(0)
        x=json.load(out)
    check(x["mode"]==mode)
    meter=dict(user=round(u.ru_utime*1e6),system=round(u.ru_stime*1e6),
               peak=u.ru_maxrss,wall=wall)
    return x,meter


def measure(sea,ny,native):
    check(all(os.environ[k]=="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")))
    cpu=sorted(os.sched_getaffinity(0))[-1]
    os.sched_setaffinity(0,{cpu})
    native=native.resolve()
    rows=[]
    with TemporaryDirectory() as name:
        dirs,roots,expected=make(Path(name).resolve(),sea,ny,native)
        for order in (*ORDER,*reversed(ORDER)):
            for key in order:
                data,meter=timed(key,dirs[key],native,roots[key])
                check(data==dict(expected[key],refused=0))
                rows.append([key,meter])
    return dict(records=expected,cpu=cpu,runs=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(measure(*map(Path,sys.argv[1:]))))
