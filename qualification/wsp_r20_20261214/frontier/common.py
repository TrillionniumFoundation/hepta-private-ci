from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dormant'))
from program import Circuit,law,np,compile_edits,quality,control,gelu
from path_search import score_actions,calc
from partition import criterion

def load(path):
    c=Circuit(path)
    d=law.load(path/'R13/control/sample.npz')
    k,w=next((k,w) for name,k,w in compile_edits(c) if name=='linear_prior')
    assert (c.a.Hcur[:,:,k]==0).all()
    q=np.array(w,dtype='<f4').astype(float)
    assert np.allclose(q[0],-q[1],atol=0,rtol=0)
    h=np.stack([gelu(c.a.Z@r[:-2]+r[-2]) for r in q],-1)
    return c,d,h
