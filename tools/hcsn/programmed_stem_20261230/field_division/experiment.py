"""Known panels under declared sensor changes. No training or privileged actions."""
import sys,json
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import division as V
from division import D,Q,check
from optical_transfer import inputs as I


def leaders(z):
    return np.where((z==z.max(1,keepdims=True)).sum(1)==1,z.argmax(1),-1)


def refscore(x,head):
    _,w,y = head
    z = V.quant(D.field(x,'full'))@w.T
    return np.stack([z[:,y==d].max(1) for d in range(10)],axis=1)


def stream(raw,kind):
    if kind=='pen':
        return D.pen(raw),D.pen(raw[:,:,::-1]),V.PEN_XY
    return D.optical(raw),D.optical(raw.transpose(0,2,1)),V.IMAGE_T


def block(raw,kind,head):
    normal,swapped,r = stream(raw,kind)
    x,bad = V.fixed_input(normal),V.fixed_input(swapped)
    check(np.array_equal(bad,x@V.maps()[r].T),'registered sensor transform')
    pin = head[0]
    old = [0]*8
    typed = [r]*8
    original = V.replay(x,old,pin)
    z = {'native_f64_input':refscore(normal,head),'parent':V.score(original,head)}
    check(np.array_equal(z['parent'],refscore(x/Q,head)),'upstream reference')
    z['old_after_division'] = V.score(V.replay(x,old,pin,3),head)
    for mask,name in [(-1,'raw_swap'),(0,'undifferentiated'),(1,'pen_edit'),
                      (2,'image_edit'),(3,'both')]:
        z[name] = V.score(V.replay(bad,typed,pin,mask),head)
    z['false_metadata'] = V.score(V.replay(x,typed,pin,3),head)
    # Combined per-token protocol, typed AFTER feature extraction.
    seen = [0,r,0,r,r,0,r,0]
    trace = np.where(np.array(seen)[None,:,None]!=0,bad,x)
    live = V.initial(len(x),pin)
    for i,tag in enumerate(seen):
        if i==1:
            live = V.migrate(live,1<<(r-1),pin)
        if i==4:
            live = V.migrate(live,3,pin)
        live = V.step(live,trace[:,i],tag)
    z['mixed_transactions'] = V.score(live,head)
    for a,b in zip(V.packed(live),V.packed(original),strict=True):
        check(np.array_equal(a,b),'terminal states')
    check(np.array_equal(V.encode(live),V.encode(original)),'pre-head embedding')
    if kind=='pen':
        # The tangents span a token boundary. Swapping raw coordinates on selected
        # tokens before taking differences is outside the proved representation.
        broken = np.where(np.array(seen)[None,:,None]!=0,raw[:,:,::-1],raw)
        z['raw_axes_change_midstroke'] = V.score(V.replay(
            V.fixed_input(D.pen(broken)),seen,pin,3),head)
    for i in (0,1):
        # Remove one controller's input contribution but leave every dynamic
        # coordinate live. Explicit resampling here is solely for the ablation.
        ctrl = V.router(3)[i,0]
        partial = np.rint((x @ ctrl.T)/Q).astype('i8')
        z['route_'+str(i)+'_alone'] = V.score(V.replay(partial,old,pin),head)
    matching,other = (('pen_edit','image_edit') if r==V.PEN_XY else ('image_edit','pen_edit'))
    check(all(np.array_equal(z[k],z['parent']) for k in
          ('both',matching,'old_after_division','mixed_transactions')),'corrected scores')
    check(all(np.array_equal(z[k],z['raw_swap']) for k in
          ('undifferentiated',other,'false_metadata')),'unrepaired scores')
    return z


def describe(values,labels):
    truth = labels()
    p = leaders(values['parent'])
    q = leaders(values['raw_swap'])
    out = {}
    for name,s in values.items():
        v = leaders(s)
        correct = v==truth
        out[name] = dict(correct=int(correct.sum()),rejected=int((v<0).sum()),
            by_digit=np.bincount(truth[correct],minlength=10).tolist(),
            gain_vs_swap=int((correct & (q!=truth)).sum()),
            loss_vs_swap=int((~correct & (q==truth)).sum()),
            damaged_old=int((~correct & (p==truth)).sum()),
            changed_predictions=int((p!=v).sum()),
            changed_score_rows=int((s!=values['parent']).any(1).sum()),
            scores=V.sha(s.tobytes()),decision=V.sha(v.astype('i1').tobytes()))
    return dict(n=len(truth),truth_counts=np.bincount(truth,minlength=10).tolist(),tests=out)


def run(data,weights):
    heads = V.heads(weights)
    result = {}
    for name,h in heads.items():
        if name=='pen':
            pin = V.sha((data/'pendigits.tes').read_bytes())
            check(pin==V.pins['data/pendigits.tes'],'UCI source')
            obs,y = D.pen_cell.read_rows(data,'test')
            labels = lambda:y
        else:
            image,get_y,pin = I.qmnist(data)
            obs = I.project(image,I.G.target(),'height')
            labels = lambda:get_y()[0]
        tables = {}
        for i in range(0,len(obs),256):
            for k,v in block(obs[i:i+256],name,h).items():
                tables.setdefault(k,[]).append(v)
        record = describe({k:np.vstack(v) for k,v in tables.items()},labels)
        result[name] = dict(source=pin,head=h[0],**record)
        print(name,{k:v['correct'] for k,v in record['tests'].items()},flush=True)
    return dict(reused=True,actions=0,authority='DENY_ALL',panels=result,
                weights=V.sha((HERE/'WEIGHTS.json').read_bytes()))


if __name__ == '__main__':
    data = run(Path(sys.argv[1]),Path(sys.argv[2]))
    with Path(sys.argv[3]).open('x') as out:
        json.dump(data,out,sort_keys=True,indent=1)
        out.write('\n')
