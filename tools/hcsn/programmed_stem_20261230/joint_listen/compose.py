"""Pick the primary and six-bit assignments on known groups only."""
import json,sys,base64,zlib
from pathlib import Path
import numpy as np
import rhythm as r
import pilot,robust,quadric,smallassign,micro
from waveform import need,pin
from quadratic import write
from assign import rank


def emit(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,indent=1)+'\n'


def choice(grid,role):
    best=None
    for tag,mode,span,scores in grid:
        for kind,a in scores.items():
            if (role=='small')!=kind.startswith('lin'):continue
            points=120*a[0]+1000*a[3]
            candidate=(points,a[3],a[0],tag,mode,span,kind)
            if best is None or candidate>best:best=candidate
    points,other,known,tag,mode,span,kind=best
    spec=robust.options(tag,mode,span)
    return dict(score=points,old=[known,other],option=[tag,mode,span,kind],config=spec)


def state(spec,cfg):
    return np.stack([r.drive(s,**cfg['spec'])for s in spec])


def projection(u,cfg,mode='pair',mix=None):
    if mix is None:mix=cfg['mix']
    return r.vectors(r.expose(u,mode,cfg['dt'],cfg['power']),cfg['span'],mix)


def fit(x,y,kind):
    if kind=='k':
        return write(x,y)[0]
    reg=float(kind[1:])
    return quadric.quantize(quadric.surfaces(x,y,reg,float(reg==.005)))


def thresholds(z,allowed,y):
    d,s,m=rank(z)
    table=[]
    for cut in (.1,.15,.2,.25,.3,.35,.4):
        for gap in (.02,.03,.04,.05,.06,.08,.1,.12,.15,.18):
            select=allowed & (s>=cut) & (m>gap)
            a=[int(np.count_nonzero(t[:1000])) for t in (select&(d==y),select&(d!=y))]
            b=[int(np.count_nonzero(t[1000:])) for t in (select&(d==y),select&(d!=y))]
            # Reward correct answers, charge twice as much for a wrong one.
            points=120*(a[0]-2*a[1])+1000*(b[0]-2*b[1])
            table.append([points,a,b,cut,gap])
    return sorted(table,reverse=True)


def assign(folder,grid,out):
    need(not out.exists())
    records=[json.loads(s)for s in grid.read_text().splitlines()]
    need(len(records)==25)
    heads={k:choice(records,k)for k in ('main','small')}
    w,y=pilot.development(folder)
    spec=[r.analyse(u) for u in w]
    allowed=np.array([micro.screen(u,s,2.2,4)for u,s in zip(w[1800:],spec[1800:])])
    for k,info in heads.items():
        cfg=info['config']
        kind=info['option'][-1]
        if k=='main':
            x=projection(state(spec,cfg),cfg)
            q=fit(x[:1800],y[:1800],kind)
            z=quadric.predict(x[1800:],q/8192.)
            payload=q.tobytes()
        else:
            x=smallassign.front(spec,cfg)
            a,b=smallassign.fit_linear(x[:1800],y[:1800],float(kind[3:]))
            packet=smallassign.packet(smallassign.header(**cfg),a,b)
            z=micro.Micro(packet).score(w[1800:])[0]
        gates=thresholds(z,allowed,y[1800:])
        cfg['cut'],cfg['gap']=gates[0][3:]
        info['top_gates']=gates[:6]
        if k=='small':payload=smallassign.packet(smallassign.header(**cfg),a,b)
        d=z.argmax(1)==y[1800:]
        info.update(assigned=[int(d[:1000].sum()),int(d[1000:].sum())],
                    bytes=len(payload),sha256=pin(payload),drive=pin(x[:1800].astype('<f8').tobytes()))
        if k=='main':
            data=base64.b64encode(zlib.compress(payload,9)).decode()
        else:
            data=base64.b64encode(payload).decode()
        if not out.exists():out.mkdir()
        (out/(k.upper()+'.b64')).write_text(data+'\n')
    (out/'HEADS.json').write_text(emit(heads))
    print(emit(heads),flush=True)


if __name__=='__main__':
    assign(*(Path(x)for x in sys.argv[1:]))
