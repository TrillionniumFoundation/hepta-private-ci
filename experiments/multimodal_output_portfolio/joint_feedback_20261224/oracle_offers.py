"""Exact revaluation with more information. Only numeric offer tables enter."""
from pathlib import Path
import json
import numpy as np

from offer import MODES, PRICE, MENUS, RISK, branch, act, ce, digest, gross, check, measure


def certainty(x,axis=-1,eta=1.):
    return -np.log(np.exp(-eta*x).mean(axis=axis))/eta


def initial(table,menu,force=None):
    # Larger initial quality in any coordinate dominates at the same cost.
    # Initial qualities never enter the signal or laws of subsequent offers.
    ids,_=MENUS[menu]
    a=table["initial"][:,ids,:].max(1)
    if force is not None:
        choices=[i for i in ids if i<4]
        a[:,force]=table["initial"][:,choices,force].max(1)
    return a


def envelope(table,menu,require=False,force=None):
    _,choices=act(menu)
    q=initial(table,menu,force)
    direct=gross(q)-33./256.
    if require:
        direct.fill(-np.inf)
    best={k:direct.copy() for k in RISK}
    choices_used={k:np.full(len(q),-1,dtype=int) for k in RISK}
    # A separate pathwise bound is indexed by the common innovations even
    # if different actions use different conditional risk parameters.
    clair=np.broadcast_to(direct[:,None,None],(len(q),2,2)).copy()
    for a in choices:
        values=branch(table,q[None],choices,a)[0]
        valid=[b for b,item in enumerate([-1]+choices) if not require or a<16 or 0<=item<16]
        if not valid:
            continue
        v=values[:,:,valid]
        clair=np.maximum(clair,v.max(2))
        for risk in RISK:
            eta=1.+((8+PRICE[MODES[a]])/40. if risk=="budget" else 0.)
            after=certainty(v,eta=eta).max(-1)
            root=certainty(after)
            hit=root>best[risk]+1.e-12
            choices_used[risk][hit]=a
            best[risk]=np.maximum(root,best[risk])
    # No conditional risk below one. Price the relaxed upper bound at risk one.
    best["future"]=certainty(clair.reshape(len(q),4))
    return best,choices_used


def compare(a,b):
    v=a-b
    return dict(delta=ce(a)-ce(b),lowest=float(v.min()),highest=float(v.max()),
                win=int((v>1.e-12).sum()),loss=int((v< -1.e-12).sum()))


def upper(table,selection):
    opt={}
    summaries={}
    for menu in MENUS:
        opt[menu],choice=envelope(table,menu)
        values=opt[menu]
        res=dict(future=ce(values["future"]))
        for k in RISK:
            key=menu+"/"+k+"/both"
            y=measure(table,selection["thresholds"],"both",selection["plans"][menu][k]["both"])
            delivered=np.array([q[k] for q in y])
            check(abs(ce(delivered)-selection["scores"][key][k])<1.e-12,"frozen score")
            bound=values[k]
            first=choice[k]
            check((bound>=delivered-1.e-12).all() and (values["future"]>=bound-1.e-12).all(),"relaxations")
            res[k]=dict(value=ce(bound),gap=compare(bound,delivered),stop=int((first==-1).sum()),
                        lexicon=int((first>=16).sum()),neural=int(((first>=0)&(first<16)).sum()))
        summaries[menu]=res
    forced={}
    for k,v in [("paid",dict(require=True))]+[("head"+str(j),dict(force=j)) for j in range(4)]:
        bound,choice=envelope(table,"complete",**v)
        forced[k]={}
        for risk,x in bound.items():
            forced[k][risk]=dict(value=ce(x),dictionary=compare(x,opt["dictionary"][risk]),
                                  full=compare(x,opt["complete"][risk]))
    incremental={risk:compare(x,opt["dictionary"][risk]) for risk,x in opt["complete"].items()}
    quality=[]
    for k in range(4):
        cols=np.arange(4)*4+k
        q=[table["initial"][:,:4,k],table["first"][:,cols].reshape(8,-1),
           table["last"][:,:,:,cols,:].reshape(8,-1)]
        u=np.concatenate(q,axis=1)-table["initial"][:,4,k,None]
        quality.append(dict(n=u.size,win=int((u>1.e-12).sum()),best=float(u.max()),worst=float(u.min()),
                            max_first=float(u[:,:12].max()),max_initial=float(u[:,:4].max())))
    return dict(menus=summaries,forced=forced,incremental=incremental,quality=quality)


def run(w):
    result={}
    names=["ORACLE_OFFERS.md","oracle_offers.py","offer.py","OFFER.md"]
    for phase in ("training","evaluation"):
        name="offer-"+phase+".json"
        index="offer-data-"+phase+".json"
        names.extend((name,index))
        menu,report=[json.loads((w/t).read_bytes()) for t in (name,index)]
        check(all(digest(w/k)==v for k,v in menu["sources"].items()),"frozen")
        path=w/("offer-"+phase+".npz")
        check(digest(path)==report["ledger"],"ledger")
        with np.load(path,allow_pickle=False) as deck:
            result[phase]=upper({k:deck[k] for k in deck.files},menu)
    with (w/"oracle-offers.json").open("x") as f:
        print(json.dumps(dict(sources={k:digest(w/k) for k in names},panels=result),
                         allow_nan=False,sort_keys=True,separators=(",",":")),file=f)


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
