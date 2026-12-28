"""Exact post-hoc value accounting on five fixed telecom panels. No settlement."""
import csv
import hashlib
import io
import itertools
import json
import sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'telecom'/'evidence'
if not BASE.exists():
    BASE = HERE.parent/'r20'/'telecom'/'evidence'
PINS = {
    'result':'3a35b456b0df6dc9891c9a0c0cb406cca73e597c77f8f4edd433145773cf3b69',
    'sparse':'42ecf24130cad8649b57519cfb178edc980797c3ce2d065fc74c34a8a46a5d1f',
    'native':'b67b18a7066d90bfddd8e1cd634eda75fd5135e472d6c516f09c0ac1d98c30d1',
    'subsets':'98ae401fa3aef0d81e1d74fcc26e305a9f578031e11e8a6e2d9fe9f0f27ada11',
    'staged':'a22e559c16c4ded4e4a112e2caa02c2490035ec0689ddf972f9551dec3ded307',
}
SPLITS = ('test','extra')
COLUMNS = ('success','clean','writes','extra','reads')
PRICE = (Q(1,2), Q(1,2), -Q(1,100), -Q(1,20), -Q(1,1000))
NAMES = ('claude-3-7-sonnet-20250219','gpt-4.1-2025-04-14','gpt-4.1-mini-2025-04-14','o4-mini-2025-04-16')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load():
    obj = {}
    for key,digest in PINS.items():
        path = BASE/(key+'.json')
        assert sha(path)==digest, path
        obj[key] = json.loads(path.read_bytes())
    return obj

def vec(row, reads):
    z = (row['success'],row['clean'],row.get('actions',row.get('writes')),row['extra'],reads)
    assert all(type(b) is int and b >= 0 for b in z)
    assert z[1] <= z[0] and z[3] <= z[2]
    return z

def delta(start,end):
    return tuple(b-a for a,b in zip(start,end,strict=True))

def priced(z):
    return sum(v*p for v,p in zip(z,PRICE,strict=True))

def tally(start,end,patterns,indices):
    # Start and end are identifiers, not task indices.
    a,b = indices[start],indices[end]
    tab = Counter()
    for pattern,n in patterns.items():
        tab[pattern[a]+pattern[b]] += n
    return tab

def clean_range(table,old,new):
    # Let C0 and C1 be clean subsets of known success sets A and B.
    common = table['11']
    union = common + table['10'] + table['01']
    left = max(0,old+new-union)
    right = min(common,old,new)
    a,b = max(0,old-table['10']), max(0,new-table['01'])
    assert left == max(0,a+b-common)
    assert left <= right
    return (new-right,new-left,old-right,old-left)

def shapley(values,base):
    players = [i for i in range(4) if not base & (1<<i)]
    accum = {i:[0]*5 for i in players}
    orders = list(itertools.permutations(players))
    for order in orders:
        m = base
        for i in order:
            after = m | (1<<i)
            z = delta(values[m],values[after])
            for k,q in enumerate(z):
                accum[i][k] += q
            m = after
        assert m==15
    out = {i:tuple(Q(q,len(orders)) for q in v) for i,v in accum.items()}
    assert tuple(map(sum,zip(*out.values())))==delta(values[base],values[15])
    return out

def increases(start,end):
    z = delta(start,end)
    return dict(zip(('dS','dC','dW','dE','dR'),z),gross=priced(z))

def rows_csv(rows):
    out = io.StringIO()
    w = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()

def intervention(split,mode,panel,all_edges,credits):
    indices = {k:i for i,k in enumerate(panel['pattern_order'])}
    counts = panel['models']
    patterns = panel['patterns']
    n = panel['total']
    assert len(indices)==len(counts)==32 and sum(patterns.values())==n
    assert all(len(p)==32 and set(p)<={'0','1'} for p in patterns)
    assert all(p[indices[m+'0']]=='0' for p in patterns for m in ('raw','clean'))
    v = []
    edges = []
    for mask in range(16):
        key = mode+str(mask)
        z = vec(counts[key],13*n if mask else 0)
        assert z[0] == sum(q for p,q in patterns.items() if p[indices[key]]=='1')
        assert z[2]<=12*n
        v.append(z)
    assert v[0]==(0,)*5 and v[2]==v[15]
    tab = tally(mode+'2',mode+'15',patterns,indices)
    assert tab['01']==tab['10']==0
    for old in range(16):
        for i in range(4):
            new = old | (1<<i)
            if new==old:
                continue
            tab = tally(mode+str(old),mode+str(new),patterns,indices)
            lo,hi,ml,mh = clean_range(tab,v[old][1],v[new][1])
            assert tab['01']-tab['10']==v[new][0]-v[old][0]
            assert lo-ml==hi-mh==v[new][1]-v[old][1]
            row = dict(split=split,mode=mode,before=old,source=i,after=new,
                       gained=tab['01'],lost=tab['10'],shared=tab['11'],
                       clean_gained_min=lo,clean_gained_max=hi,clean_lost_min=ml,clean_lost_max=mh,
                       **increases(v[old],v[new]))
            edges.append(row)
    all_edges.extend(edges)
    assert len(edges)==32
    for base in (0,2):
        for i,z in shapley(v,base).items():
            if not base:
                ref = panel['attribution']
                for k,field in enumerate(COLUMNS[:-1]):
                    assert z[k]==Q(ref[mode+'_'+field][i])
            credits.append(dict(split=split,mode=mode,incumbent=base,source=i,
                                **dict(zip(COLUMNS,z)),gross=priced(z)))
    single = [priced(v[1<<i]) for i in range(4)]
    full = priced(v[15])
    def dominates(a,b):
        diff = [p*t for p,t in zip(PRICE,delta(b,a),strict=True)]
        return min(diff)>=0 and max(diff)>0
    front = [i for i in range(1,16) if not any(dominates(v[j],v[i]) for j in range(1,16))]
    # Count the violations of pairwise diminishing returns, once per base and pair.
    second = []
    for i,j in itertools.combinations((1,2,4,8),2):
        for a in range(16):
            if not a & (i|j):
                second.append(priced(v[a|i|j])+priced(v[a])-priced(v[a|i])-priced(v[a|j]))
    assert len(second)==24
    report = dict(full=full,single=single,standalone_excess=sum(single)-full,
                  exact_equal_single=[i for i in range(4) if v[1<<i]==v[15]],
                  nonempty_frontier=front,negative_success=sum(a['dS']<0 for a in edges),
                  negative_clean=sum(a['dC']<0 for a in edges),negative_gross=sum(a['gross']<0 for a in edges),
                  zero_gross=sum(a['gross']==0 for a in edges),has_lost_success=sum(a['lost']>0 for a in edges),
                  has_possible_clean_loss=sum(a['clean_lost_max']>0 for a in edges),
                  has_required_clean_loss=sum(a['clean_lost_min']>0 for a in edges),
                  positive_pair_interactions=sum(z>0 for z in second),
                  most_negative=min(a['gross'] for a in edges),
                  incumbent2_full_clean_churn=clean_range(tally(mode+'2',mode+'15',patterns,indices),v[2][1],v[15][1]))
    assert report['standalone_excess']>0
    return report,v

def validation_costs(panel):
    n = panel['total']
    distinct = panel['calls']-n  # every task has a no-op, shared across models
    rows = list(panel['models'].values())
    assert all(z['success']<=n and z['writes']<=12*n for z in rows)
    wlo = distinct + max(0,max(z['writes']-n for z in rows))
    whi = min(sum(z['writes'] for z in rows),
              12*distinct-max(0,max(12*z['success']-z['writes'] for z in rows)))
    elo = max(z['extra'] for z in rows)
    ehi = min(sum(z['extra'] for z in rows),whi-max(z['writes']-z['extra'] for z in rows))
    assert 0<=wlo<=whi and 0<=elo<=ehi<=whi
    return dict(tasks=n,unique_calls=panel['calls'],nonempty=distinct,
                writes=[wlo,whi],extra=[elo,ehi],reads=13*n)

def campaign(game):
    parts = {k:validation_costs(game[k]) for k in SPLITS}
    train = game['training']
    out = {}
    for field in ('writes','extra'):
        base = [train['actions']]*2 if field=='writes' else [0,train['actions']]
        out[field] = [base[j]+sum(t[field][j] for t in parts.values()) for j in range(2)]
    out['reads'] = 13*74+sum(t['reads'] for t in parts.values())
    out['visible_charges'] = [-priced((0,0,out['writes'][i],out['extra'][i],out['reads'])) for i in range(2)]
    out['training'] = train
    out['evaluation'] = parts
    return out

def boundary(a,b,per_task_loss):
    # Under an eps fraction of otherwise unrestricted new tasks, the
    # bounded score difference can be as low as -per_task_loss.
    low = min(a,b)
    return dict(floor_per_task=low,unseen_loss_cap=per_task_loss,
                positive_at_zero_cost=low>0,
                max_unseen_fraction_strict=low/(low+per_task_loss) if low>0 else None)

def comparisons(obj,split,variants):
    def standard(source,name):
        q = source[split+'/all'][name]
        return vec(q,q['reads'])
    game = obj['subsets'][split]
    n = game['total']
    one = obj['result']['scores']
    two = obj['sparse']
    three = obj['native']['scores']
    five = obj['staged'][split]
    assert n==five['total']==three[split+'/all']['hia']['total']
    for key in ('reference','fixed','none'):
        assert standard(one,key)==standard(two,key)==standard(three,key)
    v = dict(none=standard(one,'none'),win=standard(one,'win'),feedback=standard(one,'feedback'),
             sparse_raw=standard(two,'raw'),sparse_clean=standard(two,'clean'),hia=standard(three,'hia'))
    for mode in ('raw','clean'):
        for mask in (2,15):
            v[mode+str(mask)] = variants[mode][mask]
    assert v['hia']==v['clean15']
    assert v['raw2'][:2]==standard(two,'raw1')[:2]
    assert v['none']==variants['raw'][0]
    succ,err,exact,failed = (five[j] for j in ('success','extra','exact','problem_writes'))
    assert exact==succ==three[split+'/covered']['hia']['total']
    lower = max(0,succ-err,succ+exact-n)
    upper = succ-(max(0,err-failed)+11)//12
    assert 0<=lower<=upper==succ and 0<=five['reads']<=10*n
    v['staged_low'] = vec(dict(five,clean=lower),five['reads'])
    v['staged_high'] = vec(dict(five,clean=upper),five['reads'])
    pairs = [('none','raw2'),('none','clean2'),('raw2','raw15'),('clean2','clean15'),
             ('raw2','clean2'),('raw15','clean15'),('win','feedback'),('win','sparse_raw'),
             ('sparse_raw','sparse_clean'),('sparse_raw','raw15'),('sparse_clean','clean15'),
             ('clean15','hia'),('hia','staged_low'),('hia','staged_high')]
    data = {a+'__'+b:increases(v[a],v[b]) for a,b in pairs}
    return dict(total=n,metrics=v,deltas=data)

def value():
    o = load()
    game = o['subsets']
    edges,credits,stats = [],[],{}
    campaign_info = campaign(game)
    for k in SPLITS:
        stats[k] = {}
        values = {}
        for mode in ('raw','clean'):
            stats[k][mode],values[mode] = intervention(k,mode,game[k],edges,credits)
        stats[k].update(comparisons(o,k,values))
    transfer = {}
    for case in stats['test']['deltas']:
        a,b = case.split('__')
        endpoints = [stats[k]['deltas'][case]['gross']/stats[k]['total'] for k in SPLITS]
        old_min_reads = 0 if a=='none' else 13
        new_max_reads = 156 if b=='feedback' else 10 if b.startswith('staged') else 13
        loss = 1-12*(PRICE[2]+PRICE[3])-max(0,new_max_reads-old_min_reads)*PRICE[4]
        transfer[case] = boundary(*endpoints,loss)
    # Sensitivity only: charge the entire multi-model campaign to this comparison.
    repeated = {}
    for k in SPLITS:
        gap = stats[k]['deltas']['raw15__clean15']['gross']
        assert gap>0
        repeated[k] = [z//gap+1 for z in campaign_info['visible_charges']]
    report = dict(frozen=PINS,design_sha256=sha(HERE/'design.md'),source_index=NAMES,
                  metric_order=COLUMNS,prices=PRICE,panels=stats,campaign=campaign_info,
                  transfer=transfer,strict_payback_panels_under_campaign_charge=repeated,
                  fresh_users=0,production_value_verified=False,payment_authorized=False)
    return {'values.json':json.dumps(report,default=str,sort_keys=True,indent=2)+'\n',
            'edges.csv':rows_csv(edges),'credit.csv':rows_csv(credits)}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for filename,content in value().items():
        path = HERE/filename
        if '--write' in sys.argv:path.write_text(content)
        else:assert path.read_text()==content,filename
    print('verified 4 sources, 2 panels, 128 additions and 28 arrival allocations')
