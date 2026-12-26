"""A posteriori distance to any changed action at fixed offsets. No profit optimization."""
from run import (jc, fn, b, Path, np, ORDER, sys, json, play, score_table, feature_blocks,
                 reflected, check, replay, hashlib, DAY_SHA, replace)
from fit_old import train


def mixture(credit,gap):
    v=np.zeros(258)
    if credit is None:
        v[128]=1
    else:
        positive = credit>=0
        knot=((4 if positive else -4)-credit)/jc.G**gap
        q=float(np.clip((knot+4)*16,0,128))
        left=min(127,int(q))
        idx=left if positive else 129+left
        v[idx],v[idx+1]=1-(q-left),q-left
    return v


def minimum(x,model,pair):
    # A different path has a first changed decision. Before it, actions and all
    # observed settlements coincide, so the interpolation weights are fixed.
    table=score_table(x,model)
    act=play(x,table,pair)
    e,o=feature_blocks(x,model)
    idx={k:j for j,k in enumerate(x.idx)}
    best=np.inf
    n=0
    for scenario,(lag,fee) in enumerate(replay.SC):
        for start in range(0,len(x.time),4):
            last=None
            for j in range(start,start+4):
                if j not in idx:
                    continue
                if last is None:
                    v=mixture(None,0)
                    bias=pair[0]
                else:
                    g,c=x.pay[last,lag]
                    credit=act[scenario,last]*g-c-fee
                    if not np.isfinite(credit):
                        break
                    v=mixture(credit,j-last)
                    bias=pair[1]
                E,O=e[idx[j]],o[idx[j]]
                m,d=v@table[j]
                advantage=m+abs(d)+bias
                side=1 if d>=0 else -1
                active=advantage>0 and d!=0
                check(act[scenario,j]==(side if active else 0),"decision")
                check(d!=0 or advantage<0,"degenerate tie")
                # Distances to nearest gate face, or (if active) the side tie.
                v2=v@v
                gate=abs(advantage)/np.sqrt(v2*(E@E+O@O))
                flip=abs(d)/np.sqrt(v2*(O@O)) if active else np.inf
                distance=min(gate,flip)
                if distance<best:
                    best=distance
                    if gate<=flip:
                        kind="gate"
                        factor=-advantage/(v2*(E@E+O@O))
                        de,do=factor*np.outer(E,v),side*factor*np.outer(O,v)
                    else:
                        kind="sign"
                        de=np.zeros_like(model.mean)
                        do=(-d/(v2*(O@O)))*np.outer(O,v)
                n+=1
                if active:
                    if last is not None:
                        break
                    last=j
    norm=np.sqrt((de*de).sum()+(do*do).sum())
    check(abs(norm-best)<1e-13 and best>0,"witness norm")
    # Perturb only inside this scope. Neither witness is scored for money.
    for factor,changed in ((.9999,False),(1.0001,True)):
        changed_model=replace(model,mean=model.mean+factor*de,side=model.side+factor*do)
        new=play(x,score_table(x,changed_model),pair)
        check(bool(np.any(act!=new))==changed,"boundary witness")
    return dict(infimum=best,face=kind,decisions=n)


def measure(path,dayfolder):
    _,parts,_=jc.inputs(path)
    nets={name:train(parts["fit"],name)[0] for name in ORDER}
    model=nets["direct"]
    norm={}
    for name,net in nets.items():
        for kind in ("f64","f32"):
            def cast(x):
                return x if kind=="f64" else x.astype("f4").astype(float)
            norm[name+"_"+kind]=np.sqrt(np.sum((cast(net.mean)-model.mean)**2)
                                        +np.sum((cast(net.side)-model.side)**2))
    panels,receipt=b.build(dayfolder)
    signature=b"".join(bytes.fromhex(receipt["hours"][str(h)]["sha256"]) for h in range(5,16))
    check(hashlib.sha256(signature).hexdigest()==DAY_SHA)
    result={}
    for clock,raw in panels.items():
        x=fn.unpack(raw)
        result[clock]=dict(full_shared=minimum(x,model,fn.TRANSFER),
                           flip_shared=minimum(x,reflected(model),fn.TRANSFER),
                           flip_C=minimum(x,reflected(model),fn.GRID_FLIP))
    least=min(item["infimum"] for values in result.values() for item in values.values())
    check(max(norm.values())<least,"solver displacement")
    return dict(clocks=result,linear_distance_to_f64_direct=norm,minimum=least,
                ratio=least/max(norm.values()),checked_witness_pairs=15)


if __name__=="__main__":
    print(json.dumps(measure(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,allow_nan=False))
