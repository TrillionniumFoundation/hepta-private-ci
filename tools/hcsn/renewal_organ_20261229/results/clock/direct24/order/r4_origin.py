"""Optional independent replay on the frozen parent and authorized source files only."""
from pathlib import Path
import sys,json,hashlib,types
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(HERE),str(ROOT),str(ROOT.parent)]
from hcsn.clock_organ_20261230.model import load_cells,ARTIFACT_SHA256
from hcsn.leased_stem_20261230.model import affine_coefficients

PINS={'r2_tasks.py':'6cd2d355c6d5da21ca315413d9822a61ca8506686eb26dca902d3a18a2f51db4',
 'r2_vec.py':'3d9ac1a2c98770e600058b762e440e74f005b32e95595d7b552c601b39745b88',
 'r2_assign.py':'a8796d9f123eb59576dc719c95949522fbd4449023ab476a24d196c9d80ab503',
 'direct24.json':'330d8f9f738cf23006c623e8bad920a7774d00ca1df23b99fea42afc548029a9'}
for k,h in PINS.items():
    assert hashlib.sha256((ROOT/k).read_bytes()).hexdigest()==h,k
from r2_tasks import HELDOUT_SCENARIOS as laws
fields=json.loads((ROOT/'direct24.json').read_text())
assert fields['binding']['parent']==ARTIFACT_SHA256
assert fields['nonzero']['prior_hcsn']==2
assert fields['margin']['prior_hcsn'][0]>0 and fields['margin']['prior_hcsn'][1:]==[0]*3

def table():
    rows=[]
    cells=load_cells()
    assert tuple(cells)==('fast','slow')
    for cell in cells.values():
        q=cell.core; by=[]
        for s in (-1.,0.,1.):
            v=np.array([s,1.,0.,0.])/np.sqrt((s*s+1)/4+cell.config.rms_eps)
            f=affine_coefficients(q['blocks.0.drive.weight']@v,q['blocks.0.time.bias'].astype(float),.02,1.)
            by.append(np.stack([f[k] for k in ('db','g','rb','da','ra')]))
        rows.append(np.stack(by))
    return np.stack(rows,axis=1)


import r4_exact as I
import r4_live as h
from r4_dev import witness,reference
weights=h.load()
assert [(law.length,law.reliability,law.hazard,law.switches)for law in laws]==[
    (n,p/20,h/8,s) for _,n,p,h,s in I.LAWS]
q=table()
assert np.array_equal(np.array(json.loads((HERE/'r4_affine.json').read_text())),q[:,:,:,:2].transpose(1,0,2,3))
# Replace only the table import by this independently recomputed table.
shim=types.ModuleType('clock_fast')
shim.table=table
sys.modules['clock_fast']=shim
from r2_vec import trace,initial

def replay():
    cells=load_cells()
    assert tuple(cells)==('fast','slow')
    info={}
    mat=np.zeros((4,32));mat[0,0]=1
    for name,c in cells.items():
        k=c.core
        assert np.array_equal(k['input_projection.weight'],mat)
        assert np.array_equal(k['input_projection.bias'],[0,1,0,0])
        assert not k['blocks.0.time.weight'].any()
        assert not k['blocks.0.drive.bias'].any()
        assert c.config.layers==1 and c.config.dt_min==.02 and c.config.dt_max==1.
        assert c.config.initial_boundary==c.config.initial_ready==.5
        info[name]=c.identity
    b,d=initial()
    calls=0;gap=0.;total=0;vmin=1.;edited=0
    for n in (64,96,128):
        x=np.arange(n)
        rows=np.stack([np.where(x>=n-2,1,-1),np.where(x%2==1,1,-1),
            np.where((x*37+13)%57<25,1,-1),np.ones(n),np.where(x<n//4,-1,1)]).astype('i1')
        if n==64:
            demo=witness();p=demo['plus_count'];suffix=demo['tail16']
            w=np.array([1 if (suffix>>t)&1 else -1 for t in range(15,-1,-1)],'i1')
            lo=[1]*p+[-1]*(48-p)
            hi=[1,-1]*min(p,48-p)+([1]*(2*p-48)if p>=24 else[-1]*(48-2*p))
            rows=np.vstack((rows,np.r_[lo,w],np.r_[hi,w])).astype('i1')
        rows=np.vstack((rows,-rows))
        v,_=trace(rows,b,d)
        assert np.array_equal(v[:len(v)//2],-v[len(v)//2:])
        for i,r in enumerate(rows):
            row=[]
            for cell in cells.values():
                state=cell.initial()
                for j,o in enumerate([*r,0]):
                    inp=np.zeros(32)
                    if j<n:
                        inp[0]=o
                        inp[1:]=((np.arange(31)+i+j)%9-4)/4
                    _,state,_=cell.step(inp,state,elapsed=1.)
                    calls+=1
                row.extend([float(u[-1,0]-u[-1,1])for u in (state.boundary,state.ready)])
            diff=float(abs(v[i]-row).max())
            gap=max(gap,diff)
            assert diff<=1.e-12
            margin=np.dot(fields['margin']['prior_hcsn'],row)
            old=1 if margin>0 else -1
            t=0
            for s in r.tolist():t=h.feed(t,s)
            y=h.act(t,old,weights)
            assert (t,y)==reference(r.tolist(),1 if v[i,0]>0 else -1)
            edited+=int(y!=old)
            vmin=min(vmin,float(abs(margin)))
            total+=1
    return dict(origins=PINS,core_hashes={k:hashlib.sha256((ROOT.parent/'hcsn'/k/'model.py').read_bytes()).hexdigest()
       for k in ('leased_stem_20261230','clock_organ_20261230')},cell_ids=info,rows=total,
       compared_votes=total*2,changes=edited,forward_calls=calls,max_gap=gap,min_abs_score=vmin,
       affine_sha256=hashlib.sha256((HERE/'r4_affine.json').read_bytes()).hexdigest())
if __name__=='__main__':print(json.dumps(replay(),indent=1,sort_keys=True))
