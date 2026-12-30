"""Only run after publishing both prediction digests. Reopen the original, match channels and score."""
from pathlib import Path
import json,sys,hashlib
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'fact_scope'),str(D.parent/'fact_path')]
from acquire import validation,F,detached
from data import NAME,checked,inputs
from transfer import EXT,parse
from score import gold,normalize
from native import sha,pack
def compare(d,b):
    return dict(gained=sum(a==1 and x!=1 for a,x in zip(d,b,strict=True)),
        lost=sum(a!=1 and x==1 for a,x in zip(d,b,strict=True)),
        extra_wrong=sum(a==-1 and x!=-1 for a,x in zip(d,b,strict=True)),
        removed_wrong=sum(a!=-1 and x==-1 for a,x in zip(d,b,strict=True)))
def grade(rows,a,flags,indices):
    keys=['prior','merged','field','flat',*flags]
    assert len(keys)==len(set(keys))
    decisions={name:[] for name in keys}
    score={name:Counter(correct=0,wrong=0,silent=0,any=0,all=0,canonical=0,old_only=0) for name in keys}
    for i in indices:
        row=rows[i]
        g=gold(row)
        assert g
        previous=gold(row,'')
        for k in keys:
            verdicts=[]
            z=score[k]
            for j in range(3*i,3*i+3):
                label=a[j]['bound'] if k in flags else a[j][k]
                if k in flags:
                    assert flags[k][j] in (0,1) and (label or not flags[k][j])
                    if not flags[k][j]:label=None
                v=0 if not label else 1 if normalize(label) in g else -1
                z[{0:'silent',1:'correct',-1:'wrong'}[v]]+=1
                if label:
                    z['canonical']+=int(normalize(label)==normalize(row['new_answer']))
                    z['old_only']+=int(normalize(label) in previous-g)
                decisions[k].append(v)
                verdicts.append(v)
            z.update(any=int(1 in verdicts),all=int(verdicts==[1,1,1]))
    for z in score.values():
        z['utility']=z['correct']-4*z['wrong']
        assert z['correct']+z['wrong']+z['silent']==3*len(indices)
    pair={k:compare(decisions['confirmed'],d) for k,d in decisions.items()}
    return dict(arms=score,pairs=pair),decisions
def run(raw,src,old,ext):
    b=(raw/F).read_bytes()
    rows=validation(b)
    requests,queries=detached(rows)
    for k in ['PROPOSALS','DECISIONS']:
        assert (src/(k+'.json')).read_bytes()==(D/(k+'.json')).read_bytes()
    info=(D/'PROPOSALS.json').read_bytes()
    metadata=json.loads(info)
    heads=json.loads((D/'DECISIONS.json').read_bytes())
    assert heads['upstream']==sha(info)
    assert sha(pack(queries))==metadata['questions'] and sha(pack(requests))==metadata['requests']
    seen=checked((old/NAME).read_bytes())+parse((ext/EXT).read_bytes())
    prior_writes,qold=inputs(seen)
    oldq={normalize(q) for q in qold}
    prev=set(prior_writes)
    fresh=[]; unique=set(); overlap=0
    for i,r in enumerate(rows):
        q={normalize(s) for s in r['questions']}
        if oldq&q:overlap+=1
        elif not unique&q:
            fresh.append(i)
            unique|=q
    facts=set(e for g in requests for e in g)
    out=dict(source=sha(b),questions=len(queries),facts=len(facts),shared_facts=len(prev&facts),
        removal=dict(previous_overlap=overlap,duplicate=len(rows)-overlap-len(fresh),
        kept=len(fresh),indices=sha(pack(fresh))))
    for label,indices in [('all',list(range(len(rows)))),('disjoint',fresh)]:
        result={}
        decisions={}
        for tag,manifest in metadata['parts'].items():
            a=(src/(tag+'_answers.json')).read_bytes()
            flags=(src/(tag+'_action.json')).read_bytes()
            assert sha(a)==manifest['answers'] and sha(flags)==heads['stream'][tag]['outputs']
            f=json.loads(flags)
            assert len(json.loads(a))==len(queries) and all(len(t)==len(queries) for t in f.values())
            result[tag],decisions[tag]=grade(rows,json.loads(a),f,indices)
        z=result['wide']['arms']
        main=z['confirmed']
        eff=main['utility']
        extra=compare(decisions['wide']['confirmed'],decisions['basic']['confirmed'])
        result['vs_basic']=extra
        result['checks']=dict(value=eff>0,prior=eff>z['prior']['utility'] and main['correct']>z['prior']['correct'],
           extra=eff>result['basic']['arms']['confirmed']['utility'] and main['correct']>result['basic']['arms']['confirmed']['correct'],
           keep=main['correct']*10>=9*z['agree']['correct'] and z['agree']['correct']>0,
           adaptation=eff>z['either']['utility'] and result['wide']['pairs']['either']['lost']==0,
           clock=eff>z['flat']['utility'] and main['correct']>=z['flat']['correct'],
           minimum=main['correct']*10>=len(indices)*3 and len(indices)>0)
        out[label]=result
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*[Path(s).resolve() for s in sys.argv[1:]])
