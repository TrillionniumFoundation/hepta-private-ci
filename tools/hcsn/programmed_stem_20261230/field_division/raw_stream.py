"""Exact pre-fusion for binary64 and axis correction before differencing."""
import json,sys
from pathlib import Path
from dataclasses import dataclass,replace
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from experiment import V,D,I,check,refscore,stream,leaders


@dataclass(frozen=True)
class Raw:
    cell: V.State
    previous: object = None


def raw_step(state,xy,role):
    """Route only the physical coordinate pair before constructing any derivatives."""
    check(type(role) is int and role in (V.LEGACY,V.PEN_XY),'raw pen field')
    check(xy.dtype==np.dtype('f8') and xy.ndim==2 and xy.shape[1]==2 and
          len(xy)==len(state.cell.prior),'coordinates')
    x = V.compiled(state.cell.w,role,np.pad(xy,((0,0),(0,14))))[:,:2]
    v = np.zeros_like(x) if state.previous is None else .5*(x-state.previous)
    tangent = v/np.sqrt(np.sum(v*v,axis=1,keepdims=True)+.01)
    diag = x @ np.array([[.5,.5],[.5,-.5]])
    event = np.pad(np.concatenate([x,v,diag,.7*tangent],axis=1),((0,0),(0,8)))
    canonical = event if state.cell.profile=='f64' else np.rint(event*V.Q).astype('i8')
    # This feature block has already been corrected. Use the identity role here.
    cell = V.step(state.cell,canonical,V.LEGACY)
    return Raw(replace(cell,seen=cell.seen|{role}),V.freeze(x))


def run_raw(observed,roles,pin,profile):
    obj = Raw(V.initial(len(observed),pin,profile=profile))
    for j,role in enumerate(roles):
        if j==1:
            obj = replace(obj,cell=V.migrate(obj.cell,1,pin))
        if j==4:
            obj = replace(obj,cell=V.migrate(obj.cell,3,pin))
        obj = raw_step(obj,observed[:,j],role)
    return obj.cell


def block(raw,kind,head):
    x,bad,r = stream(raw,kind)
    w = V.router(3)
    plain = refscore(x,head)
    full = V.replay(bad,[r]*8,head[0],3,profile='f64')
    check(np.array_equal(V.encode(full),D.field(x,'full')), 'direct field equality')
    check(np.array_equal(V.score(full,head),plain), 'native scores')
    # Floating evaluation of the two fractional routes separately is not certified.
    contributions = [x @ (b[0]/V.Q).T for b in w]
    floating = contributions[0]+contributions[1]
    unfused = int(np.count_nonzero(x!=floating))
    obs = dict(native=plain,split=V.score(full,head))
    if kind=='pen':
        roles = [0,r,0,r,r,0,r,0]
        sensor = np.where(np.array(roles)[None,:,None]!=0,raw[:,:,::-1],raw)
        for profile in ('f64','q24'):
            expected = x if profile=='f64' else V.fixed_input(x)/V.Q
            state = run_raw(sensor,roles,head[0],profile)
            check(np.array_equal(V.encode(state),D.field(expected,'full')), 'raw stream')
            obs[profile+'_raw_repair'] = V.score(state,head)
            check(np.array_equal(obs[profile+'_raw_repair'],refscore(expected,head)),
                  'repaired raw scores')
    return obs,unfused


def evaluate(raw,kind,head):
    tables = {}
    count = 0
    for i in range(0,len(raw),256):
        current,loss = block(raw[i:i+256],kind,head)
        count += loss
        for k,v in current.items():
            tables.setdefault(k,[]).append(v)
    scores = {k:np.vstack(v) for k,v in tables.items()}
    base = json.loads((HERE/'RESULTS.json').read_bytes())['panels'][kind]
    stats = {}
    for k,z in scores.items():
        pin = 'parent' if k.startswith('q24') else 'native_f64_input'
        trusted = base['tests'][pin]
        check(V.sha(z.tobytes())==trusted['scores'],'previous measured scores')
        stats[k] = dict(rows=len(z),correct=trusted['correct'],profile=pin,
            score_digest=trusted['scores'],changed_vs_native=int(np.sum(
            np.any(z!=scores['native'],axis=1))))
    return dict(tests=stats,unfused_legacy_float_scalar_changes=count,
                scalar_count=len(raw)*8*16)


def run(data,weights):
    heads = V.heads(weights)
    pen,_ = D.pen_cell.read_rows(data,'test')
    image,_,_ = I.qmnist(data)
    optical = I.project(image,I.G.target(),'height')
    return dict(post_diagnostic=True,observations='same panels, no new validation',
        pen=evaluate(pen,'pen',heads['pen']),
        optical=evaluate(optical,'optical',heads['optical']))


if __name__ == '__main__':
    out = run(Path(sys.argv[1]),Path(sys.argv[2]))
    with Path(sys.argv[3]).open('x') as target:
        json.dump(out,target,sort_keys=True,indent=1)
        target.write('\n')
    print(json.dumps(out))
