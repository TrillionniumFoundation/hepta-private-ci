"""Public E6 fixed action trees. Calibration and test never tune the weights."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'e6_protect'
sys.path.insert(0,str(PRIOR))
import pairs as e
import run as prior
import evaluate as ev
from exact import F,Q,U,Table,Bucket,check

VALID=2012167661
TEST=2012167662
TRAIN_SIZE=384
TEST_SIZE=768
BLOCKS=16
BASE=('threshold','clean','zero')
GROUPS={tag:{method:(tag,'fault',method) for method in ('zero','soft','free','distill','adapter')}
        for tag in ('threshold','clock','drive')}
GROUPS['clean']={'zero':BASE,'threshold_soft':('threshold','clean','soft'),
                 'threshold_free':('threshold','clean','free'),
                 'threshold_distill':('threshold','clean','distill'),
                 'clock_soft':('clock','clean','soft'),'drive_soft':('drive','clean','soft'),
                 'drive_distill':('drive','clean','distill')}
ARMS=tuple(dict.fromkeys(v for g in GROUPS.values() for v in g.values()))
PRIOR_SHA='7a216d84358e6259363ba59c6fd20ebe764ae306db07b1ca461ea205a0ea1efc'

def setup():
    records,seal=prior.freeze()
    check(e.sha(seal)==PRIOR_SHA and (PRIOR/'seal.json').read_bytes()==seal,'E6 proposal pin')
    return ev.get_actors(records)

def one(p,actors,laws):
    t=ev.Plans(p,actors)
    plans={arm:tuple(sorted(t.walk(arm).items())) for arm in ARMS}
    for tag in ('threshold','clock','drive'):
        check(plans[tag,'fault','adapter']==plans[BASE],'interface recovery')
    unique=list(dict.fromkeys(plans.values()))
    rows={a:[] for a in ARMS}
    for law in laws:
        oracle=e.CTX.Oracle(p,law,e.MODEL['confusion'])
        scores={v:Bucket().put(*ev.payoff(t,oracle,v)) for v in unique}
        for arm,plan in plans.items():
            rows[arm].append(scores[plan])
    digest=e.sha(e.pack([e.sha(e.pack(plans[v])) for v in ARMS]))
    return rows,len(unique),digest

def collect(actors,seed,n,blocks):
    check(n%blocks==0,'block size')
    data=e.worlds.sample(seed,n,'uncertainty')
    laws=ev.load_scoring()
    pools=[{a:[Bucket(),Bucket()] for a in ARMS} for _ in range(blocks)]
    unique=0
    hashes=[]
    for i,p in enumerate(data):
        world,count,digest=one(p,actors,laws)
        for arm,rows in world.items():
            for ll,b in enumerate(rows):
                pools[i*blocks//n][arm][ll].append(b)
        unique+=count
        hashes.append(digest)
    return pools,dict(seed=seed,n=n,blocks=blocks,plans=e.sha(e.pack(hashes)),
                      worlds=e.sha(e.pack(data)),unique_plans=unique)

def table(pools,group,omit=None):
    rows=[]
    for arm in GROUPS[group].values():
        pair=[]
        for ll in range(2):
            b=Bucket()
            for k,block in enumerate(pools):
                if k!=omit:
                    b.append(block[arm][ll])
            pair.append(b.law())
        rows.append(pair)
    return Table(rows)

def clean_idx(group):
    return 0 if group=='clean' else list(GROUPS[group]).index('adapter')
