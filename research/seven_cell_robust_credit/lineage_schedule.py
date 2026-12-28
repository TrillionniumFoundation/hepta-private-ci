"""Six fixed memory heads, one full minibatch, and unique validation minima only."""
from random import Random

from lineage_source import check


def schedule(names,measure,seed):
    check(len(names)==len(set(names))==6)
    rng=Random(seed)
    trace=[]
    accepted=[]
    seen=set()
    training={}
    valid={}
    moves=[]

    def ask(key,blocks):
        values=[measure(key,i) for i in blocks]
        check(all(type(v) is int and 0<=v<1<<30 for v in values))
        trace.append([key,list(blocks),values])
        if len(blocks)==6:
            row=[v for i,v in sorted(zip(blocks,values,strict=True))]
            check(training.setdefault(key,row)==row)
        return sum(values)

    def admit(key):
        ask(key,range(6,10))
        accepted.append(key)
        valid[key]=trace[-1][2]

    admit(names[0])
    seen.add(names[0])
    for step in range(5):
        support={}
        for block in range(4):
            best=min(valid[key][block] for key in accepted)
            leaders=[key for key in accepted if valid[key][block]==best]
            check(len(leaders)==1)
            key=leaders[0]
            support[key]=support.get(key,0)+1
        source=rng.choice([key for key,n in support.items() for i in range(n)])
        order=list(range(6))
        rng.shuffle(order)
        parent=ask(source,order)
        scores=training[source]
        direction=1 if sum(scores[::2])>=sum(scores[1::2]) else -1
        head=names.index(source)
        proposal=next(names[(head+j*direction)%6] for j in range(1,6)
                      if names[(head+j*direction)%6] not in seen)
        moves.append([source,proposal])
        seen.add(proposal)
        if ask(proposal,order)<parent:
            admit(proposal)
    check(set(training)==seen==set(names))
    panel={k:training[k]+valid[k] for k in accepted}
    winner=min(accepted,key=lambda k:sum(valid[k]))
    return winner,dict(start=names[0],accepted=accepted,moves=moves,trace=trace,
                       panel=panel,external=winner)
