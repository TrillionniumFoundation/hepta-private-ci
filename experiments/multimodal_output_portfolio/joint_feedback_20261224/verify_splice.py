"""Only public aggregates. Check masks, unchanged orders' control, prices and harm counts."""
from verify_spoken import read,sources,require
from verify_fluid import near
import base64
import struct
import zlib
import statistics

Q=2**24


def verify():
    s=read("splice-orders.json")
    ev=read("splice-evaluation.json")
    prior=read("tariff-evaluation.json")
    for a in (s,ev):
        sources(a)
    require(len(s["checks"])==12 and s["error"]<1.e-12 and s["records"]==7680)
    f=len(s["codes"][1])
    for k,block in s["orders"].items():
        a=list(struct.iter_unpack("<16I",zlib.decompress(base64.b64decode(block,validate=True))))
        require(len(a)==12*3*f and all(sum(x)==Q and (k=="robust" or max(x)==Q) for x in a))
        if k not in ("motion","all"):
            require(all(sum(x[8:])==0 for x in a))
        if k=="motion":
            require(all(x[0]+x[8]==Q for x in a))
        for i,r in enumerate(s["checks"]):
            q=a[i*3*f:(i+1)*3*f]
            if k=="robust":
                require(sum(max(x)<Q for x in q)==r["mixed"])
            if k=="fixed":
                require(all(x[3 if i<4 else 2]==Q for x in q))
            if k=="base":
                require(all(x[0]==Q for x in q))
    for r in s["checks"]:
        require(r["source"]<1.e-12 and r["slack"]>=-2.e-10 and r["stress"]>=r["q24"]-2.e-10 and
                r["q24"]>0 and r["hard"]>0 and r["upper"]-r["q24"]<1.e-10)
        near(r["bounds"]["robust"],r["q24"])
        near(r["bounds"]["hard"],r["hard"])
    for name,v in ev["panels"].items():
        old=prior["panels"][name]
        require(v["n"]==old["n"] and v["groups"]==old["groups"] and v["error"]<2.e-11)
        for r,b in zip(v["reports"],old["reports"],strict=True):
            ref=b["top"]["2"]["static"]
            near(r["base"]["ce"],ref[0])
            for m,t in r.items():
                require(0<=t["rate"]<=.5000000001)
                if m not in ("all","motion"):
                    near(t["loss"][3],ref[9])
                c=t["charge"]
                require(c["error"]<2.e-11)
                if c["status"]=="priced":
                    require(t["ce"]>=ref[0]-1.e-12 and 0.<=c["lo"]<c["hi"]<=c["lo"]+1.e-7)
                elif c["status"]=="unchanged":
                    near(t["ce"],ref[0])
                else:
                    require(c["status"]=="no_surplus" and t["ce"]<=ref[0]+1.e-12)
        for avg,lo,hi,pos,neg in v["people"].values():
            require(lo-1.e-10<=avg<=hi+1.e-10 and pos+neg<=v["groups"])
        print(name,statistics.mean(t["fixed"]["ce"]-t["base"]["ce"] for t in v["reports"]))


if __name__=="__main__":
    verify()
