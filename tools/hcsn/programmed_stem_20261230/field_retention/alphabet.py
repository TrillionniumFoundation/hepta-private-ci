"""Exhaust all one-channel paths on the registered 2–4 event domain and compare observation fibers."""
from projection import *
def alphabet(root):
    os.environ['HEPTA_REPO_ROOT']=str(root)
    tempfile.tempdir=str(D)
    histories=[p for d in (2,3,4) for p in itertools.product((0,(1<<C)-1),repeat=d)]
    groups=[(0,0,h) for h in histories]
    h,r,t,calls=physical(groups)
    assert np.array_equal(h,np.repeat(h[:,:,:1],C,axis=2))
    table=h[:,:,0]
    report={}
    for name,subset in [('boundary',[0]),('ready',[1]),('theta',[2]),('joint',[0,1,2])]:
        X=table[:,subset]
        gap=np.max(abs(X[:,None]-X[None,:]),axis=2)
        gap+=np.eye(len(X))*10
        least=np.unravel_index(np.argmin(gap),gap.shape)
        iq=q(X)
        keys=np.unique(iq,axis=0)
        dist=np.max(abs(iq[:,None]-iq[None,:]),axis=2)
        dist+=np.eye(len(X),dtype='i8')*100*SCALE
        report[name]=dict(gap=float(gap.min()),Q20_gap=int(dist.min()),states=len(keys),
            witness=[[int(k!=0) for k in histories[i]] for i in least])
    return dict(table=report,history_count=len(histories),calls=calls,theta_bound=32/(1<<24),
                mean_known_depth_size=sum(d+1 for d in (2,3,4)))
if __name__=='__main__':
    report=alphabet(Path(sys.argv[1]).resolve())
    print(pack(report).decode())
