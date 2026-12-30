"""One unselected panel, no candidate exploration at this stage."""
from pathlib import Path
import sys,json
from types import FunctionType
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from knowledge_stem.compare import SPEAKERS,D,Record,tag,source,opt,check,panel,reserve as second
from orbit_field import select_child as S

def groups():
    result={}
    for s in SPEAKERS:
        names=[]
        for d in range(10):
            key=lambda n:tag(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode())
            names.extend(sorted((f'{d}_{s}_{i}.wav' for i in range(50)),key=key)[26:38])
        result[s]=names
    check(set(sum(result.values(),[])).isdisjoint(D.audio_cell.names_for('fit')))
    return result


def reserve(root,used):
    pen,yp=D.pen_cell.read_rows(root,'test')
    a=(root/'optdigits.tes').read_bytes()
    check(tag(a)=='6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8')
    grid,yi=opt.sensor(a,1797),opt.labels(a,1797)
    def bins(labels,k):
        rank=lambda i:tag(f'digit-pipeline-v1:{k}:{i}'.encode())
        return [sorted(map(int,np.flatnonzero(labels==d)),key=rank)[98:146] for d in range(10)]
    p,g=bins(yp,'pen'),bins(yi,'optical')
    load=FunctionType(source.load.__code__,{**source.load.__globals__,'groups':groups})
    audio=load(root/'thirdraw',root/'fsdd/FSDD_RECORDING_PINS.json')
    rows=[]
    meta=[]
    for s,(pcm,lengths,y) in audio.items():
        for w,n,d in zip(pcm,lengths,map(int,y),strict=True):
            ip,ii=p[d].pop(0),g[d].pop(0)
            rows.append(Record(np.rint(50*(pen[ip]+1)),grid[ii],np.rint(w[:n]*32768).astype('<i2')))
            meta.append((d,s,ip,ii))
    check(len(rows)==480 and all(len({r[j] for r in used+meta})==1460 for j in (2,3)))
    names=sorted(sum(groups().values(),[]))
    return rows,meta,tag(b''.join((root/'thirdraw'/n).read_bytes() for n in names))



def validate(data,weights):
    lock=json.loads((HERE/'LOCK.json').read_bytes())
    require=S.require
    require(lock==json.loads((HERE/'DEVELOPMENT.json').read_bytes())['lock'])
    require(lock['weights']==tag((HERE/'WEIGHTS.json').read_bytes()))
    require(lock['implementation']==tag((HERE/'select_child.py').read_bytes()))
    _,m=panel(data)
    _,n,_=second(data,m)
    rows,meta,digest=reserve(data,m+n)
    op=S.PulseGate()
    def read(name):
        ranks=S.observe(weights,rows,[name])
        return S.measure(ranks,meta,name,op),ranks
    old,a=read(lock['parent'])
    child,b=read(lock['chosen'])
    restored,c=read(lock['parent'])
    require(old==restored and a==c)
    delta=S.delta(child,old)
    return dict(input_sha256=digest,metadata_sha256=tag(S.encode(meta)),choice=lock,
        parent=old,candidate=child,restored=restored,exact_reloaded_rank_values=10*3*len(meta),
        change=delta,three_passed=delta['passed'] and lock['strict'],native=op.op.calls,
        authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(validate(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
