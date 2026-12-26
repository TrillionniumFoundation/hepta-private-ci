"""Check policies by independent enumeration of purchases, raw events and responses."""
import numpy as np
from window_control import BITS, GAIN, FEE, execute, schedule, marginal, SETS


def test():
    rng=np.random.default_rng(191)
    p=rng.dirichlet(np.full(256,.2),size=32).reshape(32,16,16)
    p[:16]=np.eye(256)[::17].reshape(16,16,16)
    q=marginal(p)
    for i in range(4):
        cell=2*BITS[:,i,None]+BITS[None,:,i]
        for k in range(4):
            assert np.max(abs(p[:,cell==k].sum(1)-q[:,cell==k].sum(1)))<1e-14
    checks=[]
    for neutral in (True,False):
        for pre in (True,False):
            if neutral and pre:
                continue
            plan=schedule(p,'preset' if pre else 'neutral' if neutral else 'feedback')
            loss=lambda fee:-GAIN+fee/256 if neutral else np.exp(fee/256-GAIN)
            options=[(p.sum(1)@loss(33)).min(1)]
            for i in range(4):
                for j in range(-1,4):
                    for k in range(-1,4):
                        if j==i or k==i or (pre and j!=k):
                            continue
                        total=np.zeros(len(p))
                        for event,m in enumerate((j,k)):
                            loc=BITS[:,i]==event
                            price=40+FEE[i]
                            if m==-1:
                                total+=(p[:,loc].sum(1)@loss(price+1)).min(1)
                            else:
                                for r in (0,1):
                                    a=p[:,loc&(BITS[:,m]==r)].sum(1)
                                    total+=(a@loss(price+FEE[m])).min(1)
                        options.append(total)
            assert len(options)==(17 if pre else 65)
            checks.extend(abs(plan['value']-np.min(options,0)))
            for row in range(len(p)):
                expected=0.
                for s in range(16):
                    def read(j):
                        return int(BITS[s,j])
                    response,fee,mask=execute(plan,row,read)
                    # Compare every alternate event that agrees on the paid bits.
                    for z in range(16):
                        if z&mask==s&mask:
                            assert execute(plan,row,lambda j:int(BITS[z,j]))==(response,fee,mask)
                    expected+=p[row,s]@loss(fee)[:,response]
                checks.append(abs(expected-plan['value'][row]))
    assert max(checks)<2e-14
    print(dict(plans=len(checks),branches=3*32*16,max_error=float(max(checks))))


if __name__=='__main__':
    test()
