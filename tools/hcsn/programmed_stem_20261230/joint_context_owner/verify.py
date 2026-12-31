"""Check the published aggregates and identities, without the books, model, NumPy or Rust."""
from pathlib import Path
from hashlib import sha256
import json,math,sys
D=Path(__file__).resolve().parent

def close(a,b,tol=1.e-8):
    if not abs(a-b)<=tol:raise ValueError('aggregate mismatch')

def read(file):
    return json.loads((D/file).read_bytes())

def verify():
    for row in (D/'SHA256SUMS').read_text().splitlines():
        expected,name=row.split()
        assert Path(name).name==name and expected==sha256((D/name).read_bytes()).hexdigest()
    reg=read('REGISTER.json')
    report=read('RESULTS.json')
    check=read('CHECK.json')
    cross=read('CROSS.json')
    assert sha256((D/'RESULTS.json').read_bytes()).hexdigest()==check['reference']
    arms=reg['constants']['arms']
    k=10
    a=reg['constants']['switch']
    stay=1.-a+a/k
    lam=math.log(stay/(a/k))
    assert len(reg['streams'])==2 and k==len(reg['constants']['fixed_model_order'])
    assert all(report['better_on_both'].values())
    n=147456
    for key,parts in zip('AB',reg['streams']):
        root=report['streams'][key]
        tests=check['replay'][key]
        tables=root['verification']['tables']
        assert len(tables)==6 and sum(s['raw_bytes']+s['kn_bytes'] for s in tables)==root['verification']['temporary_bytes']
        scores=root['scores']
        path='STRATA_'+key+'.json'
        assert root['strata']==sha256((D/path).read_bytes()).hexdigest()
        sections=read(path)
        assert len(parts)==len(sections['by_piece'])==18
        for p,t in zip(parts,sections['by_piece']):
            assert t['start']==p['t'] and t['source']==p['id'] and t['n']==p['hi']-p['lo']
            assert t['metrics']['share10'][1]<t['metrics']['pool'][1]
        for arm in arms:
            reference=scores[arm]
            assert reference['n']==n
            for i,m,total in [(1,'nll','sum_nll'),(2,'brier','sum_brier'),(3,'accuracy','hits')]:
                close(reference[m]*n,reference[total])
                for chunks in [sections['by_book'].values(),sections['literal64'].values(),
                               [p['metrics'] for p in sections['by_piece']]]:
                    values=[row[arm] for row in chunks if row]
                    assert sum(row[0] for row in values)==n
                    close(sum(row[0]*row[i] for row in values),reference[total],1.e-5)
                # The post-switch bins skip the initial piece. Include it once.
                blocks=list(sections['after_switch'].values())+[sections['by_piece'][0]['metrics']]
                summed=sum(row[arm][0]*row[arm][i] for row in blocks)
                close(summed,reference[total],1.e-5)
        for j in ('pool','near','growing','share10'):
            for total in ('n','sum_nll','sum_brier','hits'):
                close(sum(row[j][total] for row in cross['depth_'+key].values() if row),scores[j][total],1.e-7)
            assert cross[key][j]['n']<=sections['literal64']['novel'][j][0]
        close(root['penalty'],lam)
        constant=math.log(k)-(n-1)*math.log(stay)
        close(constant,root['base_cost'])
        for arm,item in root['paths'].items():
            close(scores[arm]['sum_nll']+item['changes']*lam,item['cost'])
            close(item['cost']+constant,item['bound'])
            close(item['bound']-scores['share10']['sum_nll'],item['slack'])
            assert item['slack']>=0
        for arm in ('pool','near','growing'):
            assert scores['share10']['sum_nll']<scores[arm]['sum_nll']
        assert scores['growing']['hits']>scores['share10']['hits']
        close(min(s['cost']for s in root['paths'].values()),tests['reverse_cost'],1.e-5)
        assert tests['hia']['model_positions']==18432 and tests['hia']['hit_disagreements']==0
        assert root['control_exact'] and root['verification']['direct_match']
        assert [w['at'] for w in root['withdrawals']]==reg['constants']['withdraw']
        for w in root['withdrawals']:
            assert w['count']==reg['constants']['withdraw_steps'] and w['changed_leaders']>0
        print(key,n,'aggregate checks passed')

if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    verify()
