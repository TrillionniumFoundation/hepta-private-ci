"""Project the same physical page through the actual upstream Q24 stem and shared owner."""
from pathlib import Path
from hashlib import sha256
import json,subprocess,sys
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(E/'joint_coeff'),str(E/'neuron_consumer')]
from codec import open_layer
from optics import plane,vectors,attr
from replay import batch
import build as B

Q=1<<24
PAGE='018d5b94b365ae728e9582def8473a66d1ff3da140821ab12efb05f9a60f85cf'
NAMES=['stroke','holes','series']
def h(b):return sha256(b).digest()
def u(v):return int(v).to_bytes(8,'big')
def label(name):return u(len(name))+name.encode('ascii')
def vec(a):return u(len(a))+np.asarray(a,dtype='>i8').tobytes()
def magnitude(a):return np.sign(a)*(abs(a)//Q)

def weights(page):
    assert isinstance(page,np.ndarray) and h(page).hex()==PAGE
    raw=np.packbits(page.ravel()[35840:44336],bitorder='little').tobytes()
    assert h(raw).hex()=='81438ef00a36a91f1c56d6566580e25e741b8b3e1302afc4b02a896f2f096cdf'
    x=int.from_bytes(raw,'little')
    rows=[]
    for n in range(1,65):
        row=x>>(37*(n-1))
        t=[row&1,(row>>1)&63,(row>>7)&127,(row>>14)&2047]
        assert t==[1,n-1,n,n*(n-1)//2]
        rows.extend([t[:2],t[2:]])
    head=open_layer(page)
    assert head.cfg.accept==.55 and head.cfg.margin==.022
    w={'stroke':head.extra.astype('i8'),'holes':head.bias.T.astype('i8'),
       'series':np.array(rows,'i8')*(Q//256)}
    assert [x.shape for x in w.values()]==[(198,384),(10,9),(128,2)]
    return head,w

def identity(w):
    raw=b'hepta.neuron.multimodal.manifest.v1'+u(1)+u(len(w))
    for k,mat in w.items():
        m,n=mat.shape
        p=b'hepta.neuron.multimodal.projector.v1'+label(k)+u(1)+u(n)+u(m)+vec(mat.ravel())+vec(np.zeros(m,'i8'))
        raw+=label(k)+u(1)+h(p)+u(n)+u(m)
    return h(raw)

def independent(row,w,manifest):
    raw=b'hepta.neuron.multimodal.source.v1'+u(len(row))
    for k,a in sorted(row.items()):raw+=label(k)+vec(a)
    src=h(raw)
    missing=0
    values=[]
    for i,(k,mat) in enumerate(w.items()):
        if k not in row:
            missing|=1<<i
            values.extend([0]*len(mat))
            continue
        x=np.array(row[k],'i8')
        assert int(abs(mat).max())*int(abs(x).max())*len(x)<2**63
        values.extend(magnitude(mat@x).tolist())
        if k=='series':
            a,d=map(int,x//(Q//1024))
            assert max(abs(a),abs(d))<=999
            now,total=a,0
            for n in range(64):
                total+=now
                assert values[-128+2*n]==64*now and values[-127+2*n]==64*total
                now+=d
    values.extend(Q*((missing>>i)&1) for i in range(3))
    end=h(b'hepta.neuron.multimodal.stem.v1'+u(1)+src+manifest+u(missing)+vec(values))
    return missing,src.hex(),end.hex(),values

def make(head):
    rows=[]
    for mask in range(8):
        fields={'stroke':head.extra[mask].tolist(),'holes':[0]*9,
                'series':[999*(Q//1024),(-999 if mask&1 else 999)*(Q//1024)]}
        rows.append({k:v for j,(k,v) in enumerate(fields.items()) if not (mask>>j)&1})
    rows.append({'stroke':[0]*384,'holes':[0]*9,'series':[0,0]})
    return rows

def append_data(head,tag,rows):
    images,y=batch(tag)
    predictor=[]
    start=len(rows)
    for off in range(0,len(images),64):
        subset=images[off:off+64]
        planes=[plane(x,head.cfg) for x in subset]
        assert all(p is not None for p in planes)
        u,_=vectors(planes,head.cfg)
        for j,(v,z) in enumerate(zip(u,planes,strict=True)):
            k=j+off
            rows.append(dict(stroke=v.tolist(),holes=(attr(z,head.cfg)*Q).tolist(),
                    series=[(Q//1024)*(k%1999-999),(Q//1024)*((71*k+29)%1999-999)]))
        predictor.extend(head.decision(item) for item in head.predict(subset)['signed'])
    return start,len(rows),np.array(predictor),y

def test(page,binpath):
    assert __debug__
    layer=np.fromfile(page,'u1').reshape(2560,28)
    head,w=weights(layer)
    manifest=identity(w)
    rows=make(head)
    panels={t:append_data(head,t,rows) for t in ['dev','held']}
    request=dict(page=PAGE,labels=head.ids.tolist(),cases=rows,**{k:a.ravel().tolist() for k,a in w.items()})
    raw=json.dumps(request,separators=(',',':')).encode()
    data=subprocess.run([str(binpath)],input=raw,check=True,stdout=subprocess.PIPE).stdout
    out=json.loads(data)
    assert out['manifest']==manifest.hex(),(out['manifest'],manifest.hex())
    assert out['encoder']==h(b'research.joint.pass-through.v1'+manifest+PAGE.encode()+np.array(head.ids,'>i8').tobytes()).hex()
    assert out['no_modalities']==1 and out['calls']==len(rows)-1
    records=iter(out['results'])
    pred=[]
    modes=set()
    transcript=sha256()
    for i,row in enumerate(rows):
        if not row:pred.append(-1);continue
        mask,source,stem,values=independent(row,w,manifest)
        m,y,sd,bd,v=next(records)
        assert (m,sd,bd,v)==(mask,source,stem,values),i
        if mask&3:assert y==-1
        transcript.update(bytes.fromhex(bd))
        modes.add(mask)
        pred.append(y)
    assert next(records,None) is None and modes==set(range(7))
    info={}
    for name,(lo,hi,original,truth) in panels.items():
        p=np.array(pred[lo:hi])
        def tally(z):return [int((z==truth).sum()),int(((z!=truth)&(z>=0)).sum()),int((z<0).sum())]
        info[name]=dict(n=len(p),different=int((p!=original).sum()),rust=tally(p),prior=tally(original),
                        decision_sha=h(p.astype('<i2').tobytes()).hex())
    return dict(input=h(raw).hex(),output=h(data).hex(),encoder=out['encoder'],manifest=manifest.hex(),
                page=PAGE,accepted=out['calls'],producer_calls=out['calls'],absent_rejected=out['no_modalities'],
                cells=7,features=339,series_verified=sum(128 for r in rows if 'series' in r),
                stem_sequence=transcript.hexdigest(),projector_parameters=sum(m.size+len(m) for m in w.values()),
                projections=[list(v.shape) for v in w.values()],results=info)

def reproduce(work,tree):
    with B.TemporaryDirectory(dir=B.ROOT) as name:
        root=Path(name)
        from contextlib import redirect_stdout
        with redirect_stdout(sys.stderr):B.prepare(root,tree)
        (root/'src/main.rs').write_bytes((D/'driver.rs').read_bytes())
        B.cargo(root,'build','--locked','--quiet')
        result=test(work/'binding/chain34.u8',root/'target/debug/neuron-consumer')
    return result

if __name__=='__main__':
    print(json.dumps(reproduce(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,sort_keys=True))
