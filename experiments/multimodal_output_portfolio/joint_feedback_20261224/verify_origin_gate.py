"""Verify both minimax and mean-price selectors and historical endpoint identities."""
from statistics import mean
from verify_spoken import read,sources,require
from verify_tower import close


def verify():
    p=read("origin-gates.json")
    z=read("origin-gate-transfer.json")
    d=read("conditional-origin.json")
    for q in (p,z,d):
        sources(q)
    require(p["rules"]==[["fixed",i/16,0]for i in range(17)]+[
        ["odds",u,t]for u in range(-6,7) for t in (1,2,4,0)])
    require(len(p["selections"])==6 and z["max_error"]<2.e-10 and z["exploratory"])
    count=0
    for j,v in enumerate(p["selections"]):
        require(v["fold"]==j and len(v["choices"])==3 and v["classifier"]["residual"]<1.e-11)
        for row in v["choices"]:
            a,b=row["prices"]
            require(row["check"]<2.e-10 and len(a)==len(b)==69)
            h,k=max(a[0],a[16]),max(b[0],b[16])
            lowest=[min(x-h,y-k)for x,y in zip(a,b)]
            avg=[(x+y)/2 for x,y in zip(a,b)]
            r,s=row["protect"],row["average"]
            require(r==lowest.index(max(lowest)) and s==avg.index(max(avg)))
            close(lowest[r],row["guaranteed"])
            close(avg[s]-avg[r],row["cost"])
            count+=len(a)+len(b)
    tags=z["labels"]
    require(tags==["old","local","half","posterior","even","nonzero","neighbors","average","protect",
                   "off","old_paid","local_paid","average_paid","protect_paid"])
    for key,panel in z["panels"].items():
        n=panel["groups"]
        require(n==(26 if key=="lists" else 4) and len(panel["means"])==3 and
                all(len(x)==2 and min(x)>=0. and max(x)<=1. for x in panel["shares"]))
        avg=list(map(mean,zip(*panel["means"],strict=True)))
        for row,ref in zip(panel["means"],d["prices"][key],strict=True):
            require(len(row)==len(tags))
            for a,b in ((0,5),(1,10),(10,6),(11,11)):
                require(abs(row[a]-ref[b])<=z["max_error"]+2.e-13)
        if key=="lists":
            for a,b in zip(avg,zip(*panel["views"],strict=True),strict=True):
                close(a,mean(b))
        for mode,groups in panel["by_group"].items():
            ix=tags.index(mode)
            for i,x in enumerate(groups["average"]):
                require(groups["worst"][i]-1.e-12<=x<=groups["best"][i]+1.e-12 and
                        groups["wins"][i]+groups["losses"][i]<=n)
                if key=="lists":
                    close(avg[ix]-avg[i],x)
        print(key,avg[8]-avg[0],avg[8]-avg[1],avg[8]-avg[9])
    print(count,"weighted portfolio values")


if __name__=="__main__":
    verify()
