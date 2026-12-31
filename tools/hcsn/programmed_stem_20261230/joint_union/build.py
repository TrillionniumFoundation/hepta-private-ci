"""Independent edits on the disabled-template JBA1 parent, followed by a semantic union."""
import sys,json,struct,hashlib,base64,types
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path.insert(0,str(E/'joint_emit'))
from network import remodel,CLOCK,K,project,check
from tasks import physical
BASE=json.loads((E/'joint_join/PINS.json').read_bytes())['versions'][0]

def sha(b):return hashlib.sha256(b).hexdigest()
def require(x):
    if not x:raise ValueError('merge')
def store(p,b):
    if p.exists():require(p.read_bytes()==b)
    else:
        with p.open('xb') as f:f.write(b)
def read(w):
    raw=base64.b64decode(w['b64'],validate=True)
    require(sha(raw)==w['sha'])
    return np.frombuffer(raw,'<f4').reshape(2,26)

def deltas(parent):
    block=parent[5516:5964]
    before=np.frombuffer(block,'<f4').reshape(2,2,28)
    fields=(E/'joint_belief_reversal/FIELDS.json').read_bytes()
    require(sha(fields)=='11eeda98f3c75ed177d16ddc0acb125d2923f79642c9966221d927afdaa95eea')
    spec=json.loads(fields)
    selector=bytes.fromhex(spec['selector'])
    w=np.stack([read(spec['readouts'][k]['weights']) for k in ['hcsn','ewma']])
    require(w[:,:,:24].tobytes()==before[:,:,:24].tobytes() and len(selector)==14)
    header=struct.pack('<4sBBHH',b'RVR1',2,26,14,32)
    body=header+selector+w[:,:,24:].tobytes()
    branch=body+hashlib.sha256(body).digest()
    ear=base64.b64decode((E/'joint_listen/SMALL.b64').read_bytes().strip(),validate=True)
    require(len(ear)==1152 and sha(ear)=='da6c6dffd8ecb5fb23c551c45e5cdd3257aded76c592a676b84cb4d257bb3ae2')
    require(len(branch)==88)
    return ((6440,branch),(7565,ear))

def union(data,edits):
    area=bytearray(data)
    used=set()
    for a,r in edits:
        require(a>=0 and len(r)>0 and a+len(r)<=len(area))
        span=range(a,a+len(r))
        require(not used.intersection(span) and not any(area[a:a+len(r)]))
        used.update(span)
        area[a:a+len(r)]=r
    return bytes(area)
def project_saved(obj,w):
    def use(_,shape):
        require(shape==w.shape)
        return w
    decode=types.FunctionType(project.__code__,dict(project.__globals__,tensor=use))
    return decode(obj,None,37)[1]
def build(epc,jba,out):
    obj,_=remodel(epc)
    m,b,q,inv,c=obj
    start=physical(jba/'0.f32',37,BASE)
    b[37]=np.frombuffer(start,'u1').reshape(2560,28)
    require(K.sha(b)==BASE['target'])
    original=np.packbits(b[37],bitorder='little').tobytes()
    weight=project(obj,None,37)[0]
    require(K.sha(weight)==BASE['matrix'])
    patches=deltas(original)
    require(union(original,patches)==union(original,reversed(patches)))
    for bad in [(patches[0],patches[0]),((4864,b'a'),),((8960,b'a'),)]:
        try:union(original,bad)
        except ValueError:continue
        raise ValueError('collision not refused')
    out.mkdir(exist_ok=True)
    def make(data):
        b[37]=np.unpackbits(np.frombuffer(data,'u1'),bitorder='little').reshape(2560,28)
        m.update(edition='rvr1',parent_target=BASE['target'],target=K.sha(b),adapter='direct-bank-10-rvr')
        w,y=project(obj,None,37)
        require(np.array_equal(y>0,b[37]) and float(abs(y).min())>.9)
        return w,y
    records={};weights={};bits={}
    for name,edit in [('guard',patches[:1]),('ear',patches[1:]),('both',patches)]:
        w,y=make(union(original,edit))
        weights[name]=w
        bits[name]=b[37].copy()
        delta=w.astype(float)-weight
        changed=w!=weight
        records[name]=dict(matrix=K.sha(w),page=K.sha(b[37]),target=K.sha(b),parent=BASE['target'],clock=CLOCK['page'],
           columns=int(changed.any(axis=0).sum()),scalars=int(changed.sum()),bits=int((b[37].ravel()!=np.frombuffer(start,'u1')).sum()),
           norm=float(np.linalg.norm(delta)),minimum=float(abs(y).min()),scores=K.sha(y))
        store(out/(name+'.f32'),w.tobytes())
        require(physical(out/(name+'.f32'),37,records[name])==b[37].tobytes())
    ca,cb=[weights[k]!=weight for k in ('guard','ear')]
    require(not np.logical_and(bits['guard']!=np.frombuffer(start,'u1').reshape(2560,28),
                               bits['ear']!=np.frombuffer(start,'u1').reshape(2560,28)).any())
    overlap=dict(physical=int((ca&cb).sum()),columns=int((ca.any(0)&cb.any(0)).sum()),semantic=0)
    # No active model is written by this comparison.
    tests={}
    for dtype in ['<f4','<f8']:
        for a,z in [('guard','ear'),('ear','guard')]:
            left,right,root=[w.astype(dtype) for w in (weights[a],weights[z],weight)]
            w=(left+(right-root)).astype('<f4')
            dif=w!=weights['both']
            y=project_saved(obj,w)
            tests[dtype+'_'+a]=dict(matrix=K.sha(w),different=int(dif.sum()),
               max_abs=float(abs(w-weights['both']).max()),bit_errors=int(((y>0)!=bits['both']).sum()),minimum=float(abs(y).min()))
    for idx,remain in [(0,'ear'),(1,'guard')]:
        pos,raw=patches[idx]
        data=bytearray(union(original,patches))
        data[pos:pos+len(raw)]=bytes(len(raw))
        back=make(data)[0]
        require(back.tobytes()==weights[remain].tobytes())
    require(make(original)[0].tobytes()==weight.tobytes())
    result=dict(versions=records,overlap=overlap,raw_addition=tests,changes=[dict(offset=p,length=len(r),sha=sha(r)) for p,r in patches])
    store(out/'MERGE.json',(json.dumps(result,sort_keys=True,indent=1)+'\n').encode())
    print(json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
