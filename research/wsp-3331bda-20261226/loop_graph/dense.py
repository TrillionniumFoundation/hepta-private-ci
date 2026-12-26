"""Independent batched NumPy execution and one-coordinate reverse-mode BPTT."""
from source import np, NET


def rounded(weights, store, compute):
    result = {}
    with np.errstate(over='raise',invalid='raise'):
        for k, w in weights.items():
            if store=='bf16':
                bits = w.astype(np.float32).view(np.uint32)
                low_bit = (bits >> 16) & 1
                q = ((bits + np.uint32(32767) + low_bit) >> 16) << 16
                arr = q.view(np.float32)
            else:
                arr = w.astype(store)
            result[k] = arr.astype(compute)
    return result


def heads(x,count):
    b,t,d = x.shape
    return x.reshape(b,t,count,d//count).transpose(0,2,1,3)


def merge(x):
    return x.transpose(0,2,1,3).reshape(x.shape[0], x.shape[2], -1)


def run(task, params, tokens, labels=None, coordinate=None):
    """Dense scores or scalar mean squared label error and gradient.

    The two selected checkpoints use one head width per layer. All sequences
    in a batch have equal lengths. This is not a generic autoregressive runner.
    """
    cfg = NET[task]['cfg']
    words = np.asarray(tokens, dtype=np.int64)
    assert words.ndim==3 and words.shape[2]==3
    batch,n,_ = words.shape
    dtype = params['out.W'].dtype
    if coordinate:
        assert labels is not None and dtype==np.float64
    tape = []
    h = np.zeros((batch,n,cfg['d_model']),dtype=dtype)
    with np.errstate(over='raise',invalid='raise',divide='raise',under='ignore'):
        for f,name in enumerate(cfg['fields']):
            h += params['emb.'+name][words[:,:,f]]
        for _ in range(n):
            for index,spec in enumerate(cfg['layers']):
                count = len(spec)
                width = spec[0][0]
                assert all(dk==dv==width for dk,dv in spec)
                root = f'L{index}.'
                w = {k:params[root+k] for k in ('Wq','Wk','Wv','Wo','W1','W2','b1','b2')}
                q,k,v = [heads(h @ w[mat],count) for mat in ('Wq','Wk','Wv')]
                scale = np.asarray(width**.5,dtype=dtype)
                affinity = (q @ k.swapaxes(-1,-2))/scale
                p = np.exp(affinity - affinity.max(axis=-1,keepdims=True))
                p /= p.sum(axis=-1,keepdims=True)
                first = h + merge(p @ v) @ w['Wo']
                response = np.maximum(first @ w['W1'] + w['b1'], 0)
                h = first + response @ w['W2'] + w['b2']
                if coordinate:
                    tape.append((index,w,q,k,v,p,first,response,scale))
        logits = h[:,-1] @ params['out.W'] + params['out.b']
    if not np.isfinite(logits).all():
        raise FloatingPointError
    assert logits.dtype == dtype
    if labels is None:
        return logits
    prediction = (logits[:,1]-logits[:,0]+1)/2
    diff = prediction - np.asarray(labels)
    loss = float(np.mean(diff**2))
    if coordinate is None:
        return loss,prediction

    # Seed only the two scored output classes; a weight can contribute to
    # the objective every time the shared recurrent block is used.
    dh = np.zeros_like(h)
    dh[:,-1] = diff[:,None]/batch * (params['out.W'][:,1]-params['out.W'][:,0])
    layer, matrix, row, col = coordinate
    total = 0.
    while tape:
        index,w,q,k,v,p,first,response,scale = tape.pop()
        pre = (dh @ w['W2'].T) * (response > 0)
        if layer == index:
            assert matrix in ('W1','W2')
            total += float(np.sum(response[:,:,row]*dh[:,:,col] if matrix=='W2'
                                  else first[:,:,row]*pre[:,:,col]))
        skip = dh + pre @ w['W1'].T
        dy = heads(skip @ w['Wo'].T,p.shape[1])
        dp = dy @ v.swapaxes(-1,-2)
        ds = p*(dp-(p*dp).sum(axis=-1,keepdims=True))/scale
        dq = ds @ k
        dk = ds.swapaxes(-1,-2) @ q
        dv = p.swapaxes(-1,-2) @ dy
        dh = skip + merge(dq) @ w['Wq'].T + merge(dk) @ w['Wk'].T + merge(dv) @ w['Wv'].T
    return loss, prediction, total
