"""Read answers only after the global predictions have been sealed."""
import sys,json,hashlib,re,unicodedata
from pathlib import Path
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from data import inputs,checked,NAME
from native import pack,sha
def normalize(s):
    return ' '.join(re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',s).casefold()))
def gold(row,prefix='new_'):
    return {normalize(x) for x in [row[prefix+'answer'],*row.get(prefix+'answer_alias',[])] if x and normalize(x)}
def verdict(d,name,g):
    p=d.get(name)
    return 0 if not p else 1 if normalize(p[0]) in g else -1
def aggregate(rows,stream,arm,indices):
    out=Counter(cases=0,any=0,all=0,first=0,questions=0,correct=0,wrong=0,silent=0,old=0,
                old_only=0,canonical=0,correct_from_non_target=0)
    for i in indices:
        row=rows[i]
        g,old=gold(row),gold(row,'')
        case=stream[i]
        if not g:raise ValueError('empty reference')
        out.update(cases=1,questions=len(case))
        votes=[verdict(d,arm,g) for d in case]
        out.update(any=int(1 in votes),all=int(all(x==1 for x in votes)),first=int(votes[0]==1))
        seen={normalize(w['target_new']['str']) for w in row['requested_rewrite']}
        for d,v in zip(case,votes):
            out.update([{-1:'wrong',0:'silent',1:'correct'}[v]])
            if not v:continue
            val=normalize(d[arm][0])
            out['canonical']+=int(val==normalize(row['new_answer']))
            out['old']+=int(val in old)
            out['old_only']+=int(val in old and val not in g)
            out['correct_from_non_target']+=int(v==1 and val not in seen)
    out['utility']=out['correct']-4*out['wrong']
    return dict(out)
def score(data,output):
    raw=(data/NAME).read_bytes()
    rows=checked(raw)
    edits,questions=inputs(rows)
    seal=json.loads((output/'seal.json').read_bytes())
    trace=(output/'stream.json').read_bytes()
    assert seal['predictions']==sha(trace) and seal['inputs']==sha(pack(questions)) and seal['writes']==sha(pack(edits))
    stream=json.loads(trace)
    assert len(stream)==len(questions)
    chunks=[]
    offset=0
    groups=defaultdict(list)
    for i,row in enumerate(rows):
        n=len(row['questions'])
        assert n>=1
        chunks.append(stream[offset:offset+n])
        offset+=n
        groups[str(len(row['orig']['triples']))].append(i)
    arms=seal['mods']+['request','prior']
    total={m:aggregate(rows,chunks,m,range(len(rows))) for m in arms}
    per_hop={k:{m:aggregate(rows,chunks,m,idx) for m in ['field','prior','request','flat','position']} for k,idx in groups.items()}
    pairs={}
    for arm in arms:
        delta=Counter(gained=0,lost=0,any_gained=0,any_lost=0,different=0)
        for r,seq in zip(rows,chunks):
            g=gold(r)
            x=[verdict(t,'field',g)==1 for t in seq]
            y=[verdict(t,arm,g)==1 for t in seq]
            delta['any_gained']+=int(any(x) and not any(y))
            delta['any_lost']+=int(any(y) and not any(x))
            for a,b,t in zip(x,y,seq):
                delta['gained']+=int(a and not b)
                delta['lost']+=int(b and not a)
                delta['different']+=int((t.get('field') or [None])[0]!=(t.get(arm) or [None])[0])
        pairs[arm]=delta
    support=Counter()
    for v in stream:
        n,p=v['combined_support']
        support.update(anchors=int(n>0),paths=int(p>0),proposed=int(bool(v.get('field'))))
    dom=total['field']
    controls=['flat','fast','theta','position']
    passes=dict(knowledge=dom['any']>total['request']['any'] and dom['utility']>total['request']['utility'],
        temporal=all(dom['any']>total[k]['any'] and dom['utility']>=total[k]['utility'] for k in controls),
        value=dom['utility']>0,strict=dom['all']>=300)
    return dict(source=sha(raw),seal=sha((output/'seal.json').read_bytes()),arms=total,paired=pairs,
                hops=per_hop,support=support,aims=passes)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    print(json.dumps(score(*map(Path,sys.argv[1:])),ensure_ascii=False,sort_keys=True,indent=1))
