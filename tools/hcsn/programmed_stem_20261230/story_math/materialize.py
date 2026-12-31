"""Write two readout images, verify all supported events and reverse every column transaction."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import base64,zlib,json,hashlib
from head import W,L,N,D,OPS,Head,bank,compiled,target,sha,np
def emit(name,data):
    if (D/name).exists():
        assert (D/name).read_bytes()==data
    else:
        with (D/name).open('xb') as f:f.write(data)
def pack(x):return (json.dumps(x,sort_keys=True,indent=1)+'\n').encode()
def create():
    base=compiled('broad')
    declared=compiled('guard')
    old=target('broad')
    wanted=target('guard')
    edited=base.copy()
    A,V=bank.compiler(W,L,N,'local')
    actions=[];change=[]
    for j in range(128):
        for k in range(len(OPS)):
            if np.array_equal(old[k,:,j],wanted[k,:,j]):continue
            receipt=bank.transaction(edited[k],A,wanted[k,:,j],j)
            actions.append((k,receipt));change.append([k,j])
    assert np.array_equal(edited,declared)
    report=dict(operations=OPS,changed_signs=int((old!=wanted).sum()),vectors=change,
        changed_events=int(np.any(old!=wanted,axis=0).sum()),changed_weights=int((edited!=base).sum()),
        byte_changes=sum(x!=y for x,y in zip(edited.tobytes(),base.tobytes(),strict=True)),
        steps=len(actions),images={})
    data={}
    for label,image,matrix in [('broad',base,old),('guard',edited,wanted)]:
        h=Head(image);m=Head(image,True)
        vals=[];reset=[];count=0
        assert np.all((matrix>0).sum(axis=0)==1)
        for i in range(N):
            for j in range(128):
                t=OPS[int(matrix[:,i,j].argmax())]
                a,v=h.read(i,j);assert a==t
                b,z=m.read(i,j);count+=b==t
                vals.append(v);reset.append(z)
        report['images'][label]=dict(size=image.size,sha=sha(image),calls=h.calls,min_margin=min(vals),
           reset_min_margin=min(reset),reset_matches=count)
        data[label]=base64.b64encode(zlib.compress(image.tobytes(),9)).decode()
    for k,tx in reversed(actions):bank.revert(edited[k],tx)
    assert edited.tobytes()==base.tobytes()
    report['rollback']=sha(edited)
    emit('WEIGHTS.json',pack(data))
    emit('CHANGES.json',pack(report))
    return report
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    z=create()
    del z['vectors']
    print(z)
