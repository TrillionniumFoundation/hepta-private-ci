"""Check the independently compiled projections against bisection and small feasible perturbations."""
from pathlib import Path
import sys,tempfile,subprocess,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import pilot
from pilot import design,sha,run

PROBE="""
use std::io::{Read,Write};
type Law=[f64;256];
mod route{
    pub fn top(x:&[f64])->usize{
        let mut i=0;
        for j in 1..x.len(){if x[j]>x[i]{i=j;}}
        i
    }
}
"""
TEST="""
fn main(){
    let mut src=std::io::BufReader::new(std::io::stdin().lock());
    let mut sink=std::io::BufWriter::new(std::io::stdout().lock());
    let mut target=[0;1];
    while src.read(&mut target).unwrap()>0 {
        let mut p=[0.;256];
        for el in &mut p{
            let mut bytes=[0;8];
            src.read_exact(&mut bytes).unwrap();
            *el=f64::from_le_bytes(bytes);
        }
        let i=route::top(&p);
        for value in [false,true]{
            let out=project(&p,i,target[0] as usize,value);
            for x in out.law{sink.write_all(&x.to_le_bytes()).unwrap();}
        }
    }
    sink.flush().unwrap();
}
"""
def check():
    import numpy as np
    rng=np.random.default_rng(14957)
    n=2048
    raw=rng.exponential(size=(n,256))
    raw[:256]=1.
    raw[256:512]=np.r_[2.,2.,2.,2.,1.,np.ones(251)*1.e-4]
    raw[512:768]=np.geomspace(1.,1.e-10,num=256)
    for idx in range(n):raw[idx]=np.roll(raw[idx],idx%256)
    p=raw/raw.sum(axis=1,keepdims=True)
    i=p.argmax(axis=1)
    j=(i+1+rng.integers(0,255,size=n))%256
    packed=b''.join(bytes([int(t)])+row.astype('<f8').tobytes() for t,row in zip(j,p))
    with tempfile.TemporaryDirectory(dir=Path(sys.argv[1])) as tm:
        tmp=Path(tm)
        design.build(tmp,PROBE+(D/'pool.rs').read_text().split('struct ProposalSet')[0]+TEST,'probe')
        out=subprocess.run([tmp/'probe'],input=packed,stdout=subprocess.PIPE,check=True)
    learned=np.frombuffer(out.stdout,'<f8').reshape(n,2,256)
    assert np.all(learned.argmax(axis=2)==j[:,None])
    rows=np.arange(n)
    report={}
    for mode in [0,1]:
        q=learned[:,mode].copy()
        q[rows,j]-=2.**(-40)
        q[rows,i]+=2.**(-40)
        vals=np.log(p) if mode else p.copy()
        lo=vals[rows,j].copy()
        hi=vals[rows,i].copy()
        for step in range(65):
            m=(lo+hi)/2.
            residual=m-vals[rows,j]-np.maximum(vals-m[:,None],0.).sum(axis=1)
            lo=np.where(residual<0,m,lo)
            hi=np.where(residual<0,hi,m)
        center=(lo+hi)/2.
        result=np.minimum(vals,center[:,None])
        result[rows,j]=center
        if mode:
            result=np.exp(result)
            result=result/result.sum(axis=1,keepdims=True)
        error=np.max(np.abs(q-result))
        norm=np.max(np.abs(q.sum(axis=1)-1.))
        assert error<2.e-12 and norm<2.e-12 and q.min()>0
        assert np.max(q.max(axis=1)-q[rows,j])<2.e-15
        gap=0.
        # For differentiable convex objectives, every feasible direction should have nonnegative derivative.
        gradients=[1.+np.log(q/p)] if mode else [q-p,-p/q]
        for _ in range(24):
            u=rng.random(p.shape)
            u[rows,j]=u.max(axis=1)+rng.random(n)
            u/=u.sum(axis=1,keepdims=True)
            for g in gradients:
                gap=max(gap,float(-((u-q)*g).sum(axis=1).min()))
        assert gap<2.e-10
        report[['euclidean_and_kl_p_q','kl_q_p'][mode]]=dict(max_error=float(error),max_mass_error=float(norm),
                         worst_negative_direction=gap,objectives=len(gradients),n=n,proposals_each=24)
    return dict(results=report,inputs=sha(packed),emitted=sha(out.stdout))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(check(),sort_keys=True,indent=1))
