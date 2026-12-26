"""Control only the energy used for the ridge scale; do not center model inputs."""
import numpy as np


def energy(x):
    if x.ndim!=2 or not np.isfinite(x).all() or not x.size:
        raise ValueError("design")
    scale = np.sum(x*x)
    centered = x-x.mean(axis=0)
    spread = np.sum(centered*centered)
    if not 0<spread<=scale*(1+1.e-10):
        raise ValueError("constant keys")
    return scale,spread


def solution(x,h,y,vectors):
    scale = np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1e-5)
    a = x/scale
    _,spread = energy(a)
    c = vectors-vectors.mean(axis=1,keepdims=True)
    labels = np.eye(c.shape[1])[y]
    t = 4*(labels-labels.mean(axis=1,keepdims=True))-h@c/scale
    z = np.linalg.solve(a.T@a+(.01*spread/a.shape[1])*np.eye(a.shape[1]),a.T@t)
    r = z@np.linalg.pinv(c,rcond=1e-12)
    if np.max(np.abs(r@c-z))>=1.e-7:
        raise ValueError("failed lift")
    return r


def counts(p,y,groups):
    # -1 marks an out-of-menu token, distinct from reply (0) and a tool (>0).
    if not len(y) or p.shape!=y.shape or y.shape!=groups.shape:
        raise ValueError("empty or misaligned")
    good = p==y
    reply = y==0
    asked = y>0
    tools = p>0
    report = dict(rows=len(y),trials=len(set(groups)),correct=int(good.sum()),
                  exact=int(np.sum(np.bincount(np.unique(groups,return_inverse=True)[1],weights=~good)==0)),
                  replies=int(np.sum(good & reply)),selected=int(np.sum(good & asked)),
                  tools=int(asked.sum()),wrong=int(np.sum(asked & tools & ~good)),
                  false_call=int(np.sum(reply & tools)),missed=int(np.sum(asked & (p==0))),
                  invalid_reply=int(np.sum(reply & (p<0))),invalid_tool=int(np.sum(asked & (p<0))))
    if (report["selected"]+report["wrong"]+report["missed"]+report["invalid_tool"]!=report["tools"] or
        report["correct"]+report["false_call"]+report["wrong"]+report["missed"]+
            report["invalid_reply"]+report["invalid_tool"]!=len(y)):
        raise ValueError("action conservation")
    return report
