"""CF 2400 prior-graph replay with frozen old English parses. Aggregates only."""
from pathlib import Path
import sys,json
from collections import Counter
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_branch as b
import mq_branch_patch as p
from mq_branch_cf import load

SEAL='6772a26da57ed22b75acdf1f8d58bee5cf8b4ce32913609958cf7c74d4323e9a'
PARSE='ac0462f0dfb0a44871668ffd345d02e580a1243f82338fbffd94ccb02c477f61'

def summary(rows):
    c=b.solve(rows,node_limit=3000)
    b.verify(rows,c)
    info=dict(n=len(rows),edges=c['edges'],single_key=len(b.graph(rows)[1]),
              clique=len(c['clique']),lower=c['lower'],upper=c['upper'],optimal=c['optimal'])
    return info,c['colors']

def from_seal(directory):
    doc=(directory/'seal.json').read_bytes()
    b.check(sha256(doc).hexdigest()==SEAL and json.loads(doc)['predictions']==PARSE,'locked')
    rows=(directory/'predictions.jsonl').read_bytes()
    b.check(sha256(rows).hexdigest()==PARSE,'predictions')
    return map(json.loads,rows.splitlines())

def perform(source,directory):
    D,T=load(source)
    E=b.union(*(t[2] for t in T))
    base={**D,**E}
    changes=Counter()
    both=[];english=[];episodes=[];changed=set()
    for i,(t,case) in enumerate(zip(T,from_seal(directory),strict=True)):
        x,rel,e=t[:3]
        read=[];world=[]
        for r in case['english']:
            task=r['parse']
            if not task:
                changes['parse_none']+=1;continue
            h,path=task
            local,access=b.walk(D,e,h,path)
            shared,_=b.walk(D,E,h,path)
            b.check(local[-1]==r['votes'][2][0],'frozen reply')
            read.append(access);world.append((h,path,local))
            changes['parsed']+=1
            if local==shared:
                changes['same']+=1;continue
            changed.add(i)
            changes['different']+=1
            if local[-1]==shared[-1]:changes['same_gap' if local[-1] is None else 'rejoin']+=1
            elif local[-1] is None:changes['previous_gap_to_value']+=1
            elif shared[-1] is None:changes['previous_value_to_gap']+=1
            else:changes['two_distinct_values']+=1
        english.append(b.union(e,*read))
        both.append(b.union(t[-1],*read))
        world.append((x,rel,t[5]))
        episodes.append(world)
    changes['cases_changed']=len(changed)
    info,colors=summary(both)
    counts={}
    for name,sel in [('shared',lambda t:0),('length',lambda t:len(t[1])),
                     ('first_relation',lambda t:t[1][0]),('relation_chain',lambda t:t[1]),
                     ('write_count',lambda t:len(t[2]))]:
        z=b.partition(both,[sel(t) for t in T])
        z.pop('first_pair')
        counts[name]=z
    compact=p.compact(base,both)
    p.verify(base,both,compact)
    cost=dict(distinct=compact['distinct'],attainable=compact['attainable'])
    def verify_paths(c):
        # Replay both unions of declared edits and minimum overrides on the common image.
        merged=b.merge_groups([t[2] for t in T],c)
        patches=p.shadows(base,both,c)
        allcase=0
        for i,case in enumerate(episodes):
            for x,rel,local in case:
                b.check(b.walk(D,merged[c[i]],x,rel)[0]==local,'projected branch')
                b.check(b.walk(base,patches[c[i]],x,rel)[0]==local,'shadow branch')
                allcase+=1
        return dict(traces=allcase,entries=sum(map(len,patches.values())),
                    tombstones=sum(v is None for row in patches.values() for v in row.values()),
                    colors=len(merged))
    cost['unrestricted']=verify_paths(colors)
    if compact['attainable']:
        c=compact['quotient']
        cost.update(quotient_cases=c['n'],quotient_lower=c['lower'],quotient_upper=c['upper'],
                    quotient_certified=c['optimal'],minimum_cost=verify_paths(compact['colors']))
    joint=p.joint(base,both,node_limit=3000)
    p.verify_joint(base,both,joint)
    cost['joint']={k:v for k,v in joint.items() if k not in ('ordinary','colors')}
    cost['joint_replay']=verify_paths(joint['colors'])
    # The following two are controlled variants of the same prior paths.
    old_plus_new=[t[k] for k in (4,7) for t in T]
    first=[b.requirements(D,dict(list(t[2].items())[:1]),t[0],t[1]) for t in T]
    return dict(pins=[SEAL,PARSE],english_changes=dict(changes),english_only=summary(english)[0],
                combined=info,partitions=counts,shadow=cost,
                separate_before_after=summary(old_plus_new)[0],first_edit_only=summary(first)[0])

if __name__=='__main__':
    print(json.dumps(perform(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
