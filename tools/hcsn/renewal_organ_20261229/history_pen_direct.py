"""Use the frozen hand-written readout, with optional native HIA message stream."""
import hashlib,sys,json
from pathlib import Path
from types import SimpleNamespace
def need(ok):
    if not ok:raise ValueError('invalid shape, source or messages')
def module():
    path=Path(__file__).with_name('history_pen_infer.py')
    data=path.read_bytes()
    need(hashlib.sha256(data).hexdigest()=='243d6a536ca45d095c3730339f8018e09fe2277530e0cf7d7c4d6ec792fba850')
    env={'__name__':'handwritten'}
    exec(compile(data,str(path),'exec'),env)
    return SimpleNamespace(**env)
def run(raw,native=None):
    m=module();np=m.np
    need(len(raw)>0 and len(raw)%16==0 and max(raw)<=100)
    x=np.frombuffer(raw,'u1').reshape(-1,8,2)/100.
    if native is None:
        q24=np.floor((2*x-1)*m.Q+.5).astype(np.int64)
        trace=m.bank(q24,True).astype('<i4')
        source='integer'
    else:
        need(len(native)==len(x)*8*24*2*4)
        trace=np.frombuffer(native,'<i4').reshape(len(x),8,24,2)
        need((abs(trace[:,:,:,0].astype(np.int64))<=m.Q).all())
        need((trace[:,:,:,1]<=0).all()and(trace[:,:,:,1]>=-2*m.Q).all())
        source='external'
    templates,labels,loc=m.write_strokes()
    ref=m.bank(np.floor((2*templates-1)*m.Q+.5).astype(np.int64),True)
    a=trace.astype(np.float64).reshape(len(x),8,48)/m.Q
    b=ref.astype(np.float64).reshape(len(ref),8,48)/m.Q
    scale=np.sqrt(np.maximum(.0001,b.var(0).mean(-1)))[None,:,None]
    phase=m.loss_matrix(a/scale,b/scale)
    base,geo=m.geometry(x,templates,loc)
    decisions={}
    for name,distances in [('phase',phase),('position',base),('stroke',geo),('joint',.75*geo+.25*phase)]:
        out=np.column_stack([distances[:,labels==i].min(1)for i in range(10)]).argmin(1).astype('u1')
        decisions[name]=dict(sha256=m.sha(out.tobytes()),labels=list(map(int,out)))
    return dict(rows=len(x),source=source,raw=m.sha(raw),trace=m.sha(trace.tobytes()),decisions=decisions)
if __name__=='__main__':
    need(len(sys.argv)in (2,3))
    print(json.dumps(run(Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]).read_bytes() if len(sys.argv)==3 else None),separators=(',',':')))
