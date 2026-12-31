"""Adversarial diagnostics and independent blocked-node test of the certificate."""
import numpy as np
from flight_load import need
from flight_path import Graph,tuple_guard,N,G,Z
from six_states import BASE
from six_viterbi import search
from voice_ops import word
def wider(graph,best,path,val,lo,hi,w):
    out=[]
    for radius in (.001,2.):
        a=np.nextafter(lo-radius,-np.inf)
        b=np.nextafter(hi+radius,np.inf)
        words=tuple_guard(best,a,b,w)
        whole=graph.strict(path,a,b)
        v=dict(radius=radius,tuple=words,path=whole)
        if not words['ok']:
            for slot,j in enumerate(best):
                first=9*(BASE[slot]+j)
                alt=val.copy()
                # Round towards the original in order to remain INSIDE the test box.
                alt[:,first:first+9]=np.nextafter(alt[:,first:first+9]-radius,alt[:,first:first+9])
                changed,s,_=graph.best(alt)
                if changed!=best:
                    x,z=search(alt.reshape(1,len(alt),51,9),np.array([len(alt)]),w['leave'],w['gaps'])
                    need(x[0].tolist()==changed and word(s)==word(z[0]),'witness disagreement')
                    v['changed_in_box']=dict(slot=slot,alternative=changed)
                    break
        out.append(v)
    return out
def blocked(graph,path,upper,certificate):
    # Every distinct state chain avoids at least one witness node. Take the best
    # of all such independent restricted runs, forbidding even silent states.
    top=max(graph.best(upper,(i,k))[1]for i,k in enumerate(path))
    need(word(top)==word(certificate['alternative_upper']),'blocked-node cross-check')
    return len(path)
def ties():
    w=dict(leave=np.full(51,.5),gaps=np.full((2,7),.5))
    graph=Graph(w)
    out={}
    for t,kind in [(54,'same_cost_words'),(55,'same_cost_alignment')]:
        e=np.zeros((t,G))
        if t==55:
            e-=100.
            for first in BASE:e[:,9*first:9*(first+1)]=0.
        best,score,path=graph.best(e)
        x,s=search(e.reshape(1,t,51,9),np.array([t]),w['leave'],w['gaps'])
        need(x[0].tolist()==best and word(s[0])==word(score),'tie order')
        a=graph.strict(path,e,e)
        b=tuple_guard(best,e,e,w)
        n=blocked(graph,path,e,a)
        need(not a['ok']and b['ok']==(t==55),'rejection example')
        out[kind]=dict(host=best,strict=a,tuple_guard=b,blocked_checks=n)
    return out
