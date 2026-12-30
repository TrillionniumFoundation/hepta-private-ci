"""Offline replay admission. No live authority. No device access."""
import itertools
import journal as j
from journal import np,h,sha,require,BASE,pack,json
from pathlib import Path
import tempfile,sys
PIN='6d6cfa8382a2bc0c29e62b9015199dfd919f67e328740fea949f65b72f0f4748'
CONCAT='ebd8a3b5f9986589e5bcb8f887d3cf1feb098d08441e7e2be19460e6da966c44'
START=4*sum(j.DIMS[:2])
def table():
    levels={}
    calls=0
    for g in range(1,4):
        a=list(itertools.product(range(3),repeat=g))
        result=[]
        for backend in ('hia','q24'):
            state=j.ThetaMemory(backend=backend)
            for signals in np.asarray(a).T:out=state.step(.5*signals,dt=.27)
            result.append(np.rint(np.minimum(1.,2*out)*65536).astype(int).tolist())
            calls+=state.native_calls
        require(result[0]==result[1])
        levels.update(zip(a,result[0],strict=True))
    return levels,calls

def rule(layout,levels,frames):
    # Freezing to bytes prevents a mutable caller from changing an extent after validation.
    require(type(frames) in (list,tuple) and len(frames)==4)
    immutable=tuple(frames)
    require(all(type(b)==bytes and len(b)==j.SIZE for b in immutable))
    for g,b in enumerate(immutable):
        left,middle,head=j.split(b)
        require(left==layout.adapter and middle==layout.base)
        rows=np.frombuffer(head,dtype='<f4').reshape(912,5)
        require(np.isfinite(rows).all() and not np.signbit(rows).any() and (rows==np.floor(rows)).all())
        v=layout.v[g]
        n=len(v.weights) if g else 0
        require(not rows[n:].any())
        if not g:continue
        require((rows[:n,0]==1).all() and not rows[:,2+g:].any())
        for k,row in enumerate(rows[:n]):
            obs=tuple(map(int,row[2:g+2]))
            if obs not in levels or levels[obs]!=int(row[1]):raise ValueError('clock')
            if obs!=v.support[k]:raise ValueError('evidence')
        require(b==layout.frames[g])
    return immutable

def route(layout,levels,frames,consumer):
    require(sha(j.c.BLOB.read_bytes())==PIN)
    checked=rule(layout,levels,frames)
    return consumer(checked)

def test(exe=None):
    layout=j.Layout()
    levels,calls=table()
    valid=tuple(layout.frames)
    ok=[]
    def record(packet):
        ok.append(sha(b''.join(packet)))
        if exe is None:return
        rows,streams=layout.invoke(exe,packet)
        require(sha(b''.join(streams))==CONCAT and rows==json.loads((BASE/'NATIVE.json').read_bytes())['rows'])
    route(layout,levels,valid,record)
    rejected={}
    def attack(name,g,b,error=None):
        frames=list(valid)
        frames[g]=b
        try:route(layout,levels,frames,record)
        except ValueError as e:
            if error is not None:require(str(e)==error)
            rejected[name]=str(e)
        else:raise AssertionError(name)
        require(len(ok)==1)
    def change(g,at,value):
        b=bytearray(valid[g])
        b[at:at+4]=j.f32([value])
        return bytes(b)
    for k,offset in [('adapter',0),('base',4*623),('active',START),('count',START+8)]:
        attack(k,1,change(1,offset,99))
    bad=change(1,START+4,int(np.frombuffer(valid[1],dtype='<f4')[START//4+1])^1)
    attack('rehashed_gain',1,bad,'clock')
    for k,v in [('nan',np.nan),('signed_zero',-0.),('infinite',np.inf),('fractional',.5)]:
        attack(k,2,change(2,START+16,v))
    attack('future',1,change(1,START+12,1))
    attack('unused',1,change(1,START+693*20,1))
    attack('mutability',1,bytearray(valid[1]))
    attack('reorder',3,valid[2])
    attack('truncated',2,valid[2][:-4])
    # Submit a *consistent* level with invented evidence in generation 3.
    v=layout.v[3]
    obs=v.support[0]
    false=(*obs[:2],(obs[2]+1)%3)
    coherent=bytearray(valid[3])
    coherent[START+4:START+20]=j.f32([levels[false],*false])
    attack('coherent_false_observation',3,bytes(coherent),'evidence')
    require(len(ok)==1 and len(rejected)==15)
    return dict(verified_source=PIN,rejections=rejected,allowed=ok,hia_calls=calls,
                words=len(levels),table_sha=sha(pack([list(k)+[v] for k,v in levels.items()])),
                authority='DENY_ALL',external_actions=0)

if __name__=='__main__':
    if len(sys.argv)==1:result=test()
    elif len(sys.argv)==2:
        with tempfile.TemporaryDirectory() as p:
            result=test(j.stage.compile_owner(Path(sys.argv[1]).resolve(),Path(p))[0])
    else:raise SystemExit('python3 admission.py [CHECKOUT]')
    require(result==json.loads((BASE/'ADMISSION.json').read_bytes()))
    print(json.dumps(result,sort_keys=True))
