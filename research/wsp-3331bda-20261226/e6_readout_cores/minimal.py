"""Four-way conflicts with all strict subassignments witnessed on the actual network."""
from access import *
from accumulate import prove_bundle

EDGES=((40,62,145,184),(62,90,129,138),(62,129,138,276),(54,62,129,138),(35,40,147,184))

def witness(tasks,mode):
    raw=get('minimal.json') if mode=='verify' else None
    out=[]
    for j,ids in enumerate(EDGES):
        obj=prove_bundle([tasks[i] for i in ids],raw[j]['trace'] if raw else None)
        assert obj is not None
        row=dict(ids=list(ids),**obj)
        print('cut',ids,len(row['trace']),float(F(row['negative'])),flush=True)
        out.append(row)
    return out

def subproof(tasks,mode):
    raw=get('deletions.json') if mode=='verify' else None
    ids=EDGES[0]
    pieces=[]
    for j in range(4):
        sub=[tasks[i] for i in ids if i!=ids[j]]
        if raw:
            proof=assemble(sub,[raw[j]])[0]
        else:
            B=[system4(t) for t in sub]
            q,r=solve4(concat(B,[0,1,2]))
            assert q is not None
            proof=certificate(sub,[[0,1,2]],[q])[0]
        pieces.append(proof)
    return pieces
if __name__=='__main__':
    tasks,_=data()
    mode=sys.argv[1]
    save('minimal.json',witness(tasks,mode),mode)
    save('deletions.json',subproof(tasks,mode),mode)
