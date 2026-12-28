"""Regenerate all six expected typed results and source identities without SQLite or NumPy."""
from hashlib import sha256
from pathlib import Path
import json,random,sys
from lineage_source import digest,wire,check

DOMAINS=("engineering","laboratory","logistics")
OPS=["current","history","semantic","procedure","change","apply"]


def read(key):
    return json.loads(Path("reg104_"+key+".json").read_bytes())


def stable(o):
    return sha256(json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()


def material(domain,seed):
    rng=random.Random(seed^int(sha256(domain.encode()).hexdigest()[:8],16))
    scope=f"v6.{domain}.{seed}"
    prefix=("unit","sample","lot")[DOMAINS.index(domain)]
    rows={}
    for i in range(24):
        token=stable([seed,domain,i,"post-router-fit"])[:12]
        key=prefix+"-"+token
        prior,mid,v=[rng.randint(-90,90) for _ in range(3)]
        y=dict(factor=rng.choice([-7,-3,-2,2,3,5,7]),label="attribute-"+token)
        op=(i+seed)%5
        f=dict(opcode=("identity","add_bias","multiply","affine","clamp")[op],
               bias=rng.randint(-25,25),limit=rng.randint(20,70))
        b,r,u=f["bias"],f["limit"],v*y["factor"]
        result=[v,v+b,u,u+b,max(-r,min(r,u+b))][op]
        ids=[]
        for j,(val,at,tag) in enumerate(zip([prior,mid,v,y,f],
              [20250101,20250201,20250301,20240101,20240101],
              ["event0","event1","event2","semantic","procedure"],strict=True)):
            ids.append(stable(dict(seq=i*5+j+1,scope=scope,entity=key,kind="event" if j<3 else tag,
                 effective_at=at,value_digest=stable(val),origin_id=f"fixture.{domain}.{i}.{tag}",predecessor=None)))
        rows[key]=[(v,[ids[2]]),(mid,[ids[1]]),(y,[ids[3]]),(f,[ids[4]]),
                   (v-prior,[ids[2],ids[0]]),(result,ids[2:])]
    return rows


def run():
    trial=read("run")
    check(trial["operations"]==OPS and trial["methods"]==["exact","parameter","hia"])
    check(len(trial["outputs"])==48 and trial["reopened"]==digest(trial["outputs"]))
    count=0
    size=0
    for index,(domain,seed,pin,output,n) in enumerate(trial["outputs"]):
        check(domain==DOMAINS[index//16] and seed==20515+index%16 and len(pin)==64 and n>0)
        data=material(domain,seed)
        expected=[[k,op,v,ids,pin] for k in sorted(data)
                  for op,(v,ids) in zip(OPS,data[k],strict=True)]
        check(digest(expected)==output and len(expected)==144)
        count+=len(expected)
        size+=n
    check(count==trial["each"]==6912)
    records=read("revision")
    check(len(records)==3)
    for domain,item in zip(DOMAINS,records,strict=True):
        values=material(domain,20531)
        key=min(values)
        prior=values[key][2][1][0]
        new=stable(dict(seq=121,scope=f"v6.{domain}.20531",entity=key,kind="semantic",
                        effective_at=20240101,value_digest=stable(dict(label="corrected",factor=101)),
                        origin_id="correction",predecessor=prior))
        check(item["domain"]==domain and item["source_ids"]==[prior,new])
        check(len(set(item["versions"]))==3 and item["interrupted"]==73 and item["final_cut"]==122)
        check(item["stages"]==[[144,0],[144,0],[142,2]] and item["cold"]==[142,2])
    return dict(queries_per_reader_phase=count,phases=2,readers=3,revision_cases=len(records),parameter_bytes=size,
                original_tests=sum(read("original").values()),receipts=digest([trial,records]))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
