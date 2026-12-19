"""Text-only, standard library verification of aggregate consistency and exact counterexample."""
import csv,hashlib,json
from fractions import Fraction as Q
from pathlib import Path
from collections import defaultdict,Counter

D=Path(__file__).resolve().parent
def file(name):
    return json.loads((D/name).read_bytes())

def check_pins(row):
    for name,hexdigest in row.items():
        assert hashlib.sha256((D/name).read_bytes()).hexdigest()==hexdigest

def dot(x,y):return sum(a*b for a,b in zip(x,y,strict=True))

def obstruction():
    y=[1,1,-1,-1,-1]
    a=[0,0,1,1,0]
    pieces=[]
    for t,b,num,den,winner in [(0,[1,0,0,0,1],[-3,-22,1],69,-2),
                               (1,[1,0,1,0,0],[-3,-18,4],55,1)]:
        one=[1]*len(y)
        # A includes an intercept; B need not.
        pieces.append((dot(a,a),dot(b,b),dot(one,b),dot(a,y),dot(b,y)))
        x=[one,a,b]
        h=[[dot(row,col)+4*(i==j)for j,col in enumerate(x)]for i,row in enumerate(x)]
        assert h==[[9,2,2],[2,6,t],[2,t,6]]
        u=[Q(v,den)for v in num]
        assert [dot(r,u)for r in h]==[dot(r,y)for r in x]
        assert dot([1,0,1],u)==Q(winner,den)
    assert pieces[0]==pieces[1]

def read(name):
    with (D/name).open()as f:
        out=[]
        for row in csv.DictReader(f):
            out.append({k:(v if k in ('mode','method')else int(v))for k,v in row.items()})
        return out

METRICS=['n','hit','nonempty_hit','false_fire','net']
def accumulate(rows):
    counts={m:sum(v[m]for v in rows)for m in METRICS}
    assert counts['net']==counts['hit']-counts['false_fire']
    return counts

def check_counts(rows,record):
    methods=set(record)
    assert len(rows)==20*len(methods)
    assert {(r['fold'],r['method'])for r in rows}=={(f,k)for f in range(20)for k in methods}
    for f in range(20):
        sub=[v for v in rows if v['fold']==f]
        assert len(set((v['n'],v['train'],v['hit']-v['nonempty_hit']+v['false_fire']) for v in sub))==1
        assert all(v['net']==v['hit']-v['false_fire'] and
                   0<=v['nonempty_hit']<=v['hit']<=v['n']<v['train']for v in sub)
    for m in methods:
        total=accumulate([v for v in rows if v['method']==m])
        assert total==record[m] and total['n']==15607
        assert total['hit']-total['nonempty_hit']+total['false_fire']==7000

def compare(m,d,a,b):
    assert d['hit_delta']==m[a]['hit']-m[b]['hit']==d['gained']-d['lost']
    assert d['net_delta']==m[a]['net']-m[b]['net']
    assert d['hit_pp'][0]<=d['hit_pp'][1] and d['net_pp'][0]<=d['net_pp'][1]

def validate():
    obstruction()
    m=file('results.json');h=file('sweeps.json')
    check_pins(m['sources']);check_pins(h['pins'])
    assert m['audit']==h['audit'] and m['audit']['rows']==15607
    allrows=read('folds.csv');strict=read('sweeps.csv')
    assert len(allrows)==560 and len(strict)==160
    for mode,report in m['reports'].items():
        rows=[r for r in allrows if r['mode']==mode]
        strata=report['metrics'];total=strata['all']
        check_counts(rows,total)
        for k in total:
            assert total[k]==accumulate([strata[s][k]for s in ('airline','retail')])
            for i,s in enumerate(('c','f','m','o')):
                assert strata[s][k]==accumulate([v for v in rows if v['fold']//5==i and v['method']==k])
        for s,v in strata.items():
            assert v['central']==v['joint']
        for label,arms in report['comparisons'].items():
            a,b=label.split('_vs_')
            for s,arm in arms.items():compare(strata[s],arm,a,b)
        q=report['collisions']
        assert q['fold_oracle']==15607-q['ambiguous_n']+q['ambiguous_oracle']
        assert q['fold_oracle']>=q['single_oracle']
        for k,v in q['methods'].items():
            n=q['owner_disjoint_pairs']
            assert v['wins']+v['losses']+v['ties']==n and 0<=v['paired_both_right']<=n
            assert v['groups_above']<=v['above_sum']
            if k in ('wsp','wsp_wide','mute'):
                assert v['ties']==n and v['paired_both_right']==v['groups_above']==0
    z=h['summaries'];scores={k:v['metrics']['all']for k,v in z.items()}
    check_counts(strict,scores)
    for k,v in z.items():
        assert scores[k]==accumulate([v['metrics'][s]for s in ('airline','retail')])
        compare(scores,v['vs_wsp'],k,'wsp')
        compare(scores,v['vs_central'],k,'central')
    for f,n in enumerate(h['train']):
        sz={r['mode']:r['train']for r in allrows if r['fold']==f}
        assert n<sz['purge']<sz['reference'] and all(r['train']==n for r in strict if r['fold']==f)
    messages=h['messages']
    assert messages['dense']==15630336
    gaps=[]
    for k in ('1','2','4','5','8'):
        v=messages['steps'][k]
        assert v['uplink']+v['downlink']==v['total']==(2*int(k)-1)*1342*27*48
        assert (v['total']<messages['dense'])==(int(k)<=4)
        gaps.append(h['penalty_gap'][k])
    assert gaps==sorted(gaps,reverse=True)
    clean=file('prefix_check.json');check_pins(clean['pins'])
    assert clean['prefix_checks']==15607 and clean['teacher_text_fields_read_by_encoder']==0
    cert=file('cert.json');check_pins(cert['pins'])
    prev=0
    for k in ('1','2','4','5','8'):
        q=cert['steps'][k]
        assert q['verified_matching']==15607-z['s'+k]['changed'] and q['false_certificates']==0
        assert 0<=q['simple']<=q['tighter']<=q['verified_matching']
        assert max(q['tighter'],prev)<=q['ever_tighter']<=prev+q['tighter']
        prev=q['ever_tighter']
        assert q['communication_including_last_check']==48*2*int(k)*1342*27
    w=file('words.json');check_pins(w['pins'])
    final=read('words.csv');total=w['metrics']['all']
    check_counts(final,total)
    assert len(final)==140 and len(w['sizes'])==20
    for f,t in enumerate(w['sizes']):
        assert t[0]==h['train'][f] and t==sorted(set(t),reverse=True)
        assert all(r['train']==t[-1]for r in final if r['fold']==f)
    for k in total:
        assert total[k]==accumulate([w['metrics'][s][k]for s in ('airline','retail')])
    for label,comparison in w['comparisons'].items():
        a,b=label.split('_vs_')
        compare(total,comparison,a,b)
    idx=file('index.json');check_pins(idx['pins'])
    assert idx['central_matches']==idx['compared_rows']==15607
    with (D/'index.csv').open()as f:
        rows=[{k:(v if k=='strategy'else int(v))for k,v in r.items()}for r in csv.DictReader(f)]
    assert len(rows)==80
    for key,z in idx['totals'].items():
        rs=[r for r in rows if r['strategy']==key]
        assert {(r['fold'],r['branch'])for r in rs}=={(f,k)for f in range(20)for k in (0,1)}
        for label in ('full_bytes','packed_bytes','index_bytes','index_dense_bytes','index_packed_bytes','kept'):
            assert z[label]==sum(r[label]for r in rs)
        assert z['full_bytes']==15630336*20
        assert z['max_coefficient']==max(r['coefficient_bound']for r in rs)
        assert z['min_columns']==min(r['kept']for r in rs)
        assert z['max_columns']==max(r['kept']for r in rs)
        for r in rs:
            assert r['index_bytes']==6*(r['kept']+1)
            assert r['index_dense_bytes']==r['index_bytes']+r['kept']*3*1024*8
            assert r['full_bytes']==318*3*1024*8
    print('Verified source hashes, 860 fold summaries, 80 message comparisons, exact sign reversal and consistency.')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    validate()
