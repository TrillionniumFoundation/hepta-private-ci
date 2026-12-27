"""Identical static readout constraints at the two development boundaries."""
from front import np,CTX,F
from task import next_state,Trace
from sparse import Graph,HEAD
from guard import verify
from copy import copy

def adapt(p,t):
    tree=[]
    for r in t:
        state=CTX.initial(p)
        for a,e in r.path:
            state=next_state(p,state,a,e)
        tree.append(Trace(r.path,r.q,F(state['charges'])))
    return tuple(tree)

def join(graphs):
    joint=copy(graphs[0])
    joint.x=np.concatenate([g.x for g in graphs])
    joint.at=np.concatenate([g.at+sum(len(h.x) for h in graphs[:n])
                           for n,g in enumerate(graphs)])
    joint.X=joint.x[joint.at]
    joint.diff=np.concatenate([g.diff for g in graphs])
    joint.weight=np.concatenate([g.weight for g in graphs])
    joint.calls=0
    return joint

def combine(p,t,mode,anchors):
    labels=[(q,adapt(q,t)) for q in [p]+anchors]
    graph=join([Graph(q,u) for q,u in labels])
    d,note=graph.local(False) if mode=='edit' else graph.train(HEAD)
    if d is None:
        return None,note
    checks=[verify(q,u,d) for q,u in labels]
    note['checks']=[ok for ok,why in checks]
    return (d if all(note['checks']) else None),note

if __name__=='__main__':
    from transfer import source,challenge,challenge2
    bank,w=source()
    anchor=dict(challenge())['92-0']
    q=dict(challenge2())
    for mode,items in bank.items():
        for t,_,_,_,_ in items:
            d,note=combine(anchor,t,mode,[q['244'],q['252']])
            print(mode,len(t),note,None if d is None else [verify(p,adapt(p,t),d)[0] for p in q.values()],flush=True)
