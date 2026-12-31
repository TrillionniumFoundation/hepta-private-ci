"""Post-scoring structural upper bounds. No query is answered or exported here."""
from collections import defaultdict
from functools import lru_cache
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import review_score as score

VIEWS=('current','last_rows','last_cells','prefix')
def view(d,t,policy):
    if policy=='prefix':return d.prompts[:t+1]
    now=d.prompts[t]
    if policy=='current':return now
    previous=None if not t else d.reference[t-1]
    if previous is not None and policy=='last_rows':
        previous=frozenset(x for x,_ in previous)
    return now,previous

def group(g,policy):
    # A dialogue contributes to the maximum only if all preceding answers are
    # correct. On this path alone a predicted previous set equals the reference.
    incompatible=0;rules=[]
    for d in g:
        h={}
        for t,a in enumerate(d.reference):
            k=view(d,t,policy)
            if k in h and h[k]!=a:
                incompatible+=1;break
            h[k]=a
        else:rules.append(h)
    n=len(rules);adj=[0]*n
    for i,a in enumerate(rules):
        for j in range(i):
            b=rules[j]
            if any(a[k]!=b[k]for k in a.keys()&b.keys()):
                adj[i]|=1<<j;adj[j]|=1<<i
    @lru_cache(None)
    def mis(mask):
        if not mask:return 0
        v=max((i for i in range(n)if mask>>i&1),key=lambda i:(mask&adj[i]).bit_count())
        if not adj[v]&mask:return mask.bit_count()
        keep=mask&~(1<<v)
        return max(mis(keep),1+mis(keep&~adj[v]))
    return mis((1<<n)-1),incompatible,sum(x.bit_count()for x in adj)//2
def diagnose(rows):
    tables=defaultdict(list)
    for d in rows:tables[d.table].append(d)
    result={}
    for policy in VIEWS:
        info=[group(g,policy)for g in tables.values()]
        result[policy]=dict(upper=sum(x[0]for x in info),intrinsic_conflicts=sum(x[1]for x in info),
            cross_episode_conflict_edges=sum(x[2]for x in info),affected_tables=sum(x[1]+x[2]>0 for x in info))
    score.need(result['current']['upper']<=result['last_rows']['upper']<=result['last_cells']['upper']
              <=result['prefix']['upper']==score.causal_exact_upper(rows),'policy order')
    return dict(scope='diagnostic only, deterministic whole-dialogue upper bounds',
                dialogues=len(rows),tables=len(tables),policies=result)
def audit_cases():
    x,y=frozenset({(0,0)}),frozenset({(0,1)})
    # Clashing commands in one episode make the static dialogue infeasible.
    a=score.Episode(b'a',1,2,('s','s'),(x,y))
    score.need(group([a],'current')==(0,1,0) and group([a],'last_cells')==(1,0,0),'intrinsic')
    # Equal previous rows but different cells distinguish only the cell view.
    b=score.Episode(b'a',1,2,('b','z'),(x,x))
    c=score.Episode(b'a',1,2,('c','z'),(y,y))
    score.need(group([b,c],'last_rows')[0]==1 and group([b,c],'last_cells')[0]==2,'column')
    # Equal previous cells, different earlier input constraints.
    d=score.Episode(b'a',1,2,('d','z'),(x,y))
    score.need(group([b,d],'last_cells')[0]==1 and group([b,d],'prefix')[0]==2,'history')
    # Each conflict edge may share the same blocking dialogue.
    f=score.Episode(b'a',1,2,('b','z'),(x,y))
    score.need(group([b,f,d],'current')==(2,0,2),'nonadditive')
if __name__=='__main__':
    audit_cases()
    train=score.read_data(sys.argv[1],'train')
    print(json.dumps(diagnose(train),sort_keys=True,separators=(',',':')))
