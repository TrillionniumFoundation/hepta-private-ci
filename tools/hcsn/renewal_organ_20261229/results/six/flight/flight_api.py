"""Selective HIA replay API. No model or waveform is loaded on module import."""
from contextlib import contextmanager
from pathlib import Path
import tempfile,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from flight_load import need,load
@contextmanager
def model(base):
    with tempfile.TemporaryDirectory(dir=HERE)as path:
        op,w=load(Path(base),Path(path))
        yield op,w
def forward_q9(session,z):
    from flight_path import Graph,tuple_guard,G
    from flight_score import Selected,host
    op,w=session
    need(z.ndim==2 and z.shape[1]==31 and z.dtype==np.dtype('<i2') and 1<=len(z)<=1001,'Q9 clip')
    if len(z)<54:return dict(reason='too_short',certified=None)
    k=op.k
    initial=k.engine.calls+k.stats['hdiff_adds']
    x=op.clip(z)
    front=k.engine.calls+k.stats['hdiff_adds']-initial
    val,lo,hi=host(x,w)
    graph=Graph(w)
    best,s,path=graph.best(val)
    need(bool(path),'no alignment')
    strict=graph.strict(path,lo,hi)
    words=None if strict['ok'] else tuple_guard(best,lo,hi,w)
    ok=strict['ok']or words['ok']
    rec=dict(front_calls=front,candidate=best,strict=strict,tuple_only=words,certified=None)
    if not ok:
        rec.update(reason='overlap')
        return rec
    n=Selected(k,w)
    steps=[];active=0
    for i,j in enumerate(path):
        if j>=G:steps.append(0.);continue
        e=n.frame(x[i],[j])[0]
        need(lo[i,j]<=e<=hi[i,j],'witness escaped')
        steps.append(e);active+=1
    value,adds=graph.witness(path,steps,k.engine.ready)
    # Without a strict path the verified witness need not attain the true optimum.
    if strict['ok']:need(value>strict['alternative_upper'],'witness')
    rec.update(certified=best,reason='path' if strict['ok']else'tuple',
        witness=value,active_frames=active,head_calls=Selected.cost(active,active),path_adds=adds)
    return rec
def forward_wave(session,wave):
    from six_wave import analysis
    need(wave.ndim==1 and wave.dtype.kind in 'fi'and 6400<=len(wave)<=160000 and np.isfinite(wave).all(),'wave')
    if np.max(wave)==np.min(wave):return dict(reason='constant_wave',certified=None)
    return forward_q9(session,analysis(wave))
