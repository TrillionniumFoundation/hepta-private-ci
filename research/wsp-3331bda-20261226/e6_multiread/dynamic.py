"""Independent exhaustive DP over suffix truth tables. Never calls the optimizer."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'e6_schedule'))
from task import CTX,F,FAIL,NONE,np,Counter


def tables(p,t):
    """Order assignment columns lexicographically. One entry per full response tape."""
    alphabet=(-1,0,1) if p['failure_probability'] else (0,1)
    n=len(alphabet)
    output=np.full((4,)+(n,)*6,np.nan)
    for trace in t:
        slots=[slice(None)]*6
        count=0
        values=[]
        for k,(a,e) in enumerate(trace.path):
            count+=(a==2)
            if e!=NONE:
                values.append(e)
                if e in alphabet:
                    slots[k]=alphabet.index(e)
        if any(v not in alphabet for v in values):
            continue
        assert trace.q in (0,1) and trace.fee<2
        for i,val in enumerate((trace.q,trace.fee,len(trace.path)+1,count)):
            view=(i,*slots)
            assert np.isnan(output[view]).all()
            output[view]=float(val)
    assert np.isfinite(output).all()
    return output.reshape(4,-1)


def oracle(p,labels,c):
    """Coordinatewise infimum, without assuming joint attainability or a read order."""
    alphabet=(-1,0,1) if p['failure_probability'] else (0,1)
    n=len(alphabet)
    def visit(s,y):
        c['dp_calls']+=1
        j=s['tick']
        assert y.shape==(n**(6-j),)
        if np.all(y==y[0]):
            c['constant']+=1
            return np.tile([[s['charges']],[j+1],[3-s['budget']]],(1,len(y)))
        assert j<6
        block=y.reshape(n,-1)
        dependent=not np.all(block==block[:1])
        best=None
        feasible=0
        legal=CTX.legal(p,s)
        for a in (1,2,3):
            if not legal[a]:
                continue
            due=CTX.due_request(p,s,a)
            if due is None:
                if dependent:
                    c['lost_tick']+=1
                    continue
                child=visit(CTX.successor(p,s,a),block[0])
                if child is None:
                    continue
                val=np.tile(child,(1,n))
            else:
                assert due==j+1
                kids=[]
                for y0,z in zip(block,alphabet,strict=True):
                    evidence={'observation_tick':due}
                    if z==-1:
                        evidence['failure']=True
                    else:
                        evidence['observation']=z
                    kid=visit(CTX.successor(p,s,a,evidence),y0)
                    if kid is None:
                        break
                    kids.append(kid)
                if len(kids)<n:
                    continue
                val=np.hstack(kids)
            feasible+=1
            best=val if best is None else np.minimum(best,val)
        c['feasible_actions']+=feasible
        c['infeasible']+=int(feasible==0)
        return best
    return visit(CTX.initial(p),labels)


def audit(p,t,proposal,c):
    before=tables(p,t)
    after=tables(p,proposal)
    assert np.array_equal(before[0],after[0]) and np.all(after[1:]<=before[1:])
    c['full_tables']+=len(before[0])
    c['positive_tables']+=int(np.sum((before[1]-after[1]>=2**-32)|(before[2]>after[2])))
    minval=oracle(p,before[0],c)
    assert minval is not None and np.array_equal(after[1:],minval)
    bits=before[0].reshape((3 if p['failure_probability'] else 2,)*6)
    size=sum(not np.all(np.diff(bits,axis=i)==0) for i in range(6))
    return size,int(minval[2].max())
