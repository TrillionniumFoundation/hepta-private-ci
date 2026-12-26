"""Transfer prefix bounds to previously integrated occupations, retaining original controls."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json

from . import screen

HERE,check,prior=screen.HERE,screen.check,screen.a.report
FILES=("PLAN.md","marginals.json","tables.json","screen.py","screen.json","transfer.py","test_transfer.py",
       "../student_teacher_renewal/report.py","../student_teacher_renewal/results.json",
       "../student_teacher_duo/audit.json","../student_teacher_tilt/constants.json")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def ratio(value,high):
    return prior.floor(value*prior.G/high) if value>0 and high>0 else None


def score(first,last,cols,rows,proof):
    intervals=[]
    for row in rows:
        values=dict(zip(cols,row,strict=True))
        gain=prior.lower(proof,first,last,values)
        cost=[ratio(gain,values[key]) for key in ("payload_high","cpu_high")]
        intervals.append((prior.floor(gain),*cost))
    return intervals


def regions(values):
    segments=[]
    for pos,val in enumerate(values):
        if val<=0:
            continue
        if segments and segments[-1][1]==pos-1:
            segments[-1][1]=pos
        else:
            segments.append([pos,pos])
    return segments


def cumulative(original,certificate):
    old={key:Q(value) for key,value in original["proof"]["lower"].items()}
    bounds=[old]
    for row in certificate["budget"]:
        fresh=dict(bounds[-1])
        for bad in screen.NAMES:
            fresh[bad]=max(fresh[bad],Q(row["results"][bad]["lower"]))
        bounds.append(fresh)
    return bounds


def run():
    files=identity()
    jobs=prior.b.read("renewal","results")
    check(jobs["grid"]==prior.G and tuple(jobs["columns"])==prior.COLUMNS)
    check(jobs["files"]==prior.identity())
    cert=json.loads((HERE/"screen.json").read_bytes())
    check(cert["files"]==screen.identity())
    reference=cumulative(jobs,cert)
    output={}
    for tag,method in jobs["methods"].items():
        directions={}
        for key,history in method["records"].items():
            first,last=key.split("_to_")
            rows=history["rows"]
            levels=[score(first,last,jobs["columns"],rows,law) for law in reference]
            measures=[[v[0] for v in result] for result in levels]
            check(measures[0]==[r[prior.COLUMNS.index("lower")] for r in rows])
            checks=[regions(points) for points in measures]
            check([i for i,x in enumerate(measures[0]) if x>0]==history["positive"])
            check(all(a<=b for lo,hi in zip(measures,measures[1:]) for a,b in zip(lo,hi,strict=True)))
            if last in prior.b.KINDS:
                check(measures[0][:36]==measures[-1][:36])
            directions[key]=dict(regions=checks,lower=measures[-1],
                                 wire=[x[1] for x in levels[-1]],cpu=[x[2] for x in levels[-1]])
        check(all(row["steps"]==0 for row in method["copied"].values()))
        output[tag]=dict(method=method["key"],cap=method["cap"],results=directions)
    check(files==identity())
    return dict(files=files,grid=prior.G,levels=["prior"]+[x["bounds"] for x in cert["budget"]],
                evidence=[{k:str(x) for k,x in line.items()} for line in reference],tables=output)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
