"""Second count, causal counterexamples, and break-even cost intervals for q25/main."""
import hashlib,sys,json
from pathlib import Path
from fractions import Fraction
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import visible_select as v
def refcheck(episode):
    stamp=episode[0][0]
    v.need(all(x[0]==stamp for x in episode))
def synthetic():
    table=[['word','number'],['alpha','01'],['beta','02']]
    q=['all names','which of these']
    a={k:[[[0,0],[1,0]],[[0,1]]]for k in v.ARMS}
    b={k:[[[1,0],[0,0],[0,0]],[]]for k in v.ARMS}
    x=list(v.iterate(table,q,a));y=list(v.iterate(table,q[:1]+['anything'],b))
    v.need(x[0]==y[0] and x[1]!=y[1])
    c={('main',25):(-999,b'')}
    v.need(list(v.actions(y,c))[1]['q25/main']==frozenset())
    same={k:[[[0,0]],[[0,1]]]for k in v.ARMS}
    same['g3'][1]=[[1,1]]
    z=list(v.iterate(table,q,same));v.need(not z[1][2]['six']and z[0][2]['six'])
    v.need(bool(z[0][1]['g6']))
    changes={k:[[[0,0]],[[0,1]]]for k in v.ARMS}
    changes['columns'][1]=[[0,0]]
    w=list(v.iterate(table,q,changes))
    v.need(not w[1][2]['row_col_sets']and w[1][2]['row_agree'])
    v.need(not w[1][2]['column_agree']and w[1][2]['six'])
    return True
def make(A,B):
    def value(a):
        return (a[3]['main'],a[4])
    train=[value(item)for _,e in A for item in e if item[1]['g6']]
    t=sorted(train)[-(sum(len(record)for _,record in A)//4)]
    v.need(t[0]==19)
    plans=[]
    for u,ep in B:
        refcheck(ep)
        keep=[]
        for a in ep:
            above=value(a)[0]>t[0]or value(a)[0]==t[0]and value(a)[1]>=t[1]
            keep.append((set(a[1]['g6']),bool(a[1]['g6']and above)))
        plans.append((u,keep))
    return plans
def intervals(chosen,others):
    h,e=chosen['correct'],chosen['errors']
    out={}
    for k,(correct,errors)in others.items():
        delta=h-correct;cost=e-errors
        out[k]=dict(gain_advantage=delta,mistake_delta=cost,
            prefer_main_when='all'if not cost and delta>0 else 'none'if not cost else
                'cost_below'if cost>0 else 'cost_above',
            threshold=str(Fraction(delta,cost))if cost else None,
            other_strictly_dominates_every_nonnegative_price=delta<0 and cost>=0)
    return out
def run(inp,panel,key,summary):
    syn=synthetic()
    plans=make(*v.prepare(inp,panel))
    truth=v.corpus(key,'ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28')
    results=json.loads(Path(summary).read_bytes())['B']['actual']
    c=Counter();d=Counter()
    for u,a in plans:
        exact=[];keep=[]
        for (z,applied),x in zip(a,truth[u]):
            correct=bool(z) and set(map(tuple,x))==z
            exact.append(correct);keep.append(applied)
            c['correct'if applied and correct else 'errors'if applied else 'g6_correct_refused' if correct else 'declined_wrong']+=1
        if all(keep):
            d['all_accepted']+=1
            d['first_wrong']+=not exact[0]
            d['any_later_wrong']+=not all(exact[1:])
            d['complete']+=all(exact)
        elif all(exact):
            d['any_old_dialog_right_withheld']+=1
            d['all_old_dialog_right_withheld']+=not any(keep)
            d['withheld_only_after_first']+=keep[0]
    r=results['q25/main']
    v.need(sum(c.values())==r['n']and d['complete']==r['full_hit'])
    v.need(all(c[k]==r[k]for k in ['correct','errors','g6_correct_refused']))
    alt={k:(results[k]['correct'],results[k]['errors'])for k in
        ['direct/g6','q25/single','q25/chain','q25/minus_shape','q10/main','q50/main']}
    alt['decline_all']=(0,0)
    return dict(controlled_prefix_tests=syn,outcomes=dict(c),whole_impact=dict(d),cost=intervals(r,alt))
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
