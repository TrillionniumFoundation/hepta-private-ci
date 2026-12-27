"""Post-seal forward-call accounting; excludes CPU cost of training and nonmodel operations."""
from shared import (sample,TEST,F,load,record,sys,tag,clock,Counter,first,target,
                  bounds,survey,try_bias,present,GAP)
from library import SETUPS
from route import Registry,physical,link
from finite import N,SAVE

def limits(counts,values):
    lower=sum(a for a,b in values)
    total=sum(counts)
    if lower<=0:
        return None
    episodes=(total*SAVE)//lower+1
    assert episodes*lower>total*SAVE
    return dict(total=total,lower=lower,episodes=episodes)

def account():
    bank=load('bank.json')
    models=Registry(bank)
    seals=load('sealed.json')
    scores=load('scores.json')
    out={}
    for name,panel in sample(TEST,N).items():
        summary=load('choices_'+name+'.json')
        assert tag(summary)==seals['choices'][name] and tag(panel)==summary['public']
        routes=summary['routes']['greedy']
        ref=summary['counts']
        nominees=bank['arms']['greedy']['offsets']
        old=[]
        new=[]
        attempts=0
        for p,code in zip(panel,routes,strict=True):
            tree=first(p)
            old.append(len(tree))
            calls=0
            selected=0
            cuts=try_bias(nominees,*survey(p,tree))
            for delta,value,cut in sorted(cuts,key=lambda z:-z[1]):
                attempts+=1
                t=target(tree,cut)
                independent=present(p,models.actors[delta])
                # physical() always runs present; only a match reaches the second sweep.
                prefixes={tr.path[:i] for tr in independent for i in range(len(tr.path)+1)}
                calls+=len(prefixes)
                if independent==t:
                    calls+=len(prefixes)
                ok=physical(p,models.actors[delta],t)
                if ok is not None and link(target(tree,()),t) is not None:
                    selected=nominees.index(delta)+1
                    break
            assert code==selected
            new.append(calls)
        assert attempts==ref['greedy_attempts']
        assert sum(old)==ref['nodes']
        z=out[name]=dict(structure=sum(old),validation=sum(new))
        for law in ('guard','learned','independent'):
            v=load('d_'+name+'_'+law+'.json')
            key=scores['domains'][name]
            assert tag(v)==(key['guards'] if law=='guard' else key['scores'][law]['series'])
            z[law]=limits([a+b for a,b in zip(old,new,strict=True)],v)
        print(name,z,flush=True)
    return out

if __name__=='__main__':
    print(record('overhead.json',account(),sys.argv[1]))
