"""Frozen paired head replay. Use OPENBLAS_NUM_THREADS=1 and python -B."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
import check_paired as old
from native_head.head import NativeHead, Q, WIDTH, HEADS

S = Q * Q
PINS = {
    'check_paired.py':'de153154519ddaf54ee78f2c1e6304d5e90567bb527be306c8324ad54171ee5c',
    'PAIRED_HIA_CHECK.json':'14c3769f5bc489e359681eebd589d3937a3f2e8a715158534d7dd1955dfcfa41',
    'PAIRED_RUST_CHECK.json':'0f408e52614c6227251319f7cc8e9931d615bec113a3ea5d811adcf149aabeae',
    'hia_feedback/native.py':'7da7d4197a2bc9368beeb58d5c3966a07045ae9ad494d8de358bd65c3ff06fb5',
    'hia_feedback/mass_q24.so.base64':'058e09a9ef36070eeda0493721aa27873500b936eba0e0326450645754172293',
}


def check(ok):
    if not ok:
        raise AssertionError('native head conformance failure')


def direct_bigint(h, w, b):
    """Exact, unbounded Python integers, no limb splitting or NumPy arithmetic."""
    matrix = w.tolist()
    biases = b.tolist()
    return np.array([[sum(x*y for x,y in zip(row, weights)) + Q*bias
                     for weights,bias in zip(matrix,biases)] for row in h.tolist()],dtype=np.int64)


def verify(r,h,w,b,labels):
    # Independent signed dot. The absolute-sum profile is below 2^61.
    scores = h @ w.T + b * Q
    cls = np.stack([scores[:, labels==c].max(axis=1) for c in range(10)], axis=1)
    check(np.array_equal(r.scores,scores) and np.array_equal(r.class_scores,cls))
    check(np.array_equal(r.prototypes,scores.argmax(1)))
    check(np.array_equal(r.predictions,cls.argmax(1)))
    n = len(h)
    a, d = (abs(h)>=Q).sum(0), (abs(w)>=Q).sum(0)
    u, v = (h<0).sum(0), (w<0).sum(0)
    # Independent carry count. Reconstruct the complete low mathematical sums
    # by bank, dividing once at the end rather than after every contribution.
    hp, hn = np.maximum(h,0)%Q, np.maximum(-h,0)%Q
    wp, wn = np.maximum(w,0)%Q, np.maximum(-w,0)%Q
    pos = hp@wp.T + hn@wn.T + (np.maximum(b,0)%Q)*Q
    neg = hp@wn.T + hn@wp.T + (np.maximum(-b,0)%Q)*Q
    expected = dict(bias_calls=2*n*HEADS,low_calls=n*HEADS*WIDTH,
                    cross_calls=int(HEADS*a.sum()+n*d.sum()),high_calls=int(a@d),
                    negative_bank_terms=int(u@(HEADS-v)+(n-u)@v),
                    carries=int((pos//S).sum()+(neg//S).sum()),
                    prototype_tie_rows=int(((scores==scores.max(1,keepdims=True)).sum(1)>1).sum()),
                    class_tie_rows=int(((cls==cls.max(1,keepdims=True)).sum(1)>1).sum()))
    check(expected==r.counters)
    return sum(v for k,v in expected.items() if k.endswith('_calls'))


def reject(op):
    try:
        op()
    except ValueError:
        return
    raise AssertionError('invalid input accepted')


def stress():
    rng = np.random.default_rng(20261230)
    h = rng.integers(-8*Q,8*Q+1,(18,WIDTH),dtype=np.int64)
    w = rng.integers(-4*Q,4*Q+1,(HEADS,WIDTH),dtype=np.int64)
    b = rng.integers(-64*Q,64*Q+1,HEADS,dtype=np.int64)
    labels = np.arange(HEADS)%10
    h[:7] = np.array([8*Q,-8*Q,0,Q-1,1-Q,-Q,Q+1])[:,None]
    h[7,0::2],h[7,1::2] = 8*Q,-8*Q
    w[:8] = np.array([4*Q,-4*Q,4*Q,4*Q,Q-1,1-Q,-Q,Q+1])[:,None]
    b[:8] = np.array([64*Q,-64*Q,64*Q,64*Q,Q-1,1-Q,0,0])
    labels[:4] = [9,8,0,9]
    model = NativeHead(w,b,labels)
    result = model(h)
    calls = verify(result,h,w,b,labels)
    check(np.array_equal(result.scores,direct_bigint(h,w,b)))
    check(tuple(result.scores[0,:2]) == (6208*S,-6208*S))
    check(result.prototypes[0] == 0 and labels[0] == 9 and result.predictions[0] == 0)
    check(result.scores[7,6] == 0)
    check(result.counters['carries'] > 0)
    bad = [lambda:model(h[0]),lambda:model(h[:0]),lambda:model(h[:,1:]),
           lambda:model(h.astype(float)), lambda:NativeHead(w,b,np.zeros_like(labels)),
           lambda:NativeHead(w,b,labels+1), lambda:NativeHead(w.T,b,labels),
           lambda:model.predict_xy(np.ones((1,8,2))*1.1),
           lambda:model.predict_xy(np.ones((1,8,2))*np.nan),
           lambda:model.predict_xy(np.ones((1,7,2)))]
    for op in bad:
        reject(op)
    for sign in (-1,1):
        for array,limit in ((h,8*Q),(w,4*Q),(b,64*Q)):
            save = array.flat[0]
            array.flat[0] = sign*(limit+1)
            reject((lambda:model(h)) if array is h else (lambda:NativeHead(w,b,labels)))
            array.flat[0] = save
    return dict(rows=len(h),bigint_scores=result.scores.size,counters=result.counters,
                hia_calls=calls, host_rejections=len(bad)+6,
                min_score=str(int(result.scores.min())),max_score=str(int(result.scores.max())),
                cross_class_tie=dict(first_prototype=0,first_prototype_label=9,lowest_class=0),
                alternating_cancellation=0)


def run(data, checkpoint):
    for name, tag in PINS.items():
        check(old.sha((ENGINE/name).read_bytes())==tag)
    baseline = json.loads((ENGINE/'PAIRED_HIA_CHECK.json').read_text())
    rust = json.loads((ENGINE/'PAIRED_RUST_CHECK.json').read_text())['rust']
    sources = json.loads((ENGINE/'PEN_TEST.json').read_text())['source_hashes']
    for path in ('pen_cell.py','stem.py','hia_theta.py'):
        check(old.sha((ENGINE/path).read_bytes())==sources[path])
    model = old.PenHead.load(checkpoint)
    check(model.digest()==old.HEAD==baseline['checkpoint'] and model.arm=='paired')
    w,b,labels = old.nearest(model.w),old.nearest(model.b),model.labels
    check(np.all(np.diff(labels)>=0))
    native = NativeHead.from_checkpoint(checkpoint)
    xy, target = old.read_rows(data,'test')
    check(len(xy)==3498)
    descriptor = ['paired:q24-input:q48-state:q24-feature:v1','generation:1',
                  *(sources[k] for k in ('stem.py','hia_theta.py','pen_cell.py'))]
    encoder = sha256('/'.join(descriptor).encode()).digest()
    payload = old.head_bytes(encoder,labels,w,b)
    raw = old.nearest(xy)
    out,h,calls = native.predict_xy(xy)
    reference = []
    for part,quant,features in zip(np.array_split(xy,32), np.array_split(raw,32), np.array_split(h,32)):
        check(np.array_equal(features,old.nearest(old.encode(quant/Q,'paired','q48'))))
        reference.append(old.encode(part,'paired'))
        for x,z in zip(quant,features):
            old.append_row(payload,x.ravel(),z)
    check(calls == baseline['native_high_limb_calls'])
    check(old.sha(payload)==baseline['payload_sha256']==rust['fixture_sha256'])
    floating = np.vstack(reference)
    head_calls = verify(out,h,w,b,labels)
    for i in range(0,len(h),128):
        check(np.array_equal(direct_bigint(h[i:i+128],w,b),out.scores[i:i+128]))
    votes = old.sha(out.predictions.tobytes())
    check(votes == old.PRED == baseline['predictions_sha256'] == rust['predictions_sha256'])
    check(np.array_equal(out.predictions,model.logits_h(floating).argmax(1)))
    check(np.array_equal(out.predictions,labels[out.prototypes]))
    winners = bytearray()
    for i,j in enumerate(out.prototypes):
        winners.extend(int(j).to_bytes(2,'big'))
        winners.extend(int(out.scores[i,j]).to_bytes(16,'big',signed=True))
    check(old.sha(winners)==baseline['winning_prototype_and_i128_score_sha256']==
          rust['winning_prototype_and_i128_score_sha256'])
    # Redo the previous proof directly on the HIA readout scores.
    E = np.maximum(np.ceil(floating*Q).astype(np.int64)-h,h-np.floor(floating*Q).astype(np.int64))
    check(E.min()>=0 and E.max()<=1024)
    D = 2*(E@abs(w.T))+(abs(h)+E).sum(1)[:,None]+Q
    lower = (2*out.scores-D)[np.arange(len(h)),out.prototypes]
    upper = np.where(labels != out.predictions[:,None],2*out.scores+D,np.iinfo(np.int64).min)
    margin = lower - upper.max(1)
    check(margin.min()==baseline['margin_numerator_min']>0)
    check(D.max()==baseline['score_bound_numerator_max'])
    return dict(panel=len(h),head_sha256=old.HEAD,payload_sha256=old.sha(payload),
                reference_sha256=PINS,encoder_hia_limb_calls=calls,head_hia_calls=head_calls,
                head_counters=out.counters,checked_scores=out.scores.size,
                checked_class_scores=out.class_scores.size,python_bigint_scores=out.scores.size,
                implementation_sha256={n:old.sha((HERE/n).read_bytes())
                                       for n in ('head.py','batch.c','check.py')},
                all_scores_be_i64_sha256=old.sha(out.scores.astype('>i8').tobytes()),
                class_scores_be_i64_sha256=old.sha(out.class_scores.astype('>i8').tobytes()),
                predictions_sha256=votes,winning_prototype_and_i128_score_sha256=old.sha(winners),
                reference_correct=baseline['correct'],correct=int((target==out.predictions).sum()),
                certified=int(np.sum(margin>0)),min_margin_numerator=int(margin.min()),
                margin_denominator=2*S,score_mismatches=0,decision_flips=0,
                cpu_only=True,training=False,adopted=False,new_examples=0,synthetic=stress())


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
