"""Integer lower bounds for all sign combinations. No floating matrix product in the proof itself."""
from prove import *

S=1<<23
POWER=5
N=19
QERROR=(20*1024+512)*S
RERROR=(S*S)//1024
LIMIT=(1<<63)-1

def ints(x):
    # Multiplication by a power of two is exact and int64 conversion truncates toward zero.
    assert x.dtype==np.float64 and np.isfinite(x).all() and np.max(np.abs(x))<=128.
    return np.ldexp(x,23).astype('i8')

def audit(H,Y,F,W,R,require=True):
    V=np.concatenate([W[None],np.ldexp(R,-POWER)])
    assert V.shape==(N+1,7,129)
    A=ints(V)
    amp=np.abs(A).sum(axis=0)
    # Absolute input and row bounds ensure safe int64 accumulation before measuring weighted sums.
    assert (N+1)*129*128*S<=LIMIT
    assert int(amp.sum(axis=1).max())+(N+1)*129<=512*S
    assert 128*S*512*S<=LIMIT and 8*2048*S*S<LIMIT
    ix,js=np.nonzero(Y!=F)
    assert len(ix)==N and H.shape==(len(Y),48,128)
    common=pair=LIMIT
    peak=l1=0
    for i in range(0,len(Y),128):
        y=Y[i:i+128].ravel().astype('i8')
        x=np.column_stack([H[i:i+128].reshape(-1,128),np.ones(len(y))])
        X=ints(x)
        XA=np.abs(X)
        l1=max(l1,int(XA.sum(axis=1).max())+129)
        assert l1<=1024*S
        peak=max(peak,int((XA@amp.T).max()))
        assert peak<2047*S*S and peak+QERROR<2048*S*S
        # Each seven-class block includes one center and 19 signed contributions.
        scores=(X@A.reshape(140,129).T).reshape(-1,20,7)
        assert scores.dtype==np.int64
        diff=scores[np.arange(len(y)),:,y][:,:,None]-scores
        penalty=np.abs(diff[:,1:]).sum(axis=1)
        gap=diff[:,0]-penalty
        gap[np.arange(len(y)),y]=LIMIT
        for j in np.flatnonzero((ix>=i)&(ix<i+128)):
            z=int((ix[j]-i)*48+js[j])
            alt=int(F[ix[j],js[j]])
            gap[z,alt]=LIMIT
            diag=int(diff[z,1+j,alt])
            worst=diag+abs(diag)-int(penalty[z,alt])-abs(int(diff[z,0,alt]))
            pair=min(pair,worst)
        common=min(common,int(gap.min()))
        if i%4096==0:print('checked',i,common,pair,file=sys.stderr,flush=True)
    deduction=2*(QERROR+RERROR)
    if require:assert min(common,pair)>deduction
    return dict(scale=S,power=POWER,denominator=S*S,weighted_peak=peak,upper_l1_x=l1,
        upper_l1_v=int(amp.sum(axis=1).max())+20*129,center_and_axis_l1_limit=512,
        input_l1_limit=1024,quantization_reserve=QERROR,formation_and_score_reserve=RERROR,
        common_integer=common,switch_integer=pair,common_certified=common-deduction,
        switch_certified=pair-deduction,number_of_masks=1<<N,inequalities=int(Y.size*6),
        model_arrays=canonical(dict(center=W,axes=R)))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    sub=argparse.ArgumentParser()
    sub.add_argument('--work',type=Path,required=True)
    sub.add_argument('--verify',action='store_true')
    args=sub.parse_args()
    H,d=aligned(args.work)
    r=audit(H,d['truth'],d['forced'],*obtain())
    if args.verify:
        assert r==json.loads((SLOT_BASE/'integer.json').read_text())
        print('verified integer bounds for 524288 sign choices')
    else:print(json.dumps(r,sort_keys=True,indent=2))
