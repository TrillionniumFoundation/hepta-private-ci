"""Public cross-checks on released bound values and linkage to the frozen programs."""
from statistics import mean
from verify_spoken import sources, read, require
from verify_fluid import near,transform,train


def main():
    fit=train()
    a,b,c=[read("fluid-"+k+".json") for k in ("separation","dual","enclosed")]
    for r in (a,b,c):
        sources(r)
        require(len(r["reports"])==24)
    sep,reg,gaps,width=[],[],[],[]
    for j,(x,y,z) in enumerate(zip(a["reports"],b["reports"],c["reports"],strict=True)):
        item=fit["reports"][j]
        require(len(x["x"])==164 and min(x["x"])>=0. and max(x["x"])<=1.)
        for label,v in zip(("constant","recursive"),x["own"]):
            near(transform(item["scores"][label][label]),v)
        near(mean(x["own"])-2.e-10,x["lower"])
        near(x["proof"]["value"], y["proof"]["value"])
        for t in (x["proof"],y["proof"]):
            require(len(t["dual"])==item["edges"] and min(t["dual"],default=0.)>=0.)
            near(t["upper"],t["value"]+t["linear"]+t.get("charge",t.get("error"))+t["pad"])
            require(t["upper"]>=x["checked"] and t["linear"]>=0.)
        near(y["upper"],min(x["proof"]["upper"],*y["alternatives"]))
        for row,cap in ((x,x["proof"]["upper"]),(y,y["upper"])):
            near(row["separation"],x["lower"]-cap)
            require((row["separation"]>0)==row["resolved"])
            near(row["conservative_ce"],2*max(0.,row["separation"])/1.45)
        for check in z["uniform"]:
            require(check["minimum"]==min(v["minimum"] for v in check["stages"])>0.
                    and len(check["stages"])==4 and max(v["ratio"] for v in check["stages"])<1.)
        t=z["tests"]
        for name,h in t.items():
            v=x["proof"]["value"] if name=="joint" else item["controls"][name]["proof"]["discounted"]
            require(h["value"][0]-2.e-12<=v<=h["value"][1]+2.e-12)
            require(h["margin"]>0. and h["charge"]>=0. and h["linear"]>=0.)
            require(h["upper"]>=h["value"][1] and h["ce_upper"]>=h["ce"][1])
            near(h["upper"],h["value"][1]+h["charge"]+h["linear"])
            near(transform(h["ce_upper"]),h["upper"])
            if name!="joint":
                gaps.append(h["ce_upper"]-h["ce"][0])
            width.append(h["value"][1]-h["value"][0])
        near(z["separation"],(t["constant"]["value"][0]+t["recursive"]["value"][0])/2-t["joint"]["upper"])
        near(z["regret"],2.*z["separation"]/1.45)
        sep.append(z["separation"])
        reg.append(z["regret"])
    print("positive",sum(v["resolved"] for v in a["reports"]),sum(v["resolved"] for v in b["reports"]),
          sum(k>0. for k in sep))
    print("separation",min(sep),mean(sep),max(sep),"regret",min(reg),"max price width",max(width))
    print("separate CE gaps",mean(gaps),max(gaps))


if __name__=="__main__":
    main()
