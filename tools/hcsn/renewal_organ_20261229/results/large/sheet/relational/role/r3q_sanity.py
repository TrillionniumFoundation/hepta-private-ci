"""Fully synthetic symmetry, fail-closed ambiguity and finite action checks."""
from itertools import permutations,product
from r3q_schema import column_info,organize,schema,back
from r2q_symmetry import permute,map_query
from r3q_policy import pinned,registry
from r3q_facets import transact,candidates,address,EXTRA
from r3q_measure import CONCEPT
from r2q_vote import VoteVM,CLASSES
from r2q_ceiling import boundary
from sheet_split import check,canonical,write
from collections import Counter
def smoke(a):
    t=dict(header=['Unit','Count','Count','Class'],types=['text','real','real','text'],
           rows=[['A',1,1,'m'],['a',2,3,'n'],['B',4,2,'p'],['b',3,1,'r']])
    question='How many units are in class m?'
    info=column_info(t);reg=registry(info)
    check(reg is not None,'unique signatures')
    n=0
    for mode in (0,1):
        route=lambda v,i:pinned(i,reg)if mode else organize(v,i,question)
        order,bad=route(t,info)
        before=schema(t,order)
        query=[0,0,[[1,0,'m'],[2,2,1]]]
        for cols in permutations(range(4)):
            moved=permute(t,cols)
            for rows in permutations(range(4)):
                view=dict(moved,rows=[moved['rows'][i]for i in rows])
                rank,reject=route(view,column_info(view))
                check(schema(view,rank)==before,'lexical orbit')
                check(map_query(back(query,rank,reject),cols)==back(query,order,bad),'query orbit')
                n+=1
    same=dict(t,rows=[[u,j,j,c]for u,j,k,c in t['rows']])
    info=column_info(same)
    check(registry(info)is None and info[1]=={1,2},'collision')
    check(back([1,4,[]],range(4),info[1])is None,'target')
    check(back([0,0,[[2,0,1]]],range(4),info[1])is None,'predicate')
    check(back([0,0,[[3,0,'r']]],range(4),info[1])is not None,'unrelated')
    try:pinned(column_info(dict(t,header=['X','Y','Z','Q'])),reg)
    except ValueError:pass
    else:raise ValueError('drift')
    vm=VoteVM(a.deps)
    top=address(CLASSES,CONCEPT+EXTRA)
    check(vm('address',top,4)==top*6+4 and vm('vote',0,96)==96,'wide address')
    trials=0
    for s in product(range(4),repeat=4):
        c={i:Counter(pre=x&1,post=x>>1,n=3)for i,x in enumerate(s)}
        d={i:Counter(pre=x>>1,post=x&1,n=3)for i,x in enumerate(s)}
        edits,rec=transact(c,d)
        curve,_=boundary([[(0,0),(v['post'],v['pre'])]for v in c.values()])
        allowed=[keys for m in range(1<<4)if all(not c[k]['pre']for k in (i for i in c if m>>i&1))
                 for keys in [[i for i in c if m>>i&1]]]
        bound=max(sum(c[i]['post']for i in z)for z in allowed)
        check(bound==sum(c[i]['post']for i in edits['transfer'])==curve.count(0)-1,'frontier')
        trials+=1
    out=dict(permutations=n,dp_instances=trials,duplicate_rejections=2,unrelated_pass=1,drift_rejection=1,
             largest_address=top*6+4,native=vm.details())
    print(write(a.dest/'r3q_sanity.json',out),out)
