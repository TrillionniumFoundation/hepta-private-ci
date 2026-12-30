"""Distinguish common-input and common-state numerical comparisons."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_test import *
def run(root,so):
    core,mq=attach(root)
    hold,pos,neg,ops=init(core)
    w=stream_weights(hold,ops)
    device=Span(so,*w)
    cut=cutoffs(hold,ops)
    states=[(3,0)]+[(o,k)for o in (1,2)for k in range(H+1)]
    tests=[(a,n,g,v,neg)for (a,n),g,v,neg in itertools.product(states,(*range(33),33,63,255,2**64-1),range(4),range(2))]
    events=[x for a,n,g,v,h in tests for x in (RESET,(0,a,0),(n,0,0),(g,v,h))]
    device.reset()
    first=device.state
    vals=compare(device,w,events)
    entering=np.vstack((np.array(first,dtype='u8')[None,:],vals[3:-1:4,:2]))
    b,r=np.array(entering/Q,dtype='f4').T
    b,r=advance(core,b,r,k=DELAY)
    a,n,g,v,neg=np.asarray(tests,dtype='u8').T
    b,r=op(core,b,r,a)
    b,r=masked(core,b,r,n)
    b,r=masked(core,b,r,np.minimum(g,LIMIT))
    b,r=op(core,b,r,np.where(neg,0,v))
    paired=vals[3::4]
    assert np.array_equal(paired[:,2],response(b,cut))
    diff=[float(np.max(abs(x.astype(float)-paired[:,i]/Q)))for i,x in enumerate((b,r))]
    assert max(diff)<float(2*EPS)
    return dict(matched=len(b),peak_b=diff[0],peak_r=diff[1],source=sha(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(run(*(Path(a).resolve()for a in sys.argv[1:])),sort_keys=True,separators=(',',':')))
