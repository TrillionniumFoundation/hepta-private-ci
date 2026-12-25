"""Audit the opportunity bounds and componentwise dominance from aggregate margins."""
from verify_spoken import sources,read,require
from verify_fluid import near
from offer import MENUS,RISK


def compare(r,x,y):
    near(r["delta"],x-y)
    require(r["lowest"]-2.e-12<=r["delta"]<=r["highest"]+2.e-12 and
            0<=r["win"]<=8-r["loss"]<=8)


def check():
    r=read("oracle-offers.json")
    sources(r)
    for phase,panel in r["panels"].items():
        delivered=read("offer-"+phase+".json")
        sources(delivered)
        require(set(MENUS)==set(panel["menus"]) and len(panel["quality"])==4)
        for d in panel["quality"]:
            require(d["n"]==8*(4+4*2+18*2*4*2) and d["win"]==0
                    and d["worst"]<=d["max_initial"]<=d["max_first"]<=d["best"]<0.)
        for menu,vals in panel["menus"].items():
            require(vals["future"]+2.e-12>=vals["fixed"]["value"]+1.e-12>=vals["budget"]["value"])
            for k in RISK:
                a=vals[k]
                require(a["lexicon"]+a["stop"]+a["neural"]==8 and a["gap"]["loss"]==0)
                compare(a["gap"],a["value"],delivered["scores"][menu+"/"+k+"/both"][k])
        for k in (*RISK,"future"):
            def upper(menu):
                v=panel["menus"][menu][k]
                return v if k=="future" else v["value"]
            pure=upper("dictionary")
            full=upper("complete")
            near(pure,full)
            near(upper("retention"),upper("raw"))
            compare(panel["incremental"][k],full,pure)
            for z in panel["forced"].values():
                v=z[k]
                compare(v["full"],v["value"],full)
                compare(v["dictionary"],v["value"],pure)
                require(v["full"]["highest"]<=2.e-12)
            v=panel["forced"]["paid"][k]
            require(v["full"]["highest"]<=-3./256.+2.e-12)
        print(phase,panel["menus"]["complete"]["budget"],panel["forced"]["paid"]["budget"]["dictionary"])


if __name__=="__main__":
    check()
