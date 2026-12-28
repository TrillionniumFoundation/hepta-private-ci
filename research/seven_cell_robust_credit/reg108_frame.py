from hashlib import sha256
from pathlib import Path
from urllib.request import Request,urlopen
import json,sys,re
import _duckdb as duckdb
from lineage_source import check,digest,wire


ROOT="https://huggingface.co/datasets/ScaleAI/SWE-bench_Pro/resolve/2d52cb3df914a3fcf80c7f66738b3a88ae37fc50/"
FILES=[["data/default/test-00000-of-00001.parquet",6511689,"1067f72c1f43bbc578276888625db3b836cebb535546c9eaf824c5d5dd104a7f"],["data/v1/test-00000-of-00001.parquet",7816820,"c8cd7115496ad4e9a8b21d088cef576a65bf821bb542b24336f13f714cef13f8"]]


def get(name,n,h,folder):
    folder.mkdir(exist_ok=True)
    f=folder/(h+".parquet")
    if not f.exists():
        with urlopen(Request(ROOT+name,headers={"User-Agent":"HeptaResearchData"}),timeout=60) as r:
            raw=r.read(n+1)
        check(len(raw)==n and sha256(raw).hexdigest()==h)
        with f.open("xb") as out:out.write(raw)
    check(f.stat().st_size==n and sha256(f.read_bytes()).hexdigest()==h)
    with duckdb.connect(config={"threads":1,"allow_unsigned_extensions":False}) as con:
        stmt="SELECT instance_id,repo,base_commit,octet_length(encode(problem_statement)) FROM read_parquet(?)"
        rows=con.execute(stmt,[str(f)]).fetchall()
    check(len(rows)==len(set(r[0] for r in rows)))
    check(all(re.fullmatch(r"[A-Za-z0-9_.-]+",i) and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",g)
              and re.fullmatch(r"[a-f0-9]{40}",c) and type(n) is int and n>0 for i,g,c,n in rows))
    return sorted(rows)


def read_previous():
    def read(name):
        return json.loads((Path(__file__).resolve().parent/name).read_bytes())
    old=set(read("reg84_frame.json"))
    items=read("reg80_frame.json")
    for key in ["multilingual","multimodal"]:
        old.update(items[key]["ids"])
    for group in read("reg81_history.json"):
        old.update(group)
    return old


def prepare(folder):
    v2,v1=[get(*row,folder) for row in FILES]
    check(len(v2)==642 and len(v1)==731)
    ids={i for i,g,c,n in v2}
    old=read_previous()
    known={i.rsplit("-",1)[0].replace("__","/").lower() for i in old}
    projects=sorted(set(g for i,g,c,n in v1))
    rows={}
    for i,g,c,n in v1:
        check(i not in old)
        rows.setdefault((g,c),(i,g,c,n))
    # Preserve only the first ID at one repository and base revision.
    def rank(r):
        return sha256(("hepta108/1/"+r[0]).encode("ascii")).hexdigest(),r[0]
    ordered=sorted(rows.values(),key=rank)
    calendar=[]
    codes=[]
    for t in range(8):
        stage=ordered[t*len(ordered)//8:(t+1)*len(ordered)//8]
        cuts=[j*len(stage)//8 for j in (0,3,4,6,8)]
        calendar.append([b-a for a,b in zip(cuts,cuts[1:])])
        for i,g,c,n in stage:
            codes.append([projects.index(g),n,int(i in ids)])
    shared=sorted(g for g in projects if g.lower() in known)
    summary=dict(projects=projects,calendar=calendar,codes=codes,
                 older_overlap=shared,duplicates=len(v1)-len(ordered),
                 raw_join=sum(i in ids for i,g,c,n in v1),
                 kept_join=sum(x[-1] for x in codes),
                 v1=digest(v1),v2=digest(v2),order=digest([x[0] for x in ordered]))
    return summary,[x[0] for x in ordered],{x[0] for x in v1}


if __name__=="__main__":
    sys.stdout.buffer.write(wire(prepare(Path(sys.argv[1]))[0]))
