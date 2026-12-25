"""Residual cost per switched arrival under the predeclared utility-price convention."""
from statistics import median
from verify_spoken import sources,require,read
from verify_dispatch_cost import summarize


def rates(records,name):
    rows=records["records"]
    base=sum(x["ns"]["paid"] for x in rows)
    live=sum(x["ns"]["table"] for x in rows)
    ref=sum(x["ns"][name] for x in rows)
    return dict(seconds=[s*1.e-9 for s in (base,live,ref)],
                counts=[sum(x["ns"][name]<x["ns"][k]for x in rows)for k in ("paid","table")],
                median=[median(x["ns"][name]/x["ns"][k]for x in rows)for k in ("paid","table")])


def conservative(records,k,benchmark):
    # A common currency per second. Each block is charged only its nonnegative
    # measured excess, shared among the active decisions. Protect both late dates.
    a=read("splice-evaluation.json")["panels"]
    slopes=[]
    floors=[]
    ceilings=[]
    for x in records["records"]:
        if k is not None and x["panel"]!=k:
            continue
        charge=a[x["panel"]]["reports"][x["match"]]["fixed"]["charge"]
        require(charge["status"]=="priced"and x["active"]>0)
        d=max(0,x["ns"][benchmark]-x["ns"]["paid"])*1.e-9/x["active"]
        slopes.append(d)
        if d>0:
            floors.append(charge["lo"]/d)
            ceilings.append(charge["hi"]/d)
    return dict(maximum=max(slopes),positive=len(floors),guaranteed=min(floors)if floors else None,
                ceiling=min(ceilings)if ceilings else None)


def verify():
    a=read("dispatch-memo.json")
    sources(a)
    summarize(a,"memo")
    require(a["refused"]==4)
    counts=[sum(x["counts"][j]for x in a["records"])for j in range(3)]
    require(all(x["counts"][0]==(2 if x["panel"]=="train_more"else 1) and
                x["counts"][1]>0 and x["counts"][2]==0 for x in a["records"]))
    print(counts,rates(a,"memo"))
    for k in (None,"train","train_more","dev","dev_more"):
        print(k,conservative(a,k,"memo"),conservative(a,k,"table"))


if __name__=="__main__":
    verify()
