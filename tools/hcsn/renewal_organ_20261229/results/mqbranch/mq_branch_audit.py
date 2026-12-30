"""Standard-library verification of finite results and aggregate checks."""
from pathlib import Path
from hashlib import sha256
import sys,json
from itertools import product
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import mq_branch as b,mq_branch_patch as p,mq_branch_test as t

def local_optimization():
    # -1 encodes no requirement. None is a mandatory observed hole.
    pool=[{k:v for k,v in enumerate(q) if v!=-1} for q in product((-1,None,1),repeat=2)]
    base={0:1,1:1}
    trials=flags=0
    for rows in product(pool,repeat=3):
        solutions=[]
        for colors in t.partitions(3):
            seen={};cost=set();ok=True
            for color,row in zip(colors,rows):
                for k,v in row.items():
                    if seen.setdefault((color,k),v)!=v:ok=False
                    if v!=base[k]:cost.add((color,k))
            if ok:solutions.append((len(set(colors)),len(cost)))
        m=min(x for x,y in solutions);floor=min(y for x,y in solutions)
        cert=p.joint(base,rows);p.verify_joint(base,rows,cert)
        b.check(cert['branch_floor']<=m and cert['entry_floor']<=floor,'independent lower')
        b.check((cert['branches'],cert['entries']) in solutions,'nonexistent assignment')
        if cert['jointly_optimal']:
            b.check((m,floor)==(cert['branches'],cert['entries']),'false equality')
            flags+=1
        trials+=1
    rows=[dict(x=1,a=0),dict(x=1,y=1),dict(y=1,a=1)]
    cert=p.joint({'a':0},rows)
    b.check(cert['entries']==4 and cert['entry_floor']==3 and not cert['jointly_optimal'],'forced overlap')
    b.check(not p.compact({'a':0},rows)['attainable'],'transitive closure')
    return dict(tests=trials,joint_matches=flags,shared_pair_transitivity=True)

def audit():
    tiny=dict(tiny=t.exhaustive(),checks=t.special())
    b.check(tiny==json.loads((root/'mq_branch_test.json').read_bytes()),'synthetic replay')
    x=json.loads((root/'mq_branch_shared.json').read_bytes())
    q=json.loads((root/'mq_branch_cf.json').read_bytes())
    c=x['english_changes'];j=x['shadow']['joint'];r=x['shadow']['joint_replay']
    b.check(c['parsed']+c['parse_none']==7200 and c['same']+c['different']==c['parsed'],'question count')
    b.check(sum(c[v] for v in ('same_gap','previous_gap_to_value','previous_value_to_gap',
           'two_distinct_values'))==c['different'],'transition')
    b.check(q['consistent_application']['same_trace']==2400 and r['traces']==2400+c['parsed'],'trace')
    b.check(j['entries']==r['entries']==j['entry_floor'] and j['branches']==r['colors']==j['branch_floor'],'joint certificate')
    b.check(x['partitions']['shared']['conflicting_pairs']==x['combined']['edges'],'edges')
    return dict(enumerated=tiny['tiny'],patch=local_optimization(),branches=r['colors'],
                entries=r['entries'],traces=r['traces'],raw_replay_required_to_verify_groups=True)
if __name__=='__main__':print(json.dumps(audit(),sort_keys=True,separators=(',',':')))
