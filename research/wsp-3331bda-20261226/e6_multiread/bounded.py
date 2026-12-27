"""Unknown serial dependence, with a floor on each conditional sensor atom."""
from reduced import (F,HERE,NONE,FAIL,alphabet,pairs,Counter,json,tag,digest,
                     compile_public,plan,serial,sys,CTX)
from task import channel,context,codec,present
import runpy
_main=runpy.run_path(str(HERE/"confirm.py"))
panels,hashes=_main["panels"],_main["hashes"]
from tape import exposures
from unittest.mock import patch
import native
import writer
import scipy.optimize

FLOORS=(F(),F(1,10000),F(1,1000),F(1,100),F(1,20))


def channel_floor(p):
    f=F(p['failure_probability'])
    return min(([f] if f else [])+
               [(1-f)*prob for r in p['reliability'] for row in channel(r) for prob in row])


def payoffs(p,x,y):
    result={tuple((i,e) for i,(a,e) in enumerate(r.path,1) if e!=NONE):
            r.fee-t.fee+F(r.n-t.n,100) for r,t,_ in pairs(p,x,y)}
    assert len(result)==len(exposures(p,x))
    return result


def bound(p,leaves,delta):
    """Worst expected additive gain. Return an attaining response kernel too."""
    symbols=alphabet(p)
    assert delta>=0 and len(symbols)*delta<=1
    adversary={}
    def visit(records,prefix):
        if len(records)==1:
            assert () in records
            return records[()]
        when,={key[0][0] for key in records}
        vals=[]
        for z in symbols:
            child={r[1:]:v for r,v in records.items() if r[0][1]==z}
            vals.append(visit(child,prefix+((when,z),)))
        w=[delta]*len(vals)
        w[vals.index(min(vals))]+=1-len(vals)*delta
        adversary[prefix]=dict(zip(symbols,w,strict=True))
        return sum(x*y for x,y in zip(w,vals,strict=True))
    result=visit(leaves,())
    mass=F(0)
    score=F(0)
    for seq,v in leaves.items():
        weight=F(1)
        for j,(when,z) in enumerate(seq):
            row=adversary[seq[:j]]
            assert min(row.values())>=delta and sum(row.values())==1
            weight*=row[z]
        mass+=weight
        score+=weight*v
    assert mass==1 and score==result
    return result,adversary


def block(*args,**kwargs):
    raise AssertionError('evaluation and gradient routines disabled')


def inspect(p,i,counts,tagging):
    arms,records=plan(p)
    assert arms['one']!=arms['reduced']
    assert len(records)==1
    job=compile_public(p)
    actor=job.activate(p,block)
    actual=present(p,actor)
    expected=arms[job.fallback][0][1]
    assert exposures(p,actual)==exposures(p,expected)
    assert job.receipt==tag(serial(arms[job.fallback]))
    counts[job.fallback]+=1
    original=arms['one'][0][1]
    leaves=payoffs(p,original,arms['reduced'][0][1])
    tagging.append([i,job.fallback,job.receipt,job.choices[0][1].archive])
    result=[bound(p,leaves,d)[0] for d in FLOORS]
    assert sorted(result)==result and result[0]==min(leaves.values()) and result[1]>0
    return result,job.fallback


def analyze(report,panel):
    n=len(panel)
    ids=report['improvements']
    counts=Counter()
    fingerprints=[]
    results=[inspect(panel[i],i,counts,fingerprints) for i in ids]
    assert counts['reduced']==report['counts']['direct_new']
    official=[channel_floor(p) for p in panel]
    decimal=10**14
    rows=[]
    for d,sub in enumerate(FLOORS):
        def floor(a):
            return (sum(a,F(0))*decimal//n)/decimal
        rule=floor(row[d] for row,key in results)
        actual=None
        if report['counts']['direct_e6']==0:
            actual=floor(row[d] for row,key in results if key=='reduced')
        rows.append(dict(delta=str(sub),rule=rule,direct=actual,
                         public_satisfies=sum(x>=sub for x in official),
                         strict=sum(row[d]>0 for row,key in results)))
    return dict(n=n,changed=len(ids),minimum_public=float(min(official)),counts=dict(counts),
                rows=rows,seal=tag(fingerprints))


def main():
    report=json.loads((HERE/'results.json').read_bytes())
    assert report['pins']==hashes()
    decode=codec.decode
    def checked(raw):
        x=decode(raw)
        if 'nominal_raw' in x:
            raise AssertionError('held-out law')
        return x
    results={}
    groups=panels()
    with (patch.object(CTX,'Oracle',block),patch.object(codec,'decode',checked),
          patch.object(context,'load_independent',block),patch.object(native,'minimize',block),
          patch.object(writer,'minimize',block),patch.object(scipy.optimize,'minimize',block)):
        for name,panel in groups.items():
            results[name]=analyze(report['panels'][name],panel)
            print(name,results[name]['counts'],file=sys.stderr,flush=True)
    return dict(panels=results,pins={x:digest(HERE/x) for x in ('results.json','bounded.py','ADDENDUM.md')})


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True,allow_nan=False))
