"""Fixed Q24 codecs and readout. No corpus, test labels, examples or threshold fitting."""
import numpy as np

N = 733
Q = 1 << 24
UNIT = Q // 4096
WIDTHS = (40,128,256,512)
OVERFLOW = 4095
CODECS = ('bucket','sparse')


def require(condition,message):
    if not condition:
        raise ValueError(message)


def timed(events):
    seq = tuple((i,t) for i,t in events)
    require(all(type(i) is int and type(t) is int and 0<=i<N and 0<=t<3 for i,t in seq),
            'bad timed address')
    require(tuple(sorted(set(seq)))==seq,'noncanonical address set')
    return seq


def evidence(events,weights):
    a = np.zeros((4,4),dtype='<f4')
    for i,t in events:
        a[t] += weights[i]
    return a


def pack(events,weights,width,kind):
    seq = timed(events)
    require(width in WIDTHS and kind in CODECS,'unsupported encoding')
    # One half-unit of domain evidence maps to 1/16384 in the first 12 words.
    encoded = np.zeros(width,dtype='<i8')
    encoded[:12] = evidence(seq,weights)[:3].reshape(-1)*(Q//8192)
    slots = encoded[12:]
    ids = [3*i+t for i,t in seq]
    if kind=='sparse':
        if len(ids)>len(slots):
            slots[0] = OVERFLOW*UNIT
        else:
            slots[:len(ids)] = (1+np.asarray(ids,dtype=np.int64))*UNIT
    else:
        for address in ids:
            slots[address%len(slots)] += UNIT
    require(np.abs(encoded).max()<=Q,'out of Q24 range')
    return encoded


def head(code):
    require(isinstance(code,np.ndarray) and code.shape in [(d,) for d in WIDTHS]
            and code.dtype==np.dtype('<i8') and np.all((code>=-Q)&(code<=Q)),'word range')
    require((code[:12]%(Q//16384)==0).all(),'misaligned evidence')
    a = np.zeros((4,4),dtype='<f4')
    a[:3] = code[:12].reshape(3,4)/(Q//8192)
    return a


def unpack_sparse(code,weights):
    raw = head(code)
    slots = code[12:]
    require((slots%UNIT==0).all(),'misaligned address')
    words = (slots//UNIT).tolist()
    if words[0]==OVERFLOW:
        require(not any(words[1:]),'bad overflow')
        return None,raw
    used = words.index(0) if 0 in words else len(words)
    require(not any(words[used:]),'interrupted support')
    seq = timed(divmod(j-1,3) for j in words[:used])
    require(np.array_equal(evidence(seq,weights),raw),'inconsistent evidence')
    return seq,raw


def authored(vocab,writes,decoded):
    """Derived once per frozen program. Values come from the actual edited drive."""
    require(len(vocab)==N and len(set(vocab))==N and writes.shape==(61,N,4)
            and decoded.shape==(N,4) and np.array_equal(writes.sum(0),decoded)
            and np.isin(decoded,[-6,-3,0,.5,1,1.5,2]).all(),'wrong field')
    # Positive writers at step 1..60 encode intent provenance. The domain seed
    # has no intent. Membership is indexed by the domain of the live coefficient.
    positive = [[frozenset((np.flatnonzero(writes[1:,i,c]>0)+1).tolist())
                 for c in range(4)] for i in range(N)]
    weak = (decoded==.5)&np.array([' ' not in phrase for phrase in vocab])[:,None]
    return positive,weak


def rows(seq,weights,meta,allow_support=True):
    """One Q24-friendly gate per matched identity and domain."""
    positive,weak = meta
    out = np.zeros((len(seq),4),dtype='<f4')
    for j,(i,t) in enumerate(seq):
        out[j] = weights[i]
        for c in np.flatnonzero(weak[i]):
            supported = allow_support and any(k!=i and weights[k,c]>0 and positive[i][c]&positive[k][c]
                            for k,_ in seq)
            if not supported:
                out[j,c] = 0
    return out


def variants(code,weights,meta):
    """Sparse route, unchanged coefficient sum, aggregate-only ablation."""
    seq,raw = unpack_sparse(code,weights)
    aggregate = np.where(raw==.5,0,raw)
    if seq is None:
        return raw,raw,aggregate,raw
    routed = np.zeros_like(raw)
    for (_,t),values in zip(seq,rows(seq,weights,meta),strict=True):
        routed[t] += values
    static = np.zeros_like(raw)
    for (_,t),values in zip(seq,rows(seq,weights,meta,False),strict=True):
        static[t] += values
    return raw,routed,aggregate,static
