"""Stage the public acquisition trial. No private task data or raw inputs in Git."""
import csv
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import sys

from labels import FILES
from seven_roles import check, encode, names, put


def make(root,name,step):
    raw=(root/(name+".csv")).read_bytes()
    check(sha256(raw).hexdigest()==FILES[name],"raw source")
    lines=raw.decode().splitlines()
    n=len(lines)
    idx=sorted(range(n),key=lambda i:sha256(f"seven-live-v1/{name}/{i}".encode()).digest())
    r,a,b=[p*n//100 for p in (40,65,80)]
    check(n-b==42,"origin count")
    left=[next(csv.reader([lines[i]])) for i in idx[:b]]
    classes=sorted({row[-1] for row in left[:r]})
    width=len(left[0])-1
    cut=width//2
    edges=[]
    for j in range(width):
        col=[F(row[j]) for row in left[:r]]
        edges.append((min(col),max(col)))
    def scale(row,cols):
        out=[]
        for j in cols:
            lo,hi=edges[j]
            v=F(0) if hi==lo else 255*(F(row[j])-lo)/(hi-lo)
            out.append(min(255,max(0,(2*v+1)//2)))
        return out
    def entry(row):
        return scale(row,range(width)),classes.index(row[-1])
    def extract(i):
        fields=lines[i].split(",")
        check(len(fields)==width+1,"one CSV line")
        return fields
    visible=dict(bank=list(map(entry,left[:r])),a=list(map(entry,left[r:a])),b=list(map(entry,left[a:])),
                 c=[scale(extract(i),range(cut)) for i in idx[b:]],width=width)
    if step=="visible":
        return visible
    if step=="store":
        return [scale(extract(i),range(cut,width)) for i in idx[b:]]
    if step=="labels":
        return [classes.index(extract(i)[-1]) for i in idx[b:]]
    raise ValueError(step)


def main(root,step,out):
    rows={name:make(root,name,step) for name in names}
    put(out,rows)
    print(step,len(encode(rows)),sha256(encode(rows)).hexdigest())


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
