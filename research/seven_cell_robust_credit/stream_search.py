"""Generate integer witnesses by optimizing the distance gap on legal completions."""
import numpy as np

from seven_roles import check,neighbors


def flip(bank,x,starts=48):
    cls=neighbors(bank,x+bank[0][0][len(x):])[0]
    arr=np.array([row for row,_ in bank],dtype=np.int64)
    labs=np.array([v for _,v in bank])
    if len(set(labs))!=2:
        return None
    n=len(bank)
    pref=np.abs(arr[:,:len(x)]-x).sum(1)*n+np.arange(n)
    rest=arr[:,len(x):]
    d=rest.shape[1]
    if not d:
        return None
    rival=labs!=cls
    check(min(rival.sum(),(~rival).sum())>=4,"class counts")
    def margin(costs):
        return np.partition(costs[:,rival],3,axis=1)[:,3]-np.partition(costs[:,~rival],3,axis=1)[:,3]
    rng=np.random.default_rng(19705+d)
    points=np.vstack((rest[rival],rng.integers(0,256,size=(starts,d)),rng.integers(0,2,size=(starts,d))*255))
    cost=pref+np.abs(points[:,None,:]-rest).sum(2)*n
    observed=margin(cost)
    columns=np.arange(256,dtype=np.int64)[:,None]
    for rnd in range(4):
        for axis in rng.permutation(d):
            remaining=cost-n*np.abs(points[:,axis,None]-rest[:,axis])
            values=n*np.abs(columns-rest[:,axis])
            ranks=values[None,:,:]+remaining[:,None,:]
            delta=margin(ranks.reshape(-1,n)).reshape(len(points),-1)
            which=np.argmin(delta,axis=1)
            score=delta[np.arange(len(points)),which]
            choose=score<=observed
            points[choose,axis]=which[choose]
            cost[choose]=ranks[np.arange(len(points))[choose],which[choose]]
            observed[choose]=score[choose]
            if observed.min()<0:
                candidate=points[np.argmin(observed)].tolist()
                check(neighbors(bank,x+candidate)[0]!=cls,"second output")
                return [rest[0].tolist(),candidate]
        if rnd==1:
            points=points[:max(8,len(points)//3)]
            cost=cost[:len(points)]
            observed=observed[:len(points)]
    return None
