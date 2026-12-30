"""Synthetic checks of policy noncomparability, history order and unseen context."""
from edit import seed,SEEDS,decode,sensor,relation_graph,direct_graph,violations,json,WIN
from extended import old_pair_risk,overlap

def inspect(inputs,old,addition):
    forms=[sensor(tuple(row.split())) for row in inputs]
    assert all(f is not None for f in forms)
    proposed=old|{(r,addition):51646 for r in (0,1)}
    a,b=([decode(f,w) for f in forms] for w in (old,proposed))
    assert a==[decode(f,old,control=True) for f in forms]
    assert b==[decode(f,proposed,control=True) for f in forms]
    oldg,newg=(relation_graph(forms,v) for v in (a,b))
    assert oldg==direct_graph(forms,a) and newg==direct_graph(forms,b)
    slot=sum(u is not None and u!=v for u,v in zip(a,b,strict=True))
    rows=violations(oldg,newg)
    pairs=old_pair_risk(oldg,newg,{s for r,s in old})
    return proposed,b,dict(slot=slot,full_rows=rows,old_to_old=pairs,
                            extends_previous=overlap(addition,old))

def test():
    for a in range(8):
        for b in range(8):
            direct=(a.bit_length(),b.bit_length()) if a and b else None
            assert WIN[a][b]==direct
    base=seed()
    # A new intermediate node can bridge old endpoints at a previously empty row.
    left=inspect(['from boston to denver','from boston to oslo',
                  'from oslo to washington'],base,'oslo')[2]
    right=inspect(['from boston to denver','from denver to washington',
                   'from denver to oslo'],base,'oslo')[2]
    assert [left[k] for k in ['slot','full_rows','old_to_old']]==[0,0,1]
    assert [right[k] for k in ['slot','full_rows','old_to_old']]==[0,1,0]
    # Both signatures pass on the finite cache, yet a new sentence's answer changes.
    finite=inspect(['from boston to denver'],base,'boston city')[2]
    fresh=inspect(['from boston city to denver'],base,'boston city')[2]
    assert finite['slot']==finite['full_rows']==finite['old_to_old']==0
    assert fresh['slot']==1 and fresh['extends_previous']
    # Hypothetical eligible proposals. The old-answer check makes order matter.
    orderings=[]
    for order in [('san','san jose'),('san jose','san')]:
        state=base
        count=0
        sample=['from san jose to denver']
        for key in order:
            new,_,record=inspect(sample,state,key)
            if record['slot']==0:
                state=new
                count+=1
        orderings.append([count,decode(sensor(tuple(sample[0].split())),state)])
    assert orderings==[[1,(1,2,4,5)],[2,(1,3,4,5)]]
    return dict(checked_gates=64,empty_row=left,growing_row=right,finite=finite,
                shifted_input=fresh,orders=orderings)
if __name__=='__main__':print(json.dumps(test(),sort_keys=True,indent=1))
