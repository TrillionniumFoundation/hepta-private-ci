from pathlib import Path
import sys,json
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_input import *
from film_proto_bias import *


def test(book,utter,rules,dictionary,evidence):
    sub,tmp,y,dom,g=load(book,utter,rules,dictionary)
    result={}
    for v in VIEWS:
        cand,ctx=bind(evidence,v)
        F,order,entities=reduce(cand,ctx,dom,y)
        row=np.arange(len(sub))
        have=np.array([[bool(respond(g,x,p)) for x,p in zip(xs,y)] for xs in entities])
        for split,groups in [('template',grouped(tmp)),('entity',grouped(sub))]:
            count=defaultdict(Counter)
            for k in range(5):
                fit=row[groups!=k];held=row[groups==k]
                ix=np.ix_(fit,fit);it=np.ix_(held,fit)
                A=F[ix];rank=order[ix]
                desired=training(A,rank,sub[fit],tmp[fit],y[fit],entities[ix])
                old=fit[decide(F[it],order[it])]
                def score(j):return (entities[held,j]==sub[held])&(y[j]==y[held])
                initial=score(old)
                count['old']['ok']+=int(initial.sum())
                for mode in ('free','base','loo','strong'):
                    memory=screens(A,rank,tmp[fit],mode)
                    for name,want in desired.items():
                        b=protect(memory,want) if mode!='free' else want
                        new=fit[decide(F[it],order[it],b)]
                        ok=score(new)
                        c=count[name+'_'+mode]
                        c['ok']+=int(ok.sum())
                        c['gained']+=int((ok&~initial).sum())
                        c['lost']+=int((~ok&initial).sum())
                can=np.where(have[it],F[it],INF)
                slot=np.where((can.min(axis=1)<INF)[:,None],can,F[it])
                better=score(fit[decide(slot,order[it])])
                check(np.all(better|~initial),'nonempty')
                count['graph']['ok']+=int(better.sum())
            result[v+'_'+split]=count
    return result

if __name__=='__main__':
    print(json.dumps(test(*sys.argv[1:]),sort_keys=True,indent=2))
