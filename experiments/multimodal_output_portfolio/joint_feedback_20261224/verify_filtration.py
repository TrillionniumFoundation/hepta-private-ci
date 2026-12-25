"""Recheck the public price, provider, value and lower-bound records."""
import base64
import struct
import zlib
from verify_spoken import read,require,sources
from verify_fluid import transform,near

Q=2**24


def verify():
    a=read("filtration-orders.json")
    b=read("filtration-evaluation.json")
    old=read("tariff-evaluation.json")
    sources(a)
    sources(b)
    c=len(a["codes"][0])
    require(c==104 and len(a["codes"][1])==415 and a["draws"]==53 and len(a["reports"])==12 and
            min(a["slacks"].values())>=-1.e-10)
    for name,text in a["orders"].items():
        words=list(struct.iter_unpack("<III",zlib.decompress(base64.b64decode(text,validate=True))))
        require(len(words)==12*6*c and all(sum(u)==Q for u in words))
        for m in range(12):
            row=words[m*6*c:(m+1)*6*c]
            n=sum(max(u)<Q for u in row)
            require(n==(a["reports"][m]["mixed"] if name=="robust" else 0))
            if name=="static":
                require(all(u[a["rules"][m][j//c]]==Q for j,u in enumerate(row)))
    for r in a["reports"]:
        require(r["variables"]==21553 and r["rows"]==39380 and r["apply"] and
                all(q==[64,64,128]for price in r["splits"]for q in price))
        require(0<=r["upper"]-r["q24"]+1.e-11<1.e-10 and
                r["robust"]>1.e-10 and r["relaxed_upper"]>=r["robust_vertex"] and
                r["pooled_vertex"]<0.)
        near(r["primal"],r["lp"])
        near(r["robust"],r["q24"])
        for k in a["orders"]:
            require((0. if k=="static" else r[k])<=min(r[k+u]for u in ("_vertex","_mixed","_full"))+1.e-10)
    for key,r in b["panels"].items():
        z=old["panels"][key]
        require(r["groups"]==z["groups"] and r["n"]==z["n"] and r["error"]<3.e-11)
        for i,v in enumerate(z["reports"]):
            for x,y in zip(r["summary"]["static"][i],v["top"]["2"]["static"],strict=True):
                near(x,y)
            for k,rows in r["summary"].items():
                x=rows[i]
                require(len(x)==10 and 0<=x[3]<=x[2]+1.e-12<=x[1]+2.e-12 and 0<=x[1]<=1.+1.e-12)
                near(x[5],r["summary"]["static"][i][5])
                if key=="train":
                    near(transform(x[0])-transform(r["summary"]["static"][i][0]),a["reports"][i][k+"_full"])
        for v in r["contrasts"].values():
            require(v[1]-1.e-10<=v[0]<=v[2]+1.e-10 and v[3]+v[4]<=r["groups"])
        print(key,r["contrasts"]["robust_static"])


if __name__=="__main__":
    verify()
