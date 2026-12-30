"""Bind the six projections to the real Hepta CPU affine editor and Q24 stem."""
from pathlib import Path
import sys,subprocess as sp,numpy as np,hashlib,io,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from process_native_build import build
import hepta_q24 as abi
Q=1<<24
N='modality:temporal-bits'
PINS={"process_readout.json":"9c08ea931e4ad0a9ce990460317c9d0b227d78f1eb790d6828f083b3dff9ddae","process_online.json":"081b89bf53c6b19ee7fb346ff00617b63da4d05a94a51a8f901c619a674811b4","process_selector.json":"0c4264d93ae6249074f8330f6faec3572d488d9defd7d62c4e99bcc2a106a7b5","process_live.json":"4b36f9f8d8db34cb94269eb8187dd42e363e3e806e38035a9cf3ad84ae187ccc","process_loc.json":"fbfebc4928357905ea931609c50bb1f2196e5fd4e2a35b417d35ec3b9d4eb9bc"}
ORDER=[2,4,6,4,6,0]
def check(q):
    if not q:raise ValueError('inconsistent edit')
def sha(b):return hashlib.sha256(b).hexdigest()
def load():
    m=[[1<<i for i in range(12)]+[0]]
    for n,d in PINS.items():
        p=HERE/n
        if not p.is_file():p=HERE/'weights'/n
        b=p.read_bytes();check(sha(b)==d)
        a=json.loads(b)
        m.append(a['coefficients']+[a.get('bias',0)])
    return np.asarray(m,dtype='i8')
def run(directory,work):
    work.mkdir(mode=0o700)
    target=work/'native'
    built=build(directory,target)
    w=load()
    scale=Q//np.array([4096,128,128,128,128,128])
    masks=np.arange(4096)
    x=np.column_stack(((masks[:,None]>>np.arange(12))&1,np.ones(4096,dtype='i8')))
    matrices=[]
    for count in ORDER:
        t=w*scale[:,None]
        t[count:]=0
        matrices.append(t.astype('<i4'))
    packet=np.stack(matrices).tobytes()
    with(work/'edits.i32').open('xb')as f:f.write(packet)
    outputs=io.BytesIO(sp.check_output([target],input=packet))
    logs=[]
    old=np.zeros((4096,6),dtype='i8')
    p=np.zeros_like(w)
    stages=[]
    for step,(cnt,m)in enumerate(zip(ORDER,matrices,strict=True),1):
        src,request,candidate,delta,manifest=outputs.readline().decode().split()
        check(abs(float(delta)-np.linalg.norm((m-p)/Q))<1e-12)
        vals=np.frombuffer(outputs.read(4096*6*4),dtype='<i4').reshape(-1,6).astype('i8')
        check(np.array_equal(vals,x@m.T))
        check(not np.any(vals%scale))
        a=vals//scale
        check(np.array_equal(a[:,:cnt],(x@w.T)[:,:cnt]) and not a[:,cnt:].any())
        stable=int(min(ORDER[step-2],cnt)) if step>1 else 0
        check(np.array_equal(a[:,:stable],old[:,:stable]))
        entry=abi.Projector(N,13,tuple(m.ravel().tolist()),(0,)*6)
        for k in [0,2047,2048,2093,2156,2158,4095]:
            obs=abi.project(step,[entry],[(N,(x[k]*Q).tolist())],expected_manifest=manifest)
            check(list(obs['feature_vector_q24'])[:6]==vals[k].tolist())
        decision=sha(np.packbits(np.where(a[:,3]>0,a[:,2],a[:,1])>0,bitorder='little').tobytes())
        if cnt>=4:check(decision=='847426e06b26282eba6296ae8e9a2bb1084590cd3dd9cd58624193aee568c634')
        cols=[sha(z.astype('<i2').tobytes())for z in a.T]
        if cnt==6:
            code=a.copy();code[:,3]+=5
            for k in ('01','05','1'):
                r=json.loads((HERE/'results'/('process_six_'+k+'.json')).read_bytes())
                check(r['port_ids']==[sha(z.astype('<i2').tobytes())for z in code.T])
        stages.append(sha(m.tobytes()))
        logs.append(dict(active=cnt,generation=step,source=src,request=request,candidate=candidate,
            paid=float(delta),manifest=manifest,decision=decision,grid=cols,matrix=stages[-1],
            input_changes=int((p!=m).sum()),output_changes=int((old!=a).sum()),retained=stable))
        old=a;p=m
    check(not outputs.read() and stages[1]==stages[3] and stages[2]==stages[4] and not p.any())
    return dict(logs=logs,built=built,packet=sha(packet),grid_count=4096*6,values=4096*36,
     negative_edits=6,negative_projections=30,source=sha(Path(__file__).read_bytes()),weights=PINS)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
