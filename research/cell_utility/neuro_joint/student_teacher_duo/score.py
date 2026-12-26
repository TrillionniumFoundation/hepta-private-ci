"""One fixed comparison per fresh mechanism. No re-selection using outcomes."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import lcm,prod
from pathlib import Path
import sys

from . import confirm as x

r,t,np,g,check,HERE=x.r,x.t,x.np,x.g,x.check,x.HERE
UNIT=48*r.e.UNIT
GRID=10**9
MULTIPLIER=40


def test(values,B,M):
    check(B>0 and M>=0 and len(values)>=2 and all(type(v) is int for v in values))
    scale=lcm(UNIT,B.denominator,M.denominator,GRID)
    base=int(B*scale)
    offset=int((B+M)*scale)
    terms=[base+v*(scale//UNIT) for v in values]
    check(min(terms)>=0)
    product=prod(terms)
    step=scale//GRID
    n=len(values)
    def valid(query):
        return product>=MULTIPLIER*max(0,offset+step*query)**n
    low=-offset//step
    high=max(terms)//step+1
    while high-low>1:
        center=(low+high)//2
        if valid(center):
            low=center
        else:
            high=center
    check(valid(low) and not valid(low+1))
    lower=Q(low,GRID)
    positive=product>MULTIPLIER*offset**n
    check(lower==0 or positive==(lower>0))
    return dict(level="1/40",B=str(B),M=str(M),panels=n,bits=product.bit_length(),positive=positive,
                lower=str(lower),average_y=str(Q(sum(values),n*UNIT)))


def transfer(proof,laws,earlier):
    # Activation depends only on earlier panels. Multiply by a conservative endpoint.
    value=Q(proof["lower"])
    scale=r.N*t.GRID
    def scale_low(interval):
        return str(value*Q(interval[int(value<0)],scale))
    diff=[laws[0]-earlier[1],laws[1]-earlier[0]]
    check(0<laws[0]<=laws[1]<=scale and 0<=earlier[0]<=earlier[1]<=scale)
    low=scale_low(laws)
    return dict(admit_rate=[str(Q(v,scale)) for v in laws],delta_rate=[str(Q(v,scale)) for v in diff],
                lower=low,improvement=scale_low(diff) if diff[0]>=0 else None,
                passed=proof["positive"] and Q(low)>0)


def profiles(number,kind):
    people=x.population(number,kind)
    check(people.shape==(x.COUNT,48) and people.min()>=0 and people.max()<96)
    H,O=x.KINDS
    if kind==H:
        for low,high in g.t.t.INTERVALS:
            seen=(people>=low)&(people<high)
            check((seen.sum(axis=1)==16).all())
            check((np.where(seen,people,-1).max(axis=1)==np.where(seen,people,96).min(axis=1)).all())
    else:
        check(kind==O and (people==people[:,0:1]).all())
    return people


def decode(item,raw,rest):
    check(item["decisions"]==sha256(raw).hexdigest() and len(raw)==item["bytes"]==x.COUNT*(48*8+2))
    controls=np.frombuffer(raw,dtype=np.uint8,count=x.COUNT*2).reshape(x.COUNT,2)
    decisions={key:controls[:,i] for i,key in enumerate(r.METHODS)}
    check((controls<=2).all() and r.dump(decisions)[1]==item["commands"])
    data=np.frombuffer(raw,dtype="<u2",offset=x.COUNT*2).reshape(x.COUNT,48,2,2).astype(np.int64)
    first,arm=data[:,:,:,0],data[:,:,:,1]
    check(np.all((first==0)|((first>=512-rest)&(first<512))))
    check(arm.min()>=0 and arm.max()<=x.sim.m.K and np.all((arm!=0)|(first==0)))
    return decisions,data


def costs(kind,bill,timing,receipt,selection,lower,settings):
    spent=timing[kind]
    count=x.COUNT*48
    actual=spent["tree"]
    check(bill==x.tree.ledger(x.COUNT,4,1) and bill["sends"]==145)
    tree=Q(actual["cpu"]+actual["children"]+spent["encode"]["cpu"],10**9*count)
    selection_fee=Q(spent["phases"]["four"]["cpu"]-spent["phases"]["local"]["cpu"],10**9*count)
    models={}
    for name,label in (("admit","control"),("duo","checked")):
        law=settings[label]["laws"][kind]
        frequency=lambda field,index:Q(law[field][index],t.GRID*r.N)
        controller=Q(sorted(v["cpu"] for v in spent["control"][name])[4],10**9*count)
        wire=Q(145,48)*frequency("sent",1)
        cpu=tree*frequency("sent",1)+selection_fee*frequency("active",int(selection_fee>=0))+controller
        measured=selection["usage"][name]
        models[name]=dict(wire=str(wire),cpu=str(cpu),controller=str(controller),
                          observed_wire=measured["wire"],observed_frames=94*(measured["probe"]+measured["active"]))
        if name=="duo":
            initial=receipt["student_bytes"]+receipt["packet"]["table"]["zlib"]
            examples={}
            for windows in (1,100,1000,10000,None):
                bytes_=wire+(Q(initial,windows) if windows else 0)
                time=cpu+(Q(timing["rebuild"]["all"]["cpu"],10**9*windows) if windows else 0)
                examples[str(windows) if windows else "warm"]=dict(bytes=str(bytes_),seconds=str(time),
                    cpu_break_even=str(lower/time) if lower>0 and time>0 else None,
                    byte_break_even=str(lower/bytes_) if lower>0 else None)
            models[name].update(first_bytes=initial,examples=examples)
    return dict(experiment=bill,unit_tree_cpu=str(tree),unit_extra_selection=str(selection_fee),models=models)


def run(body):
    posted=(HERE/"decisions.json").read_bytes()
    clock=(HERE/"decisions_runtime.json").read_bytes()
    receipt=json.loads(posted)
    timing=json.loads(clock)
    settings=json.loads((HERE/"selection.json").read_bytes())
    number,seed=x.entropy()
    check(receipt["files"]==x.identity() and settings["files"]==r.f.identity())
    check(sha256(body).hexdigest()==receipt["digest"] and receipt["seed"]==seed)
    hidden,mistake,rest=x.sim.mean.load()
    check(rest==458 and hidden==Q(112897,115200))
    limits=dict(zip(x.KINDS,(hidden,Q(rest,300)),strict=True))
    table=r.e.gain_table()
    limit=r.e.REMAINING*int(np.abs(table).max())
    groups={}
    offset=0
    for kind in x.KINDS:
        info=receipt["groups"][kind]
        data=body[offset:offset+info["bytes"]]
        offset+=len(data)
        commands,rows=decode(info,data,rest)
        gains=table[profiles(number,kind)]
        report,delta=r.scores(rows,gains,commands,limit)
        relevant=np.where(gains>0,delta,0)
        values=relevant.sum(axis=1).tolist()
        other=(delta-relevant).sum(axis=1).tolist()
        histogram=Counter(zip(values,other,strict=True))
        proof=test(values,limits[kind],mistake)
        proof.update(average_x=r.e.average(delta),omitted=r.e.average(delta-relevant))
        check(Q(proof["average_y"])+Q(proof["omitted"])==Q(proof["average_x"]))
        check(proof["average_x"]==report["pairs"]["four_local"]["delta"])
        active=lambda method:settings[method]["laws"][kind]["active"]
        bound=transfer(proof,active("checked"),active("control"))
        prices=costs(kind,info["network"]["ledger"],timing,receipt,report,Q(bound["lower"]),settings)
        groups[kind]=dict(proof=proof,primary=bound,observed=report,fees=prices,
                          frequencies=[[v,w,k] for (v,w),k in sorted(histogram.items())])
    check(offset==len(body) and x.identity()==receipt["files"])
    return dict(receipt=sha256(posted).hexdigest(),clock=sha256(clock).hexdigest(),groups=groups,
                passed=all(row["primary"]["passed"] for row in groups.values()),unit=UNIT,simultaneous="19/20")


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).read_bytes()),indent=2,sort_keys=True))
