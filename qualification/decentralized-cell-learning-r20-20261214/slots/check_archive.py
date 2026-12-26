"""Check relations between archived results. This command alone does not run the network."""
from pathlib import Path
import hashlib,json,struct
from collections import Counter
P=Path(__file__).resolve().parent

def load(name):return json.loads((P/(name+'.json')).read_text())

def certificate(q):
    s=1<<23
    assert q['scale']==s and q['denominator']==s*s and q['power']==5
    assert q['upper_l1_v']<=512*s and q['upper_l1_x']<=1024*s
    assert q['weighted_peak']<2047*s*s
    assert q['inequalities']==6022080 and q['number_of_masks']==524288
    assert q['quantization_reserve']==(1024*20+512)*s
    assert q['formation_and_score_reserve']==s*s//1024
    cost=2*(q['quantization_reserve']+q['formation_and_score_reserve'])
    for label in ('common','switch'):
        assert q[label+'_certified']==q[label+'_integer']-cost
    return min(q['common_certified'],q['switch_certified'])>0

def check():
    if (P/'SHA256SUMS').exists():
        for l in (P/'SHA256SUMS').read_text().splitlines():
            h,f=l.split('  ',1)
            assert Path(f).name==f and hashlib.sha256((P/f).read_bytes()).hexdigest()==h
    b=load('boundary')
    assert b['start']=='refined' and b['status']=='feasible'
    assert b['trace'][-1]['min_margin']>.05 and b['trace'][-1]['violated']==0
    a=load('projection')['refined']
    assert a['ordinary']['violated']==777419 and a['whitened']['violated']==b['trace'][0]['violated']==116
    h=hashlib.sha256()
    for key,shape,rows in [('axes','19,7,129',b['axes']),('center','7,129',b['matrix'])]:
        for label in (key,'<f8',shape):h.update(label.encode()+b'\0')
        assert len(rows)==int(shape.split(',')[0])
        for row in rows:
            assert len(row)==(903 if key=='axes' else 129)
            h.update(struct.pack('<'+'d'*len(row),*row))
    q=load('integer')
    assert certificate(q) and q['model_arrays']==h.hexdigest()
    z=load('certificate')
    best=max(z['sweep'],key=lambda v:v['guaranteed'])
    assert best['guaranteed']>0 and best['power']==q['power']
    assert z['common_constraints']+z['controls']==q['inequalities']
    budget=load('budgets')
    assert budget['power']==5
    table=budget['controls']
    assert len(table)==19==len({(r['row'],r['position']) for r in table})
    counts=Counter(r['row'] for r in table)
    order=sorted(counts.values())
    assert order==[1,1,1,2,2,2,2,2,3,3]
    certs={r['mask']:r for r in budget['solutions']}
    assert len(certs)==11 and [r['budget'] for r in budget['budgets']]==list(range(20))
    for r in budget['budgets']:
        mask=r['mask']
        s=certs[mask]
        assert s['changed']==mask.bit_count()==r['cost']<=r['budget']
        assert s['new_errors']==0 and s['incorrect_positions']==19-mask.bit_count()
        assert s['words']==903 and s['total_words']==983
        fixed=sum(all(mask&(1<<i) for i,q in enumerate(table) if q['row']==j) for j in counts)
        top=sum(sum(order[:i])<=r['budget'] for i in range(1,11))
        assert s['correct']==r['upper']==20900+fixed==20900+top
    variants=load('compact')
    for info in variants.values():
        assert certificate(info['bound'])==info['valid']
    schedule=load('schedule')
    chosen=variants[str(schedule['profile'])]
    assert chosen['valid'] and chosen['codebook_sha']==schedule['codebook_sha']
    assert chosen['codebook_bytes']==schedule['codebook_bytes']==7998
    assert schedule['teacher']==budget['teacher']
    assert schedule['valid_wires']==524288 and schedule['reorders']==256
    direct={r['mask']:r for r in schedule['direct_scores']}
    assert set(certs)<=set(direct)
    assert all(r['bad_slots']==0 and r['min_margin']>0 for r in direct.values())
    assert direct[schedule['joint_mask']]['model']==schedule['shared_model']
    print('verified boundary array hash, sign bounds, compact tables, scores and all budget upper bounds')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    check()
