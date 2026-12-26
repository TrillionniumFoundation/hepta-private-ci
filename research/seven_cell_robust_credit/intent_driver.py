"""Cross-check the individual driver durations against the original external stage envelope."""
from collections import Counter
import json
from pathlib import Path
import sys
from unittest.mock import patch
from intent_driver_marks import POINTS,PINS
import intent_segments
from sense_prepare import HERE,put,check,digest


def parse(path):
    stamps=[(tag,int(t),int(u)) for tag,t,u in (x.split() for x in path.read_text().splitlines())]
    n=len(POINTS)
    check([k for k,_,_ in stamps]==[k for k,_ in POINTS]*17,"all internal stages")
    rows=[]
    details=[]
    for pos in range(17):
        chunk=stamps[n*pos:n*(pos+1)]
        wall={}
        cpu={}
        for old,new in zip(chunk[:-1],chunk[1:],strict=True):
            tag,t,u=new
            check(t>=old[1] and u>=old[2],"monotone duration")
            wall[tag]=t-old[1]
            cpu[tag]=u-old[2]
        check(len(cpu)==16,"stage count")
        rows.append((wall,cpu))
        details.append((sum(wall.values()),sum(cpu.values())))
    total=Counter()
    times=Counter()
    for wall,cpu in rows[1:]:
        total.update(cpu)
        times.update(wall)
    return dict(tasks_ns=times,tasks_us=total,first_ns=rows[0][0],first_us=rows[0][1],details=details)


def drive(binary,src,root,mode):
    original=intent_segments.parse
    observations=[]
    def probe(file):
        parent=original(file)
        marks=parse(file.parent/"driver-times")
        ns,us,details=parent
        for k,p in [("first_","_first"),("tasks_","_tasks")]:
            check(sum(marks[k+"ns"].values())<=ns["execute"+p] and sum(marks[k+"us"].values())<=us["execute"+p],
                  "external duration")
        for (t,u),(a,b) in zip(marks["details"],details,strict=True):
            check(t<=a and u<=b,"individual envelope")
        observations.append(marks)
        return parent
    with patch.object(intent_segments,"parse",probe):
        result=intent_segments.measure(root,binary,src,mode)
    for sample,marks in zip(result["samples"],observations,strict=True):
        sample["driver"]=marks
    result.update(probes=digest(HERE/"intent_driver_marks.py"),modified_build=True,
                  original=PINS,reader=digest(Path(__file__)))
    return result


if __name__=="__main__":
    binary,source,root,out=map(Path,sys.argv[1:5])
    mode=sys.argv[5]
    check(mode in ("strict","standard"),"mode")
    result=drive(binary,source,root,mode)
    put(out,(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps(dict(report=digest(out),count=len(result["samples"]),size=out.stat().st_size)))
