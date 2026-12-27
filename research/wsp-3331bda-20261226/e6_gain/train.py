"""Prepare two support-matched comparison problems, excluding all independent parameters."""
from columns import *
from paths import *
def extract(f,path):
    b,A,r,t,loc,mask,new=costs(f)
    with np.load(path/'sol.npz',allow_pickle=False) as z:
        S=np.r_[mask,new[z['S']]]
        w=z['w']
    assert len(S)==len(np.unique(S))==50 and len(f.keys)==1386
    assert len(r)==3584 and np.all(w[np.setdiff1d(np.arange(147),S)]==0)
    return dict(A=A,rhs=r+2.**-22,R=np.sqrt(float(1-f.squares[1])),S=S,full=np.arange(147))
def main(f,root,target):
    target.mkdir(mode=0o700)
    table=extract(f,root)
    with (target/'linear.npz').open('xb') as file:np.savez(file,**table)
    info={}
    params={}
    for dim,k in [(50,'S'),(147,'full')]:
        tic=time.process_time_ns()
        u=sub(table['A'],table['rhs'],table[k])
        ms=(time.process_time_ns()-tic)/1.e6
        assert u is not None and np.linalg.norm(u)<=table['R']
        key='direct'+str(dim)
        info[key]=dict(cpu_ms=ms,norm=float(np.linalg.norm(u)),
              residual_max=float((table['rhs']-table['A']@u).max()))
        params[key]=u
    with np.load(root/'sol.npz',allow_pickle=False) as data:
        old=data['w']
        info['direct50'].update(max_vs_scan=float(np.max(np.abs(params['direct50']-old))),
                               changed_vs_scan=int(np.count_nonzero(params['direct50']!=old)))
    with (target/'direct.npz').open('xb') as file:np.savez(file,**params)
    note=dict(methods=info,digests={k:sha((target/(k+'.npz')).read_bytes()) for k in ('linear','direct')},
        source=sha(Path(__file__).read_bytes()),protocol=sha(Path('TRANSFER.zh.md').read_bytes()))
    print(note,dump(target/'direct.json',note))
if __name__=='__main__':main(Frozen(Path(sys.argv[1])),Path(sys.argv[2]),Path(sys.argv[3]))
