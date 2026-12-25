"""Verify the endpoints and the reported per-group differences of the session benchmark."""
from statistics import mean
from verify_spoken import read,sources,require
from verify_tower import close


def verify():
    obj=read("session-origin.json")
    prev=read("origin-gate-transfer.json")
    for record in (obj,prev):
        sources(record)
    require(obj["used_dev"] and obj["stages"]==["cold","short","full"])
    require(obj["labels"]==["old","local","posterior","one","four","sixteen","sixtyfour","vote",
            "prior","reset4","reset16","off","old_paid","local_paid","sixteen_paid"])
    gap=0.
    for k,base in prev["panels"].items():
        p=obj["panels"][k]
        require(len(p["values"])==3 and p["n"]==base["groups"])
        for row,old in zip(p["values"],base["means"],strict=True):
            require(len(row)==15)
            for a,b in ((0,0),(1,1),(2,3),(12,10),(13,11)):
                gap=max(gap,abs(row[a]-old[b]))
        v=list(map(mean,zip(*p["values"],strict=True)))
        for i,x in enumerate(p["average"]):
            require(p["worst"][i]-1.e-12<=x<=p["best"][i]+1.e-12 and
                    0<=p["wins"][i]+p["losses"][i]<=p["n"])
            if k=="lists":
                close(v[5]-v[i],x)
        require(len(p["stages"])==3 and all(0<=a<=1 and b==b for a,b in p["stages"]))
        require(len(p["weights"])==11 and all(0.<=a<=1.+1.e-12 for a in p["weights"]))
        close(p["weights"][0],0.)
        close(p["weights"][1],1.)
        close(p["average"][5],0.)
        print(k,v[5]-max(v[:2]),v[5]-v[11],v[14]-max(v[12:14]))
    require(gap<2.e-10)
    close(obj["gap"],gap)


if __name__=="__main__":
    verify()
