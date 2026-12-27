"""Development-only readout grouping search. Save the selected delta words."""
from search import *
from partition import groups as qparts, initial as qinitial
from compact import pack as qpack
from exclusion import limits,dyadic

def check_gap(task,actor):
    x=np.column_stack((actor.network['w2'],actor.network['b2']))
    words,k=dyadic(x)
    low=F(1)
    for label,valid,H,q,z in task.states:
        a,d=dyadic(H)
        raw=[F(v,d*k) for v in words@a]
        logit=raw[-1]
        l,h=limits(abs(logit))
        pos=(l,h) if logit>=0 else (-h,-l)
        bounds=[(v,v) for v in [F(0)]+raw[:3]]+[(-pos[1],-pos[0]),pos]
        gap=bounds[label][0]-max(bounds[i][1] for i in valid if i!=label)
        low=min(low,gap)
    return low

def certificate(tasks,sets,X):
    out=[]
    assert sorted(j for g in sets for j in g)==list(range(len(tasks)))
    for g,row in zip(sets,X,strict=True):
        delta=np.zeros(196)
        delta[:len(row)]=row
        mat=delta.reshape(4,49)
        actor,receipt=reload_actor(mat)
        exact=F(10)
        fp=10.
        for j in g:
            t=tasks[j]
            measured=physical(t.p,actor,t.tree)
            assert measured is not None,(j,t.key)
            exact=min(exact,check_gap(t,actor))
            fp=min(fp,measured)
        assert exact>=F(GAP) and fp>=GAP
        out.append(dict(ids=g,n=len(g),archive=receipt,
               delta=np.asarray(mat,dtype='<f8').tobytes().hex(),fp=fp,exact=str(exact)))
    return out

def assemble(tasks,X):
    x=[]
    sets=[]
    for z in X:
        row=np.frombuffer(bytes.fromhex(z['delta']),dtype='<f8')
        x.append(row)
        sets.append(z['ids'])
    return certificate(tasks,sets,x)

def run(tasks,k,steps):
    if k==6:
        A=qparts(tasks)
        bad,ids=qinitial(tasks,A)
        assert not bad
        sets,X,missed=qpack(A,ids,k)
        assert not missed
        return certificate(tasks,sets,X)
    B=[system4(t) for t in tasks]
    z=discover(B,k,steps)
    if z is not None:
        sets,X,it=z
        return certificate(tasks,sets,X)

if __name__=='__main__':
    tasks,kept=data()
    mode=sys.argv[1]
    for k,steps in [(6,1),(5,60),(4,270)]:
        now=clock()
        name='readouts_'+str(k)+'.json'
        if mode=='verify':
            if not (HERE/name).exists():
                continue
            result=assemble(tasks,read(name))
        else:
            result=run(tasks,k,steps)
        print('end',k,result is not None,(clock()-now)/1e9,flush=True)
        if result:
            print([item['n'] for item in result])
            print(record(name,result,mode),flush=True)
