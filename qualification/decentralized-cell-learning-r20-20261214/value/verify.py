"""Read-only recomputation from event counts and subsets. Does not import value.py."""
import csv, hashlib, itertools, json, math
from fractions import Fraction as F
from pathlib import Path
from gate import price

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent/'telecom'/'evidence'
if not ARCHIVE.exists():
    ARCHIVE = HERE.parent/'r20'/'telecom'/'evidence'


def load():
    r = json.loads((HERE/'values.json').read_bytes())
    assert len(r['frozen'])==5 and r['design_sha256']==hashlib.sha256((HERE/'design.md').read_bytes()).hexdigest()
    for k,h in r['frozen'].items():
        assert hashlib.sha256((ARCHIVE/(k+'.json')).read_bytes()).hexdigest()==h
    s = json.loads((ARCHIVE/'subsets.json').read_bytes())
    edges = list(csv.DictReader((HERE/'edges.csv').open()))
    credit = list(csv.DictReader((HERE/'credit.csv').open()))
    assert len(edges)==len(set((u['split'],u['mode'],u['before'],u['source']) for u in edges))==128
    assert len(credit)==len(set((u['split'],u['mode'],u['incumbent'],u['source']) for u in credit))==28
    return r,s,edges,credit


def check_game(p,name,mode,edges,credit):
    fields = ['success','clean','writes','extra']
    outcomes = {label:set() for label in p['pattern_order']}
    index = 0
    for pattern,count in p['patterns'].items():
        for label,hit in zip(p['pattern_order'],pattern,strict=True):
            if hit=='1':outcomes[label].update(range(index,index+count))
        index += count
    assert index==p['total']
    def v(mask):
        q = p['models'][mode+str(mask)]
        return [q[k] for k in fields]+[13*index*bool(mask)]
    def gross(x):
        return F(sum(a*b for a,b in zip(x,(500,500,-10,-50,-1),strict=True)),1000)
    for row in edges:
        if (row['split'],row['mode'])!=(name,mode):continue
        i,j,k = (int(row[t]) for t in ('before','source','after'))
        assert 0<=i<k<16 and k-i==2**j and not i&(1<<j)
        a,b = outcomes[mode+str(i)],outcomes[mode+str(k)]
        assert len(a)==v(i)[0] and len(b)==v(k)[0]
        assert [len(b-a),len(a-b),len(a&b)]==[int(row[t]) for t in ('gained','lost','shared')]
        # Explicit endpoint constructions. First pack distinct clean
        # labels outside the intersection, then at opposite ends inside it.
        def take(values,n):
            return set(list(values)[:n])
        shared = sorted(a&b)
        x,y = v(i)[1],v(k)[1]
        ca,cb = take(a-b,x),take(b-a,y)
        lo_a = ca|set(shared[:x-len(ca)])
        lo_b = cb|set(shared[::-1][:y-len(cb)])
        hi_a = set(shared[:x])|take(a-b,max(x-len(shared),0))
        hi_b = set(shared[:y])|take(b-a,max(y-len(shared),0))
        for u,w in [(lo_a,lo_b),(hi_a,hi_b)]:
            assert u<=a and w<=b and len(u)==x and len(w)==y
        assert [len(hi_b-hi_a),len(lo_b-lo_a),len(hi_a-hi_b),len(lo_a-lo_b)]==[
            int(row[t]) for t in ('clean_gained_min','clean_gained_max','clean_lost_min','clean_lost_max')]
        assert [b-a for a,b in zip(v(i),v(k))]==[int(row[t]) for t in ('dS','dC','dW','dE','dR')]
        assert F(row['gross'])==gross(v(k))-gross(v(i))
    for row in credit:
        if (row['split'],row['mode'])!=(name,mode):continue
        first,j = int(row['incumbent']),int(row['source'])
        players = 4-first.bit_count()
        total = [F(0)]*5
        for mask in range(16):
            if mask&first!=first or mask&(1<<j):continue
            size = (mask^first).bit_count()
            weight = F(1,players*math.comb(players-1,size))
            for t in range(5):total[t] += weight*(v(mask|(1<<j))[t]-v(mask)[t])
        assert total==[F(row[t]) for t in fields+['reads']]
        assert gross(total)==F(row['gross'])


def check_budget(report,s):
    x = report['campaign']
    training = s['training']['actions']
    total_reads = 74*13
    lo = hi = training
    el,eh = 0,training
    for split in ('test','extra'):
        p = s[split]
        n = p['total']
        total_reads += 13*n
        distinct = p['calls']-n
        denom = list(p['models'].values())
        limits = [q['writes']+max(0,distinct-n) for q in denom]
        lo += max(distinct,max(limits))
        u = min([sum(q['writes'] for q in denom),12*distinct]+
                [q['writes']+12*(distinct-q['success']) for q in denom])
        hi += u
        el += max(q['extra'] for q in denom)
        eh += min([sum(q['extra'] for q in denom)]+[u-q['writes']+q['extra'] for q in denom])
    assert x['writes']==[lo,hi] and x['extra']==[el,eh] and x['reads']==total_reads
    for j,(w,e) in enumerate([(lo,el),(hi,eh)]):
        charge = F(10*w+50*e+total_reads,1000)
        assert charge==F(x['visible_charges'][j])
        for p in ('test','extra'):
            volume = report['strict_payback_panels_under_campaign_charge'][p][j]
            margin = F(report['panels'][p]['deltas']['raw15__clean15']['gross'])
            assert (volume-1)*margin<=charge<volume*margin


def check_boundaries(report):
    assumptions = [F(1,2),F(1,100),F(1,20),F(1,1000)]
    for case,b in report['transfer'].items():
        q = price(report,case,*assumptions,0,0,0,1)
        assert q['total_lower_bound']==F(b['floor_per_task'])
        assert q['adverse_loss_limit']==F(b['unseen_loss_cap'])
        assert q['strictly_positive_bound']==b['positive_at_zero_cost']
        if not q['strictly_positive_bound']:
            assert b['max_unseen_fraction_strict'] is None
        else:
            r = F(b['max_unseen_fraction_strict'])
            assert r==q['max_replacement_exclusive'] and 0<r<1
            assert price(report,case,*assumptions,r,0,0,1)['total_lower_bound']==0
    q = price(report,'raw2__clean2',*assumptions,F(1,20),400,F(1,50),4000)
    assert q['total_lower_bound']==F(899,10) and q['min_volume_to_exceed_zero']==3266
    assert q['max_replacement_exclusive']==F(241,3921)
    for volume in (3265,3266):
        assert price(report,'raw2__clean2',*assumptions,F(1,20),400,F(1,50),volume)[
            'strictly_positive_bound']==(volume==3266)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    report,s,edges,credit = load()
    for name,mode in itertools.product(('test','extra'),('raw','clean')):
        check_game(s[name],name,mode,edges,credit)
    check_budget(report,s)
    check_boundaries(report)
    print('verified 128 paired changes, 256 overlap endpoints, 28 source shares and 14 transfer bounds')
