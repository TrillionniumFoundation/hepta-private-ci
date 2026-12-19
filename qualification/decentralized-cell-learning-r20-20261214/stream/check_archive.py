"""Lightweight archived-field checks. No unarchived dataset, simulator or network required."""
from pathlib import Path
from fractions import Fraction
import hashlib,json
ROOT=Path(__file__).resolve().parent

def load(k):return json.loads((ROOT/(k+'.json')).read_text())
def sha(z):return hashlib.sha256(json.dumps(z,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def run():
    manifest=ROOT/'SHA256SUMS'
    if manifest.is_file():
        for line in manifest.read_text().splitlines():
            digest,name=line.split('  ',1)
            assert Path(name).name==name
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
    words=load('schema')
    sig=sha(words)
    assert (len(words['flags']),len(words['actions']))==(61,27)
    assert load('folded')['schema']==sig
    assert all(len(rows)==7 for rows in load('controls').values())
    for mode,n in [('all',1184),('won',462),('distilled',133)]:
        r=load('raw_'+mode)
        assert r['schema']==sig and r['mode']==mode
        assert len(r['arrival'])==68
        used=[]
        size=0
        for idx,entry in enumerate(r['arrival']):
            p=entry['prior']
            assert idx==entry['group'] and size==p['count']
            assert size==14*sum(t[0] for t in p['terminals'])
            assert len(p['pred'])==1 and ((p['model'] is None)==(idx==0))
            for i in entry['tasks']:
                assert r['train'][str(i)]['primary']==p['pred'][0]
                used.append(i)
            size=entry['committed']
        assert sorted(used)==list(range(74)) and size==14*n==r['full']['count']
        assert [v['primary'] for v in r['holdout']]==r['full']['pred']
        assert len(r['full']['pred'])==40
        for name in ('model','pred','count','terminals'):
            assert r['full'][name]==r['audit']['final'][name]
        for j,item in enumerate(r['audit']['sources']):
            assert item['cut']['terminals'][j]==[0,0,0]
            assert item['cut']['count']+14*item['removed_episodes']==size
        f=load('folded')['panels'][mode]
        assert f['prefixes']==f['positive_sum_prefixes']==67
        assert f['committed']==r['full']['model']
        assert f['wrong_margin_alone']==f['wrong_two_conditions']==0
        assert f['states']==1<<21 and f['atom_comparisons']==14*(1<<21)
        assert len(f['margin_q24'])==14 and all(len(row)==22 for row in f['margin_q24'])
        c=load('coalitions')[mode]
        for k,orders in c['order_average'].items():
            assert len(orders)==4 and sum(Fraction(z['average']) for z in orders)==c['table']['15'][k]
        report=load('distilled' if mode=='distilled' else 'results')
        policy='primary' if mode=='distilled' else mode+'_primary'
        for split,m in [('train',74),('test',40)]:
            stats=report['panels'][split]['policies'][policy]
            rows=report['details'][split]
            assert len(rows)==m
            for j,k in enumerate(['success','actions','extra','missing','exact','exact_success','clean_success','truncated']):
                assert sum(row[policy][j] for row in rows)==stats[k]
            if split=='test':assert stats['success']==c['table']['15']['success']
    print('verified local receipts, 3 prefix chains, score sums, Q24 counts and source accounting')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    run()
