"""Write the accepted pair head, read with upstream safetensors and verify F32 accumulation."""
import json,hashlib,subprocess,struct,tempfile
from pathlib import Path
import numpy as np
import safetensors
from safetensors.numpy import load_file
from r2_assign import open_fields,need,sha,save
from gate_readout import checked,two,choose
from single_train import inputs
from budget_search import System
HEADER=b'{"gate":{"dtype":"F32","shape":[2,26],"data_offsets":[0,208]}}  '
CHILD="72300169f086751ec4b6ca6dc2d8344a70ac312e3b151c4319207e7ebd7034fe"
def run(out,parent,data,book):
    field=checked(book)['runs']['hcsn'][1]['witness']
    expected=np.array(field['field'],dtype='<f4')
    old=np.pad(open_fields(parent)['prior_hcsn'],((0,0),(0,2))).astype('<f4')
    need(sha(expected.tobytes())==field['weight_sha256'],'weights')
    head=struct.pack('<Q',len(HEADER))+HEADER
    raw=head+old.tobytes()
    a=out/'fast_prior.safetensors'
    a.open('xb').write(raw)
    b=out/'belief_pair.safetensors'
    c=out/'restored.safetensors'
    exe=out/'store_head'
    code=Path(__file__).with_name('store_head.rs')
    version=subprocess.check_output(['rustc','--version'],text=True).strip()
    subprocess.run(['rustc','--edition=2021','-O',str(code),'-o',str(exe)],check=True)
    def call(*args,ok=True):
        z=subprocess.run([str(exe.resolve()),*map(str,args)],capture_output=True)
        need((z.returncode==0)==ok,'exit '+str(args[0])+' '+str(z.returncode))
        if not ok:need(not Path(args[-1]).exists(),'no publication')
    idx=np.flatnonzero(old.view('<u4').reshape(-1)!=expected.view('<u4').reshape(-1))
    items=[struct.pack('<BII',i,u,v)for i,u,v in zip(range(52),old.view('<u4').flat,expected.view('<u4').flat)if u!=v]
    patch=b''.join(items)
    p=out/'edits.bin'
    p.open('xb').write(patch)
    call('patch',a,p,b)
    need(sha(b.read_bytes())==CHILD and b.read_bytes()==head+expected.tobytes(),'stored')
    call('undo',b,p,c)
    need(c.read_bytes()==a.read_bytes()==raw,'undo')
    for f,w in ((a,old),(b,expected),(c,old)):
        actual=load_file(f)
        need(set(actual)=={'gate'}and actual['gate'].dtype==np.dtype('<f4')and
             actual['gate'].shape==(2,26)and actual['gate'].tobytes()==w.tobytes(),'independent')
    faults=[items[0]+patch,patch[:1]+bytes([patch[1]^1])+patch[2:],
        bytes([52])+patch[1:],patch[:5]+struct.pack('<f',np.inf)+patch[9:],patch[:-1]]
    for i,buf in enumerate(faults):
        z=out/('bad%d.bin'%i)
        z.open('xb').write(buf)
        call('patch',a,z,out/('bad%d.st'%i),ok=False)
    task=System(data,'hcsn');x=inputs(data);mass=two(x)
    H=np.column_stack([task.h,mass])
    rows=H.astype('<f4')
    ix=task.active(task.pairs[:4])
    def eval32(f,w):
        with tempfile.TemporaryDirectory(dir=out)as temp:
            inp=Path(temp)/'rows.f32'
            target=Path(temp)/'out.f32'
            inp.open('xb').write(rows.tobytes())
            call('eval',f,inp,target)
            y=np.frombuffer(target.read_bytes(),'<f4').reshape(len(rows),2)
            z=np.zeros_like(y)
            for j in range(26):z+=rows[:,j,None]*w[None,:,j]
            need(z.tobytes()==y.tobytes(),'F32 order')
            return y[:,1]-y[:,0]
    o=eval32(a,old);q=eval32(b,expected)
    need(np.array_equal(o,eval32(c,old)),'restore scores')
    # Rounded inputs and a sequential F32 head. The comparisons use F64.
    picked,g=choose(mass.astype('f4').astype(float),o.astype(float),q.astype(float))
    baseline=H@old.astype(float).T
    reference=H@expected.astype(float).T
    v,rg=choose(mass,baseline[:,1]-baseline[:,0],reference[:,1]-reference[:,0])
    excess=task.sign[ix]*picked[ix]-task.mu[ix]
    rec=dict(source=sha(code.read_bytes()),rust=version,reader=safetensors.__version__,
        header=len(HEADER),prior=sha(raw),child=CHILD,undo=sha(c.read_bytes()),patch=sha(patch),
        edits=len(items),numeric_changes=int(np.sum(expected!=old)),negative_zero_changes=int(np.sum(expected==old)-(52-len(idx))),
        guard_failures=int((excess<0).sum()),min_excess=float(excess.min()),
        scores_different=int(((picked>0)!=(v>0)).sum()),route_differences=int(((rg>0)!=(g>0)).sum()),
        original_rows=len(H),checked_rows=len(ix),malformed_refused=len(faults),
        actual_static_hits=int(((picked[task.st]>0)==(task.y[task.st]>0)).sum()),
        max_abs_gap=float(abs(picked-v).max()),patch_hex=patch.hex())
    save(out,'store_check.json',rec)
    for f in (a,b):print(f.name,sha(f.read_bytes()),flush=True)
