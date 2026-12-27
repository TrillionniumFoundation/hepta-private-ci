"""Project the verified 10-bit frontier onto 9-bit permissions. Check realizability."""
from core import np,g,LAWS,WIDTH,TEST,HERE,json,digest,targets,meta,sys
from complete import prepare,replay,evaluate,construct,objectives
from subsets import load
from verify import read,contrary,witness

assert digest(HERE/'complete.json')=='fb0ccc69df723413adf6d3cdcaa04016d1ea65af339f61b059db58e8e609c15e'


def project(pool,facts,front,allowed,kind):
    maximal=[m&allowed for m in front]
    upper=sorted({m for m in maximal if not any((m&x)==m and m!=x for x in maximal)})
    todo={m for m in range(4096) if any(m&v==m for v in upper)}
    count=len(todo)
    logs=[]
    good=[]
    while todo:
        m=max(todo,key=lambda j:(j.bit_count(),pool.priority(j),j))
        proof=evaluate(pool,kind,m)
        if proof['proved']:
            witness(kind,proof,pool.population,pool.rows,facts,pool.trees,pool.labels(m))
            removed={j for j in todo if j&m==j}
            good.append(m)
        else:
            fixed=contrary(kind,proof,pool.rows,facts,pool.choices,pool.labels(m))
            removed={j for j in todo if j&fixed==m&fixed}
        assert m in removed
        todo-=removed
        logs.append(dict(mask=m,removed=len(removed),proof=proof))
        print(kind,m,proof['proved'],len(todo),file=sys.stderr,flush=True)
    return dict(projected_maxima=upper,projected_tasks=count,history=logs,front=good)


def run():
    d=read('complete')
    nine=read('resolution')['detailed']['9']
    with load() as lib:
        pool,facts,old=prepare(lib)
        allowed=0
        assert pool.choices==d['targets']
        for k,j in enumerate(pool.choices):
            row=pool.rows[j]
            checks=[nine[law]['seen_'+str(j)] for law in LAWS]
            if any(x['status']=='opposed' for x in checks):
                continue
            assert all(x['status']=='proved' and x['lower']>0 for x in checks)
            allowed|=1<<k
            for law,entry in zip(LAWS,checks,strict=True):
                i=int(row.sign>0)
                row.evidence[law,WIDTH][0,i]=-row.sign*entry['lower']
                assert row.margins(WIDTH)[LAWS.index(law)]==entry['lower']
        assert allowed==3063
        result={}
        for kind,r in d['search'].items():
            replay(pool,facts,old,r,kind)
            result[kind]=project(pool,facts,r['front'],allowed,kind)
    g.eval_init()
    values={m for k in result.values() for m in k['front']}|{allowed}
    pair,stats=objectives(pool,sorted(values))
    for record in result.values():
        record['best_pair']=max(record['front'],key=pair.__getitem__)
        record['best_bound']=max(record['front'],key=pool.priority)
    winners={result['ball'][key] for key in ('best_pair','best_bound')}
    proposals=[]
    for mask in sorted(winners):
        item=construct(pool,mask)
        for label in ('direct','gradient'):
            proof=item[label]
            if proof['proved']:
                witness('ball',proof,pool.population,pool.rows,facts,pool.trees,pool.labels(mask))
        proposals.append(item)
    return dict(**meta('COARSE.md','coarse.py','complete.json','complete.py','resolution.json',
                       'frontier.py','subsets.py','benchmark.py','construct.py','verify.py'),
                n=TEST,targets=pool.choices,allowed=allowed,summary=result,objectives=stats,
                construct=proposals)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
