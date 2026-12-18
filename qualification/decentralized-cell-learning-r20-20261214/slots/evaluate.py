"""Ablate covariance preconditioning before adding constraints."""
from slot import *

def evaluate(args):
    H,Y,F,skip,idx,M,L,p,t,n=slot_inputs(args.work,args.archive,args.index)
    P,D,A,U,Q=whiten(H,M)
    ans={}
    for name in ['free','refined','teacher','protected','wide']:
        initial=head(n[name])
        ans[name]={}
        for metric,dual in [('ordinary',L),('whitened',Q)]:
            W=null(initial,M,dual)
            diag,pairs=scan(H,Y,skip,W)
            ans[name][metric]=dict(**diag,norm=float(np.linalg.norm(W)),
                change=float(np.linalg.norm(W-initial)),max_tie=float(np.max(np.abs(M@W.ravel()))))
    return ans

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=parser().parse_args()
    result=evaluate(args)
    if args.verify:
        assert result==json.loads((SLOT_BASE/'projection.json').read_text())
        print('verified coordinate ablation')
    else:print(json.dumps(result,indent=2,sort_keys=True))
