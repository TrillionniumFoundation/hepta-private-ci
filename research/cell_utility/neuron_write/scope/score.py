"""Group labels and expected edits are available only after query predictions."""
from collections import Counter
import torch

POS = ("registered","rewrite")
KEEP = ("near","similar","random")


def similarity(scores):
    values,rank = scores.topk(2)
    ok = (values[:,0]>=.55)&(values[:,0]-values[:,1]>=.05)
    return torch.where(ok,rank[:,0],-1)


def lookup(raw,chosen,targets):
    out = raw.clone()
    ids = torch.where(chosen>=0)[0]
    word = targets[chosen[ids]]
    out[ids,word] = -torch.inf
    out[ids,word] = torch.maximum(raw[ids,word],out[ids].amax(1)+1)
    return out


def tally(out,original,chosen,kind,case,new,old):
    i = torch.arange(len(case))
    active = chosen>=0
    first = out.argmax(1)
    row = Counter(count=len(case),active=int(active.sum()))
    if kind in POS:
        hit = first==new[case]
        gt = out[i,new[case]]>out[i,old[case]]
        was = original[i,old[case]]>original[i,new[case]]
        right = chosen==case
        row.update(correct=int(right.sum()),hits=int(hit.sum()),conditional=int((hit&right).sum()),
                   better=int(gt.sum()),preferred_old=int(was.sum()),old_hits=int((was&hit).sum()),
                   old_better=int((was & gt).sum()))
    else:
        if kind not in KEEP:
            raise ValueError("wrong group")
        kept = first==original.argmax(1)
        a = original[active].double().log_softmax(1)
        b = out[active].double().log_softmax(1)
        kl = (a.exp()*(a-b)).sum()
        if not torch.equal(original[~active],out[~active]):
            raise ValueError("changed an inactive row")
        row.update(kept=int(kept.sum()),sum_kl=float(kl))
    return row


def qualify(data):
    a,b = data["main"],data["adam"]
    pos = all(a[k]["hits"]>=b[k]["hits"] and a[k]["hits"]>=t*a[k]["count"] for k,t in zip(POS,(.95,.75),strict=True))
    keep = all(a[k]["kept"]>=b[k]["kept"] and a[k]["kept"]>=.95*a[k]["count"]
               and a[k]["sum_kl"]<=.005*a[k]["count"] for k in KEEP)
    return dict(positive=pos,protected=keep,complete=pos and keep)
