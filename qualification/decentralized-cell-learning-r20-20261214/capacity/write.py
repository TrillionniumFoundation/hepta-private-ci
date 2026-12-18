"""Write and verify actual tied rows under a fixed grammar. No external fitted table."""
from codes import *
from support import prep,GAIN,DELTA
from core import Tiny,ALL,positive_check,old_tests,sha,distribution,axes
from deploy import build
from tempfile import TemporaryDirectory
import base64

def encode_block(payload):
    assert 0<=payload<1<<LIMIT
    parts=[((payload>>(j*WIDTH))%(2**WIDTH))-DELTA for j in range(140)]
    return np.array(parts).reshape(10,14)/DELTA

def embed(model,payload):
    g,n,truth,base,kept,ref=prep(model)
    code=encode_block(payload)
    edit=ref+GAIN*(base+n@code).T
    return np.vstack([edit,ref]).astype('<f4').tobytes()

def patch(model,block):
    start=model.offset+model.table['transformer.wte.weight']['data_offsets'][0]+32*4*int(ALL[0])
    assert len(block)==1920
    return model.raw[:start]+block+model.raw[start+len(block):]

def extract(z):
    basis=axes(z.encode(np.vstack([np.zeros(21,int),np.eye(21,dtype=int)])))
    u=np.linalg.qr(basis.T,mode='complete')[0]
    g,n=u[:,:22],u[:,22:]
    ref=np.delete(z.embedding,ALL,0).mean(0).astype('<f4').astype(float)
    rows=z.embedding[ALL]
    assert np.array_equal(rows[-1],ref)
    recovered=(rows[:-1]-ref).T/GAIN
    op=np.rint(2*g.T@recovered).astype(np.int64)
    h=n.T@recovered*DELTA
    ints=np.rint(h).astype(np.int64)+DELTA
    assert ints.min()>=0 and ints.max()<1<<WIDTH
    payload=sum(int(w)<<(j*WIDTH) for j,w in enumerate(ints.ravel()))
    diff=float(np.max(abs(h-np.rint(h))))
    return payload,op,diff

def experiment(root,tau):
    a,b,q,t,ids,index=training(tau)
    bank,h=fit(a,b)
    frozen=json.loads((D/'codes.json').read_bytes())
    assert panel(a,b,q,t,ids,index,bank)==frozen['results']
    out={}
    for name in ['parent','candidate']:
        model=Tiny(root,name)
        assert model.check()==41760
        for kind,payload in dict(**bank,low=0,high=(1<<LIMIT)-1).items():
            block=embed(model,payload)
            with TemporaryDirectory() as folder:
                file=Path(folder)/'updated.safetensors'
                file.write_bytes(patch(model,block))
                z=Tiny(root,name,file.read_bytes())
            assert z.check()==41760
            keep=np.delete(z.embedding,ALL,0)
            assert np.array_equal(keep,np.delete(model.embedding,ALL,0))
            proof=positive_check(keep,z.embedding[ALL])
            got,op,err=extract(z)
            assert got==payload and err<.5
            profile,source=build(op)
            assert source==(R/'telecom/evidence/merged.hia').read_bytes()
            drift=old_tests(model,z)
            assert drift['changed']==0
            row=dict(sha256=sha(z.raw),greedy=drift,proof=proof,max_unit_error=err,
                     machine_source=sha(source),edits=distribution(model,z))
            if kind in bank:
                w=decode(got)
                assert sha(w.astype('<i8').tobytes())==frozen['results'][kind]['sha']
                assert rate(decide(q@w),t,ids)['original']==frozen['results'][kind]['original']
            if kind=='task':row['block']=base64.b64encode(block).decode()
            out[name+'_'+kind]=row
            print(name,kind,err,file=sys.stderr,flush=True)
    return out

if __name__=='__main__':
    print(json.dumps(experiment(*sys.argv[1:]),sort_keys=True,indent=2))
