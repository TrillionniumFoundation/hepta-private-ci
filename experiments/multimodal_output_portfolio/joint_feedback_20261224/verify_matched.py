"""Recompute lotteries, balances and the telescoping decomposition without private panel data."""
from math import hypot
from statistics import mean
from verify_spoken import require,sources,read
from verify_tower import close
from request_book import FEES


def u(x):
    return x-.45*(hypot(x-.6,.35)-.35)


def verify():
    data=read("matched-request.json")
    sources(data)
    require(data["used_dev"] and data["simulator"] and data["records"]==84 and
            max(data["errors"].values())<1.e-6 and
            data["errors"]["cash"]==data["errors"]["book"]==data["errors"]["levels"]==0.)
    rows=data["by_fee"]
    for fee,r in zip(FEES,rows,strict=True):
        require(r["fee"]==fee and r["balance"]==84*256-r["purchased"]*fee and
                0<=r["released"]<=r["purchased"]<=84 and r["improved"]+r["lost"]<=r["purchased"])
        close(r["before"],rows[0]["before"])
        require(r["after"]<=r["content"]+1.e-11 and
                min(abs(r["static"]-r[k]) for k in ("before","always"))<1.e-11)
        if r["purchased"]==0:
            for k in ("disclosed","content","after"):
                close(r[k],r["before"])
    require(len(set(r["forecast"]for r in rows))==6)
    for j,key in enumerate(("full","positive")):
        r=data[key]
        for name,value in r.items():
            close(u(value),mean(u(row[name])for row in rows[j:]))
        terms=[r[b]-r[a] for a,b in (("before","disclosed"),("disclosed","content"),("content","after"))]
        close(sum(terms),r["after"]-r["before"])
        print(key,terms,r["after"]-r["static"])


if __name__=="__main__":
    verify()
