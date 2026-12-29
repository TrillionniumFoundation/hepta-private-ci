"""Advisory integer ACT gate. Exact interval test or correlated-feature outer bounds."""
import numpy as np

Q=1<<24
GAP=(Q+24)//25
NO=4
UNSURE=5


def require(ok,why):
    if not ok:
        raise ValueError(why)


def word_interval(a,b):
    require(a.ndim==2 and a.shape[1]==8 and a.shape==b.shape and a.dtype==b.dtype==np.int64
            and (a<=b).all() and (a>=-8*Q).all() and (b<=8*Q).all(),'ordered Q24 words')


def masks(v,available,use_verify):
    require(available.dtype==bool and available.shape==v[:,:4].shape,'mask')
    require(type(use_verify) is bool,'verify switch')
    return (available & (v[:,:4]>0)) if use_verify else available


def nominal(words,available,use_verify):
    word_interval(words,words)
    legal=masks(words,available,use_verify)
    scores=np.where(legal,words[:,4:],-9*Q)
    ordered=np.sort(scores,axis=1)
    margin=ordered[:,-1]-np.maximum(0,ordered[:,-2])
    return np.where(margin>=GAP,np.argmax(scores,axis=1),NO)


def _certify(lo,hi,available,use_verify,contrast=None):
    """0..3 identical proposal, 4 always abstain, 5 cannot certify -> withhold."""
    word_interval(lo,hi)
    always=masks(lo,available,use_verify)
    maybe=masks(hi,available,use_verify)
    left,right=lo[:,4:],hi[:,4:]
    lower=left[:,:,None]-right[:,None,:]
    if contrast is not None:
        require(contrast.shape==lower.shape and contrast.dtype==np.int64,'contrast')
        lower=np.maximum(lower,contrast)
    upper=-np.swapaxes(lower,1,2)
    diagonal=np.eye(4,dtype=bool)[None,:,:]
    worst=np.all(diagonal | ~maybe[:,None,:] | (lower>=GAP),axis=2)
    best=np.all(diagonal | ~always[:,None,:] | (upper>=GAP),axis=2)
    sure=always & (left>=GAP) & worst
    possible=maybe & (right>=GAP) & best
    require((sure.sum(1)<=1).all() and (~sure|possible).all(),'contradictory bounds')
    return np.where(sure.any(1),np.argmax(sure,axis=1),np.where(possible.any(1),UNSURE,NO))


def trunc(x):
    require(x.dtype==np.int64 and (x>np.iinfo(np.int64).min).all(),'int64 accumulator')
    return np.sign(x)*(np.abs(x)//Q)


def score_box(words,radius):
    word_interval(words,words)
    require(type(radius) is int and 0<=radius<=8*Q,'score radius')
    return words-radius,words+radius


def activation_box(acc,weight,radius):
    """Assumes a fixed quantized head and independent perturbations of the nonbias input words."""
    require(type(radius) is int and 0<=radius<=Q,'activation radius')
    require(acc.ndim==weight.ndim==2 and acc.shape[1]==weight.shape[0]==8
            and 1<=weight.shape[1]<=4096 and acc.dtype==weight.dtype==np.int64
            and (weight>=-8*Q).all() and (weight<=8*Q).all(),'activation domain')
    # Guard intermediate int64 sums before forming array differences.
    bound=radius*int(np.max(np.abs(weight).sum(axis=1)))
    peak=max(abs(int(acc.min())),abs(int(acc.max())))
    require(2*(peak+bound)+2*Q<2**63,'difference overflow')
    span=np.abs(weight).sum(axis=1)*radius
    lo,hi=trunc(acc-span),trunc(acc+span)
    w=weight[4:]
    contrast_norm=np.abs(w[:,None,:]-w[None,:,:]).sum(axis=2)
    joint=acc[:,4:,None]-acc[:,None,4:]-radius*contrast_norm
    # Q*trunc0(S/Q)-S is in [1-Q,0] for S>=0 and in [0,Q-1] for S<=0.
    hi_num=(acc+span)[:,4:,None]
    lo_num=(acc-span)[:,None,4:]
    loss=(Q-1)*((hi_num>0).astype(np.int64)+(lo_num<0).astype(np.int64))
    lower=(joint-loss+Q-1)//Q
    return lo,hi,lower


def guarded(scores,available,*,use_verify,radius):
    """Fail closed for the independent score-word contract."""
    lo,hi=score_box(scores,radius)
    result=certify(lo,hi,available,use_verify)
    return np.minimum(NO,result)



def certify(lo,hi,available,use_verify):
    """Exact stability for independent closed integer intervals on the eight scores."""
    return _certify(lo,hi,available,use_verify)


def certify_activation(acc,weight,available,use_verify,radius):
    """Conditional on a correct untruncated accumulator. Use gated_hidden with raw inputs."""
    lo,hi,joint=activation_box(acc,weight,radius)
    return _certify(lo,hi,available,use_verify,joint)


def gated_hidden(hidden,head,available,*,use_verify,radius):
    """Integer Q24 nonbias hidden states and eight quantized rows with a final bias column."""
    require(type(radius) is int and 0<=radius<=Q,'activation radius')
    require(hidden.ndim==head.ndim==2 and 1<=hidden.shape[1]<=4096
            and head.shape==(8,hidden.shape[1]+1) and hidden.shape[0]>0
            and hidden.dtype==head.dtype==np.int64
            and (hidden>=-8*Q+radius).all() and (hidden<=8*Q-radius).all()
            and (head>=-8*Q).all() and (head<=8*Q).all(),'hidden inputs')
    weight=head[:,:-1]
    bound=8*Q*int(np.abs(weight).sum(1).max())+Q*int(np.abs(head[:,-1]).max())
    require(2*bound+2*Q<2**63,'dot product overflow')
    acc=hidden@weight.T+Q*head[:,-1]
    verdict=certify_activation(acc,weight,available,use_verify,radius)
    return np.minimum(NO,verdict)


def nearest_even_bound(hidden_l1,weight):
    """Q24 outward bound on the exact real dot product relative to the HIA integer score.

    Assumes a final key equal to +1 for the bias and unquantized data rounding to
    the supplied weights and indicated hidden norms. No float-backend error included.
    """
    require(weight.ndim==2 and weight.shape[0]==8 and 1<=weight.shape[1]<=4096
            and weight.dtype==np.int64 and (weight>=-8*Q).all() and (weight<=8*Q).all()
            and hidden_l1.dtype==np.int64 and hidden_l1.ndim==1 and (hidden_l1>=0).all()
            and (hidden_l1<=weight.shape[1]*8*Q).all(),'norm domain')
    combined=hidden_l1[:,None]+np.abs(weight).sum(1)
    numerator=2*combined+weight.shape[1]+6*Q
    return (numerator+4*Q-1)//(4*Q)


L=1<<16


def residual_ceil(head):
    """Upper endpoints of actual rounding residuals, in 2^(-16) subwords."""
    require(head.ndim==2 and head.shape[0]==8 and 2<=head.shape[1]<=4097
            and head.dtype==np.float32 and np.isfinite(head).all() and np.max(abs(head))<=8,
            'fixed FP32 head')
    scaled=head.astype(np.float64)*Q
    return np.ceil(abs(scaled-np.rint(scaled))*L).astype(np.int64)


def fixed_head_bound(hidden_l1,weighted_l1,head):
    """Outward bound using per-column upper bounds on the frozen FP32 head's quantization error."""
    bins=residual_ceil(head)
    weight=np.rint(head[:,:-1].astype(np.float64)*Q).astype(np.int64)
    coarse=nearest_even_bound(hidden_l1,weight)
    require(weighted_l1.dtype==np.int64 and weighted_l1.shape==coarse.shape
            and (weighted_l1>=0).all() and (weighted_l1<=hidden_l1[:,None]*(L//2)).all(),
            'residual statistic')
    num=(2*weighted_l1+2*Q*bins[:,-1]+L*np.abs(weight).sum(1)
         +bins[:,:-1].sum(1)+2*Q*L)
    bound=(num+2*Q*L-1)//(2*Q*L)
    require((bound<=coarse).all(),'coarse residual bound')
    return bound
