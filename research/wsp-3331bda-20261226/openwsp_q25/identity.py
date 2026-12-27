"""Compare only identical batch layouts when judging terminal-layer caching."""
from model import *
def twin(net,texts,z):
    a=net.last(texts)
    b=net.logits(z)
    assert a.shape==b.shape and len(texts)==len(a)
    return dict(n=len(texts),equal=digest(a)==digest(b),gap=float((a-b).abs().max()),
          different=int((a.argmax(1)!=b.argmax(1)).sum()),full=digest(a),replay=digest(b))
def identity():
    m=Net()
    t=['A word to test','The next token in an unrelated sentence is','An ordinary phrase.']
    a=m.extract(t)
    z=m.extract(t[:1])
    v=m.sample(a,t[0])
    assert v==json.loads(Path('smoke.json').read_bytes())['sample']
    d=dict(same_batch=twin(m,t,a),single=twin(m,t[:1],z),mixed=v)
    b=m.batch(t)
    with torch.no_grad():
        f=m.net(**b,use_cache=False,logits_to_keep=1,position_ids=(b['attention_mask'].cumsum(-1)-1).clamp_min(0)).logits[:,-1].float()
        d['explicit_position_single_gap']=float((f[0]-m.last(t[:1])[0]).abs().max())
    p=m.proposed(np.ones((m.d,1))*.0002,np.ones((1,m.h)),1.)
    with m.apply(p):d['edited']=twin(m,t,a)
    assert d['same_batch']==twin(m,t,a)
    d['meta']=m.meta
    store('alignment.json',pack(d))
    print(pack(d).decode())
if __name__=='__main__':identity()
