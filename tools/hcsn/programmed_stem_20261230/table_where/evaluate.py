"""WikiSQL proposal metrics on the already-seen test partition. No execution."""
from collections import Counter
from decimal import Decimal,InvalidOperation
from hashlib import sha256
import json,sys
from pathlib import Path
import numpy as np
from where import HERE,ENGINE,Reader,Visible,normalize,terms
sys.path.insert(0,str(ENGINE/'table_cell'))
from wikisql import members,PIN,need

BASE=ENGINE/'table_cell'
SOURCE=ENGINE.parent/'data/wikisql_cffb42.tar.bz2'
MODES=('hia48',)


def lit(x,real):
    t=normalize(x).casefold().strip()
    if real:
        try:
            n=Decimal(t.replace(',',''))
            if n.is_finite() and -40<=n.adjusted()<=40:
                return format(n.normalize(),'f')
        except InvalidOperation:
            pass
    return t


def normalized(row,types):
    a,s,conditions=row
    return a,s,tuple(sorted((int(j),int(o),lit(v,types[j]=='real')) for j,o,v in conditions))


def grade(pred,y,types,prior,ambiguity):
    matched=0
    total=0
    exact=[]
    wheres=[]
    details=Counter()
    counts=[[0,0,0] for _ in range(5)]
    byop=[[0,0] for _ in range(3)]
    sizes=[[0]*5 for _ in range(5)]
    for p,g,t,r,multi in zip(pred,y,types,prior,ambiguity,strict=True):
        a,s,c=normalized(p,t)
        aa,ss,cc=normalized(g,t)
        ok=c==cc
        exact.append(a==aa and s==ss and ok)
        wheres.append(ok)
        details['agg']+=a==aa
        details['selected']+=s==ss
        details['pair']+=a==aa and s==ss
        details['original_pair_plus_filters']+=a==aa and r==ss and ok
        details['condition_count']+=len(c)==len(cc)
        details['condition_columns']+=[j for j,o,v in c]==[j for j,o,v in cc]
        details['columns_ops']+=[(j,o) for j,o,v in c]==[(j,o) for j,o,v in cc]
        details['values']+=sorted(v for j,o,v in c)==sorted(v for j,o,v in cc)
        strict=lambda row: sorted((j,o,str(v).lower()) for j,o,v in row[2])
        details['strict_lower_where']+=strict(p)==strict(g)
        details['strict_lower_full']+=a==aa and s==ss and strict(p)==strict(g)
        details['ambiguous_n']+=multi
        details['ambiguous_where']+=multi and ok
        details['ambiguous_full']+=multi and exact[-1]
        details['ordered_where']+=tuple((j,o,lit(v,t[j]=='real')) for j,o,v in p[2])==tuple(
                                   (j,o,lit(v,t[j]=='real')) for j,o,v in g[2])
        details['pair_recovered']+=(s==ss and r!=ss and a==aa)
        details['pair_lost']+=(r==ss and s!=ss and a==aa)
        k=len(cc)
        sizes[k][len(c)]+=1
        counts[k][0]+=1
        counts[k][1]+=ok
        counts[k][2]+=exact[-1]
        total+=len(c)
        matched+=len(set(cc)&set(c))
        for j,o,v in cc:
            byop[o][0]+=1
            byop[o][1]+=(j,o,v) in c
    targets=sum(len(x[2]) for x in y)
    report=dict(n=len(y),condition_exact=sum(wheres),full=sum(exact),**details,
        counts_by_gold=counts,condition_by_op=byop,size_matrix=sizes,
        triples=dict(predicted=total,target=targets,matched=matched,f1=round(2*matched/(total+targets),8)))
    return report,np.array([wheres,exact],bool)


def evaluation():
    raw=members(SOURCE)
    tests=raw['data/test.jsonl'].splitlines()
    headers={}
    for item in raw['data/test.tables.jsonl'].splitlines():
        t=json.loads(item)
        headers[t['id']]=(t['header'],t['types'])
    del t
    def prompt(row):
        obj=json.loads(row)
        return obj['question'],obj['table_id']
    items=list(map(prompt,tests))
    reader=Reader()
    pair=[reader.base.propose(q,*headers[t]) for q,t in items]
    upstream=sha256(np.array(pair,dtype='<i4').tobytes()).hexdigest()
    need(upstream==json.loads((BASE/'TEST.json').read_bytes())['results']['hia48']['digest'])
    output={}
    commits={}
    def execute(tag,mode,indices):
        z=[reader.extract(q,*headers[t],*p,None if indices is None else indices[t],mode)
           for (q,t),p in zip(items,pair,strict=True)]
        output[tag]=z
        commits[tag]=sha256(json.dumps(z,separators=(',',':')).encode()).hexdigest()
    # Complete and commit the header-only path before constructing any visible-cell index.
    for mode in MODES:
        execute('headers_'+mode,mode,None)
    aligned={}
    for item in raw['data/test.tables.jsonl'].splitlines():
        t=json.loads(item)
        aligned[t['id']]=Visible(*headers[t['id']],t['rows'])
    for mode in MODES:
        execute('visible_'+mode,mode,aligned)
    print(json.dumps(commits,sort_keys=True),file=sys.stderr,flush=True)
    def target(row):
        label=json.loads(row)['sql']
        return label['agg'],label['sel'],label['conds']
    y=list(map(target,tests))
    types=[headers[t][1] for q,t in items]
    ambiguity=[any(len(aligned[t].keys.get(terms(v),{}))>1 for c,o,v in g[2])
               for (q,t),g in zip(items,y)]
    results={}
    mask={}
    for key,pred in output.items():
        results[key],mask[key]=grade(pred,y,types,[s for a,s in pair],ambiguity)
    changes={}
    for a,b in [('headers_hia48','visible_hia48')]+[(z+'_'+m,z+'_hia48') for m in MODES[1:] for z in ('headers','visible')]:
        changes[a+'_to_'+b]=dict(gain=(mask[b]&~mask[a]).sum(axis=1).tolist(),
                                  loss=(mask[a]&~mask[b]).sum(axis=1).tolist())
    return dict(schema='hepta.table_where.test.v1',authority='DENY_ALL',external_actions=0,
           query_execution=False,development=True,source_sha256=PIN,n=len(items),
           source={name:sha256((HERE/name).read_bytes()).hexdigest()
                   for name in ('where.py','evaluate.py','WEIGHTS.json')},
           table_cell_digest=upstream,base_calls=reader.base.calls,alignment_calls=reader.calls,
           curves=reader.kernels,commitments=commits,changes=changes,metrics=results)


if __name__=='__main__':
    need(len(sys.argv)==1)
    print(json.dumps(evaluation(),sort_keys=True,indent=1))
