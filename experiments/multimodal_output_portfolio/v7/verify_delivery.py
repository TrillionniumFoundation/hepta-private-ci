"""Verify published sparse-decoder, native and three-clock aggregates. No models required."""
from pathlib import Path
import json
import hashlib
import numpy as np
from tiles import COST

ROOT=Path(__file__).resolve().parent


def read(k):
    return json.loads((ROOT/(k+'.json')).read_bytes())


def check():
    if not __debug__:
        raise SystemExit('assertions required')
    source=(ROOT/'distill.py').read_text().split('if __name__')[0]+'\n'+(ROOT/'guard.py').read_text()
    assert hashlib.sha256(source.encode()).hexdigest()==read('results/kaggle')[0]['source_sha256']
    tiles=read('results/tiles')
    native=read('runtime/batch_tiles')
    network=read('runtime/trained_cells')['splits']
    attribution=read('results/interactions')
    replay=read('results/hybrid_replay')
    order=read('results/order')
    counts=dict(evaluation=64,external=128,replica=256)
    live={k:read('results/hybrid_'+k) for k in ['pre','post']}
    assert set(native['seeds'])==set(order)==set(tiles)==set(replay)
    total=0
    pairs=[]
    for key,n in counts.items():
        assert network[key]['purchase_changes']==network[key]['mask_changes']==0
        for phase in ['prefix','late']:
            node=network[key][phase]
            assert node['rows']==n and node['text_choice_changes']==0
            assert node['max_partial_after_rescaling']<=8 and max(node['decoder_max_error'])<6e-7
        for seed,data in tiles.items():
            t=data[key]
            for name,v in t.items():
                p=v['late_decoder_macs']
                assert len(p)==n//32 and min(p)>=0 and max(p)<=3088*512
                assert sum(v['masks'])==n//2 and sum(p)==int(COST@v['masks'])*512
                assert v['quality'][0]>=t['oracle']['quality'][0]-1e-8
                if 'loss_by_shift' in v:
                    x=np.array(v['loss_by_shift'])
                    assert x.shape==(16,) and x[0]==v['quality'][0]
                    assert abs(np.log(np.mean(np.exp(1.5*x)))/1.5-v['random_shift'][0])<1.1e-9
            assert not sum(t['text_required']['masks'][::2])
            for a,b in [('free','batch'),('text_required','text_required')]:
                z=native['seeds'][seed][key][a]
                assert z['masks_checked']==n//2
                assert z['float_mismatches']==z['q24_mismatches']==z['changed_by_quantization']==0
                assert z['used_tiles_q24']==z['used_tiles_float']==int(COST@t[b]['masks'])
                total+=n//2
            q=attribution[seed][key]
            assert abs(sum(q['shapley_mean'])-q['full_mean'])<1.e-10
            assert q['arms']['joint']['quality']==t['text_required']['quality']
            for record in q['arms'].values():
                assert sum(record['counts'][::2])==0 and sum(record['counts'])==n//2
                assert record['cost']==int(COST@record['counts'])<=n//2*193
                assert record['quality'][0]>=q['arms']['oracle_joint']['quality'][0]-1.e-9
            for arm in live:
                d=replay[seed][key][arm]
                assert d['expected']==order[seed][key][arm]['summary']
                assert sum(d['extra_head_macs'])==order[seed][key][arm]['total']
                assert abs(np.log(np.mean(d['moments']))/1.5-d['expected'][0])<1e-9
        both=[]
        for arm in live:
            node=live[arm][key]
            for m in [node]+[r[key][arm] for r in replay.values()]:
                assert not sum(m['masks'][::2]) and sum(m['masks'])==n//4
                assert max(m['extra_head_macs'])<=m['cap']==397312
                assert sum(m['extra_head_macs'])==(int(COST@m['masks'])+n//4)*512
            assert node['files']==4*n and [s[1] for s in node['stages']]==[n,n//2,n//4]
            both.append(np.mean([r[key][arm]['moments'] for r in replay.values()],0))
            print(key,arm,'expected mean',np.mean([r[key][arm]['expected'][:2] for r in replay.values()],0),
                  'realized',node['actual']['correct'],'changed',node['choice_changes'])
        pairs.extend(zip(*both,strict=True))
    assert total==1344
    a,b=np.array(pairs).T
    assert len(a)==18
    print('speaker improved, equal, worse, risk difference',int(sum(b<a)),int(sum(b==a)),int(sum(b>a)),
          np.log(b.mean()/a.mean())/1.5)
    for arm,v in live.items():
        print(arm,'hits',sum(t['actual']['correct'] for t in v.values()),
              'extra MACs',sum(sum(t['extra_head_macs']) for t in v.values()))
    for opt in order['19931']['external']:
        print(opt,*(round(float(np.mean([v[k][opt]['summary'][0] for v in order.values()])),6) for k in counts))


if __name__=='__main__':
    check()
