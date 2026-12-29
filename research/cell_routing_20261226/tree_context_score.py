"""Causal scoring for request-boundary and continuation ablations."""
import numpy as np
from suffix_inputs import check,sha
from suffix_train import EOS
from tree_mix import initial,laws,consume,combine
from tree_context import lookup,ARMS,MODELS,BOS,MASK11


def start(n,k):
    init = initial(k)
    return dict(old=np.tile(init[0],(n,1)),d=np.tile(init[-1],(n,1)),
                source=np.full((n,len(MODELS),3),1./3),
                outer=np.tile([.75,.25],(n,2,1)))


def advance(banks,tables,h,j,state,observed=None,arm=None):
    n = len(h)
    predict = np.zeros((n,len(ARMS),30))
    # Training never reads a prefix here. State at j includes exactly j symbols.
    if arm in (None,0,1,7,8):
        v = laws(banks,h,j)
        predict[:,0] = combine(state["old"],v)
        predict[:,1] = combine(state["d"],v)
    if arm not in (0,1):
        cells = np.stack([lookup(t,h,j) for t in tables],axis=2)
        predict[:,2:7] = np.einsum("nms,nmsy->nmy",state["source"],cells)
        pair = state["outer"]
        predict[:,7:9] = (pair[:,:,0,None]*predict[:,5:7]+
                           pair[:,:,1,None]*predict[:,1:2])
    if arm is None:
        y = observed
        check(y is not None and predict.min()>0 and
              abs(predict.sum(axis=-1)-1).max()<1e-10,"next symbol")
    else:
        check(observed is None and predict[:,arm].min()>0,"free generation")
        y = predict[:,arm].argmax(axis=1)
    rows = np.arange(n)
    if arm in (None,0,1,7,8):
        ev = v[rows,:,y]
        priors = initial(len(banks))
        state["old"] = consume(state["old"],ev,priors[0],False)
        state["d"] = consume(state["d"],ev,priors[-1],True)
    if arm not in (0,1):
        post = state["source"]*cells[rows,:,:,y]
        state["source"] = post/post.sum(axis=2,keepdims=True)
        if arm in (None,7,8):
            scores = predict[rows,:,y]
            pair[:,:,0] *= scores[:,5:7]
            pair[:,:,1] *= scores[:,1:2]
            state["outer"] = pair/pair.sum(axis=2,keepdims=True)
    return y,predict


def generate(banks,tables,h,w,arm):
    w = {k:v.copy() for k,v in w.items()}
    h = h.copy()
    out = np.full((8,len(h)),EOS,dtype=np.int64)
    alive = np.ones(len(h),dtype=bool)
    for j in range(8):
        i, = np.nonzero(alive)
        if not len(i):
            break
        sub = {k:v[i] for k,v in w.items()}
        y,_ = advance(banks,tables,h[i],8+j,sub,arm=arm)
        for key,v in sub.items():
            w[key][i] = v
        out[j,i] = y
        h[i] = ((h[i]<<5)|y)&MASK11
        alive[i] = y!=EOS
    return out


def run(banks,tables,truth,lengths):
    n = len(lengths)
    check(truth.shape[1]==n and lengths.min()>=17,"shape")
    state = start(n,len(banks))
    h = np.full(n,BOS,dtype=np.int64)
    r = np.zeros((n,len(ARMS),7))
    residual = 0.
    bound = -np.inf
    outputs = {}
    for j,token in enumerate(truth):
        if j==8:
            for a,name in enumerate(ARMS):
                pred = generate(banks,tables,h,state,a)
                match = pred==truth[8:16]
                r[:,a,3] = match.mean(axis=0)
                r[:,a,4] = match.all(axis=0)
                outputs[name] = sha(pred.astype("u1").tobytes())
        i, = np.nonzero(lengths>j)
        sub = {key:v[i] for key,v in state.items()}
        y,p = advance(banks,tables,h[i],j,sub,observed=token[i])
        true = p[np.arange(len(i)),:,y]
        loss = -np.log(true)
        r[i,:,0] += loss
        r[i,:,1] += (p*p).sum(axis=-1)+1.-2*true
        r[i,:,2] += p.argmax(axis=-1)==y[:,None]
        r[i,:,5 if j<6 else 6] += loss
        a = r[i,5:7,0]-np.log(.75)
        b = r[i,1:2,0]-np.log(.25)
        actual = r[i,7:9,0]
        residual = max(residual,float(np.max(abs(actual+np.logaddexp(-a,-b)))))
        bound = max(bound,float(np.max(actual-np.minimum(a,b))))
        for key,v in sub.items():
            state[key][i] = v
        h[i] = ((h[i]<<5)|y)&MASK11
    check(residual<1e-9 and bound<=1e-9,"mixture proof")
    r[:,:,:3] /= lengths[:,None,None]
    r[:,:,5] /= 6.
    r[:,:,6] /= (lengths[:,None]-6)
    check(np.isfinite(r).all() and r.min()>-1.e-10,"finite")
    return r,outputs,dict(max_prefix_residual=residual,max_excess=bound)
