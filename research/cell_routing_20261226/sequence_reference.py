"""Scalar reference and an independent automatic derivative of the true NLL."""
import math
from sequence_cell import MODEL,V,W,EMBED,BOS,JOINT,HEAD,GENERATE,need


def scalar(raw,op,records,rate=0.,context=(0,BOS,BOS)):
    state = list(MODEL.unpack(raw))
    events = []
    lang,older,recent = context
    for event in records:
        if op!=GENERATE:
            lang,older,recent,y = event
        groups = (W*recent,W*older,W*(V+lang))
        a,b,c = groups
        z = [state[a+j]+.5*state[b+j]+state[c+j] for j in range(W)]
        h = [x/(1+x*x) for x in z]
        v = [state[k:k+W+1] for k in range(EMBED,len(state),W+1)]
        s = []
        for w in v:
            value = w[-1]
            for j in range(W):
                value += w[j]*h[j]
            s.append(value)
        masses = [x*x+1/16 for x in s]
        total = 0.
        for x in masses:
            total += x
        if op==GENERATE:
            y = 0
            r = masses[0]
            while y<V-1 and r<=event*total:
                y += 1
                r += masses[y]
            older,recent = (BOS if y==BOS else recent),y
        prob = masses[y]/total
        events.append((y,prob,-math.log(prob)))
        if op in (JOINT,HEAD):
            error = [2*x/total-(2*x/masses[y] if i==y else 0.) for i,x in enumerate(s)]
            for i,e in enumerate(error):
                idx = EMBED+i*(W+1)
                for j,x in enumerate(h+[1.]):
                    state[idx+j] -= rate*e*x
            if op==JOINT:
                for j,x in enumerate(z):
                    d = 0.
                    for i,e in enumerate(error):
                        d += e*v[i][j]
                    scale = (1-x*x)/((1+x*x)*(1+x*x))
                    g = rate*(d*scale)
                    for idx,factor in zip(groups,[1.,.5,1.],strict=True):
                        state[idx+j] -= factor*g
    return MODEL.pack(*state),events


def autograd(raw,op,rows,lr):
    import torch
    state = torch.tensor(MODEL.unpack(raw),dtype=torch.double,requires_grad=True)
    events = []
    for lang,b,a,y in rows:
        embedding = state[:EMBED].view(-1,W)
        layer = state[EMBED:].view(V,W+1)
        z = embedding[a]+embedding[b]*.5+embedding[V+lang]
        h = z/(1+z.square())
        value = torch.mv(layer[:,:-1],h)+layer[:,-1]
        mass = value.square()+.0625
        p = mass[y]/mass.sum()
        loss = -p.log()
        events.append((y,p.item(),loss.item()))
        g, = torch.autograd.grad(loss,state)
        if op==HEAD:
            g[:EMBED].zero_()
        with torch.no_grad():
            state.sub_(lr*g)
    return MODEL.pack(*state.tolist()),events


def compare(first,second):
    a,p = first
    b,q = second
    need([v[0] for v in p]==[v[0] for v in q],"labels")
    def gap(x,y):
        delta = [abs(t-u) for t,u in zip(x,y,strict=True)]
        need(all(math.isfinite(t) for t in delta),"finite")
        return max(delta)
    return dict(state=gap(MODEL.unpack(a),MODEL.unpack(b)),
                probability=gap([r[1] for r in p],[r[1] for r in q]),
                nll=gap([r[2] for r in p],[r[2] for r in q]))
