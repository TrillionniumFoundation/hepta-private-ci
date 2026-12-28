"""Can waiting more often explain the feedback gain? Same pre-calibration folds."""
from reserve import *
def run():
    arms=['unconditional','require_two','require_three','match_two','all_same','link_choice']
    results=defaultdict(list)
    def utility(te,a,c):
        best=a[:,5,None]
        nonzero=a[:,1:4]!=0
        yes=(a[:,1:4]==best).sum(1)
        choices=np.column_stack([best[:,0],np.where(nonzero.sum(1)>=2,best[:,0],0),
            np.where(nonzero.sum(1)>=3,best[:,0],0),np.where(yes>=2,best[:,0],0),
            np.where(yes>=3,best[:,0],0)])
        truth=y[te,None]
        cash=profit(choices,truth,c)
        owners=d.owner[te]
        u=np.stack([cash[owners==i].mean(0) for i in np.unique(owners)]).sum(0)
        return np.stack([u,(choices==truth).sum(0),((choices!=0)&(truth==0)).sum(0)],axis=1)
    for f,te,a,_,_ in streams():
        link,calib,tags=calibrate(f)
        for c in (0,1,2):
            choose=utility(link,calib,c)[:,0].argmax()
            measures=utility(te,a,c)
            for k,name in enumerate(arms):
                results[str(c)+'_'+name].append(measures[k if k<5 else choose])
    return {k:[round(float(u)/348,8),int(h),int(f)] for k,v in results.items() for u,h,f in [np.sum(v,axis=0)]}
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run(),sort_keys=True,indent=2))
