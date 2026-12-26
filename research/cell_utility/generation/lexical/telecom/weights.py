"""Convex one-dimensional fits. Held observations cannot enter the calibration."""
import numpy as np

from ...data import require

PENALTY = .005


def sample_weights(rows,events,size):
    task = np.array([rows[i].task for i in events])
    teacher = np.array([rows[i].teacher for i in events])
    require(np.all(np.isin(teacher,(0,1))),"demonstrations only")
    groups,ix = np.unique(2*task+teacher,return_inverse=True)
    total = np.bincount(ix,weights=size)
    n = len(np.unique(task))
    multiplicity = np.bincount(groups//2)[task]
    w = 1./(n*multiplicity*total[ix])
    require(abs(w@size-1)<1.e-10,"paired mass")
    return w


def text_weight(delta,w,center=.5,penalty=0.):
    """delta is log(M/K). The ratio is bounded inside the unit interval."""
    if not len(w) or np.all(delta==0):
        return float(center)
    sign = delta>=0.
    e = np.exp(-np.abs(delta))
    numerator = np.sign(delta)*(-np.expm1(-np.abs(delta)))
    def derivative(a):
        denom = np.where(sign,a+(1.-a)*e,(1.-a)+a*e)
        return -(w@(numerator/np.maximum(denom,1.e-300)))/np.log(2.)+2*penalty*(a-center)
    if derivative(0.)>=0.:
        return 0.
    if derivative(1.)<=0.:
        return 1.
    lo,hi = 0.,1.
    for _ in range(55):
        mid = (lo+hi)*.5
        if derivative(mid)>0.:
            hi = mid
        else:
            lo = mid
    return (lo+hi)*.5


def decision_weight(advantage,norm,w,center=.5,penalty=0.):
    denom = w@norm+penalty
    return float(np.clip((w@advantage+penalty*center)/denom,0.,1.)) if denom else float(center)


def action_terms(ridge,neural,y):
    delta = neural-ridge
    observed = np.zeros(len(y))
    known = y>=0
    observed[known] = delta[np.flatnonzero(known),y[known]]
    return observed-(delta*ridge).sum(1),(delta*delta).sum(1)


def lexical_groups(text,state,gate):
    return np.where(text.offset==0,0,1+2*state[text.events[text.message],0].astype(int)+(gate>=.5))


def fit(rows,data,text,logkn,lognet,gate,ridge,net):
    tw = sample_weights(rows,text.events[text.message],text.length)
    aw = sample_weights(rows,data.actions.numpy(),np.ones(len(data.actions)))
    state = data.x.numpy()
    tg = lexical_groups(text,state,gate)
    ag = state[data.actions.numpy(),0].astype(int)
    delta = lognet-logkn
    gain,norm = action_terms(ridge,net,data.labels.numpy())
    a = text_weight(delta,tw)
    b = decision_weight(gain,norm,aw)
    words,calls = [],[]
    for j in range(5):
        ix = tg==j
        words.append(text_weight(delta[ix],tw[ix],a,PENALTY))
    for j in range(2):
        ix = ag==j
        calls.append(decision_weight(gain[ix],norm[ix],aw[ix],b,PENALTY))
    return dict(text=a,action=b,text_groups=words,action_groups=calls,
                blocks=np.bincount(tg,minlength=5).tolist(),
                actions=np.bincount(ag,minlength=2).tolist())


def blend_logp(base,model,alpha):
    alpha = np.broadcast_to(np.asarray(alpha),base.shape)
    require(np.all((alpha>=0.)&(alpha<=1.)),"probability mixture")
    def log(x):
        return np.log(x,where=x>0.,out=np.full_like(base,-np.inf))
    return np.logaddexp(log(1.-alpha)+base,log(alpha)+model)
