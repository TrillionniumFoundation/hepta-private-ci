"""Public verification of plan immutability, tickets, values and rounding bounds."""
from math import exp,log
import numpy as np
from blend import Q,SETS,tickets
from verify_spoken import read,sources,require
from verify_fluid import near


def verify():
    prior=read("blend-training.json")
    for phase in ("training","evaluation"):
        a=read("blend-"+phase+".json")
        bank=read("blend-bank-"+phase+".json")
        orig=read("offer-"+phase+".json")
        sources(a)
        sources(bank)
        require(a["plans"]==prior["plans"] and bank["n"]==8 and bank["matched"]==120 and
                bank["off_mask_errors"]==[0]*3 and a["phase"]==bank["phase"]==phase)
        require(len(a["plans"])==15 and len(a["scores"])==10 and len(a["contrasts"])==13)
        sc=a["scores"]
        for k,scope in SETS.items():
            for stage in ("fixed","both"):
                key=k+"_"+stage
                value=sc[key]
                require(value["mean"]>=value["actual"]-1.e-12 and value["ties"]>=0 and
                        len(value["quality"])==4 and all(0<=z<=1. for z in value["quality"]))
                if k=="copy":
                    near(value["actual"],orig["scores"]["dictionary/budget/"+stage]["budget"])
                if k in ("whole","holes","combined"):
                    require(value["activated"]==8)
                    base=sc[("signal_" if k=="combined" else "copy_")+stage]
                    near(value["break_even"],value["actual"]-base["actual"])
                else:
                    require(not value["activated"] and value["break_even"] is None)
                n=L=H=R=0
                for i in range(1 if stage=="fixed" else 2):
                    g=a["plans"][key+"_"+str(i)]
                    require(g["n"]>0 and g["t"] in range(3) and len(g["choices"])==3)
                    for t,row in enumerate(g["choices"]):
                        w=np.array(row["w"])
                        u=np.array(row["units"])
                        require(row["t"]==t and w.shape==(3,len(scope)) and min(w.flat)>=0. and
                                max(abs(w.sum(1)-1.))<1.e-13 and np.array_equal(tickets(w),u) and
                                min(u.flat)>=0 and (u.sum(1)==Q).all() and
                                0.<=row["gap"]<4.e-8 and row["rounding"]>=0.)
                    sel=g["choices"][g["t"]]["ce"]
                    near(sel,max(x["ce"]for x in g["choices"]))
                    H+=g["n"]*exp(-max(x["ce"]+x["gap"]for x in g["choices"]))
                    R+=g["n"]*exp(-max(x["ce"]+x["gap"]+x["rounding"]for x in g["choices"]))
                    L+=g["n"]*exp(-sel)
                    n+=g["n"]
                require(n==8 and 0.<=log(L/H)+1.e-12<4.1e-8)
                if phase=="training":
                    near(-log(L/n),value["relaxed"])
                    require(value["q24"]<=-log(H/n)+1.e-12 and value["actual"]<=-log(R/n)+1.e-12)
        for name,x in a["contrasts"].items():
            keys=name.split("_")
            if len(keys)==2:
                k=keys[0]
                p,q=k+"_both",k+"_fixed"
            else:
                k,b,s=keys
                p,q=k+"_"+s,b+"_"+s
            near(x["delta"],sc[p]["actual"]-sc[q]["actual"])
            require(0<=x["wins"]+x["losses"]<=8 and
                    x["worst"]-1.e-12<=x["delta"]<=x["best"]+1.e-12)
        print(phase,a["contrasts"]["combined_signal_both"]["delta"])


if __name__=="__main__":
    verify()
