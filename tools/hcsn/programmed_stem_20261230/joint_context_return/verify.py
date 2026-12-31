"""Independent aggregate checks. No raw text or model required."""
from pathlib import Path
from hashlib import sha256
import math,json
D=Path(__file__).resolve().parent

def load(name,digest=''):
    data=(D/name).read_bytes()
    if digest:assert sha256(data).hexdigest()==digest
    return json.loads(data)

def verify():
    for ledger in ('SOURCE.sha256','SHA256SUMS'):
        for row in (D/ledger).read_text().splitlines():
            pin,file=row.split()
            assert Path(file).name==file and sha256((D/file).read_bytes()).hexdigest()==pin
    plan=load('REGISTER.json')
    neg=load('NEGATIVE.json')
    result=load('RESULTS.json')
    assert neg['source']==result['source']==sha256((D/'SOURCE.sha256').read_bytes()).hexdigest()
    assert neg['cases']['tie']['paused']==16
    assert neg['cases']['known']['delta_nll_brier'][2][0]<=4.0000001
    legacy=load('LEGACY.json')
    assert legacy['source']==result['source']
    for entry in legacy['streams'].values():
        z=entry['new_successor']
        assert z['share10']['sum_nll']>z['pool']['sum_nll']>z['bounded_s']['sum_nll']
        assert z['bounded_s']['sum_brier']>z['pool']['sum_brier']
        assert z['bounded_s']['hits']==z['share10']['hits']<z['pool']['hits']
    for key,flow in zip('AB',plan['streams'],strict=True):
        main=result['streams'][key]
        sections=load('PARTS_'+key+'.json',main['strata'])
        assert len(flow['pieces'])==24 and len(sections['book'])==6
        for item,registered in zip(sections['piece'],flow['pieces'],strict=True):
            assert item['book']==registered['title'] and item['t']==registered['t']
            assert item['arms']['pool'][0]==registered['hi']-registered['lo']
        for name,scores in main['scores'].items():
            assert scores['n']==196608
            for split in (sections['book'].values(),sections['category'].values(),[p['arms']for p in sections['piece']]):
                vals=[item[name] for item in split if item]
                assert sum(x[0] for x in vals)==196608
                for i,label in enumerate(('sum_nll','sum_brier','hits'),1):
                    assert abs(math.fsum(x[0]*x[i]for x in vals)-scores[label])<2e-6
        for name,other in [('bounded_s','share10'),('bounded_g','growing')]:
            e=main['effects'][name]
            old=main['scores'][other]
            new=main['scores'][name]
            assert e['controls'][2]['flips']==0 and old['hits']==new['hits']
            assert len(main['verified']['tables'])==6 and main['verified']['direct_match']
            assert min(e['wallet_min'])>=-1e-7 and e['accounting_error']<1e-7
            for i,label in enumerate(['sum_nll','sum_brier']):
                assert abs(new[label]-old[label]-e['total'][i])<1.e-6
                assert e['total'][i]<=e['max_prefix'][i]+1.e-7<=4.0000002
            assert e['strict_whole']==all(v<=0 for v in e['total'])
            u=sections['category']['new_successor']
            q=e['new']
            assert u[name][0]==q['n']==q['better']+q['equal']+q['worse']
            assert abs(q['mean_improvement']-(u[other][1]-u[name][1]))<2e-10
            assert q['passed']==(q['mean_improvement']>=.01)
        print(key,'aggregate identities verified')

if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    verify()
