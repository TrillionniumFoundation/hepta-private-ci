"""Light integrity checks and optional readback of 6 archived payloads."""
from pathlib import Path
import json,sys,math,hashlib,base64
if not __debug__:raise RuntimeError('assertions required')
D=Path(__file__).resolve().parent
def data(k):return json.loads((D/(k+'.json')).read_bytes())
stat=data('codes')
trained=stat['results']
assert stat['limit']==1960 and stat['k']==524 and stat['next_sparse']==1961
assert trained['task']['bits']==8*3*16+513*3+16
assert trained['sparse']['bits']==16+(math.comb(1539,524)*(1<<524)-1).bit_length()
assert trained['euclidean']['original']['clean']==44 and trained['task']['original']['clean']==142
assert all(trained['task'][m]==data('replay')[m] for m in ('original','joint'))
assert data('replay')['cube']['differences']==0
assert all(x['minimum_barycentric']>0 and 2*x['word_error']<x['denominator']
           and 4*x['device_error']<x['denominator'] for x in data('support').values())
assert len(data('write'))==12
for rec in data('write').values():
    assert rec['greedy']['changed']==0 and rec['proof']['minimum']>0 and rec['max_unit_error']<.5
for size,v in data('address').items():
    assert v['bits']==16+196+40*(39 if size=='14' else 49)
    assert v['bits']<=v['available']==140*int(size)
    for rec in v['models'].values():
        assert rec['accepted'] and rec['changed']==0 and rec['legacy']['changed']==0
        assert rec['original']==trained['selected']['original']
if len(sys.argv)>1:
    from address import Tiny,patch,extract,encode_block,encode_sparse,decode_sparse,decode,axes,np,ALL,WIDTH,K,POSITIONS,recover,GAIN
    from decoder import heads
    rng=np.random.default_rng(98)
    for _ in range(12):
        v=np.zeros(POSITIONS,dtype=int)
        v[rng.choice(POSITIONS,K,replace=False)]=rng.choice([-1,1],K)
        assert np.array_equal(v,decode_sparse(encode_sparse(v)).ravel())
    for arm in ['parent','candidate']:
        t=Tiny(sys.argv[1],arm)
        for key,rec in [('task',data('write')[arm+'_task'])]+[(k,v['models'][arm]) for k,v in data('address').items()]:
            raw=patch(t,base64.b64decode(rec['block'],validate=True))
            assert hashlib.sha256(raw).hexdigest()==rec['sha256']
            z=Tiny(sys.argv[1],arm,raw)
            q=np.linalg.qr(axes(z.encode(np.vstack([np.zeros(21,int),np.eye(21,dtype=int)]))).T,mode='complete')[0]
            dev,ling= heads(z.embedding[ALL],q,14 if key=='task' else int(key))
            assert np.array_equal(dev,extract(z)[1])
            if key=='task':
                payload,op,error=extract(z)
                assert np.array_equal(decode(payload),ling)
                assert hashlib.sha256(decode(payload).astype('<i8').tobytes()).hexdigest()==trained['task']['sha']
            else:
                q=np.linalg.qr(axes(z.encode(np.vstack([np.zeros(21,int),np.eye(21,dtype=int)]))).T,mode='complete')[0]
                x=z.embedding[ALL]
                b=int(key)
                fixed=np.rint(q[:,22:].T@(x[:-1]-x[-1]).T/GAIN*2**(b-1)).astype(int)
                payload=sum(int(v+2**(b-1))<<(b*j) for j,v in enumerate(fixed.ravel()))
                indices,weights=recover(payload,[13]*3 if b==14 else [16,16,17])
                assert np.array_equal(ling[indices],weights) and np.count_nonzero(ling)==np.count_nonzero(weights)
                assert len(set(indices))==40 and weights.shape==(40,3)
print('verified budgets, full-message bounds, controls and simulation totals',
      'plus 6 stored patches' if len(sys.argv)>1 else '')
