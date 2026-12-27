from cases import *
from diagnose import diagnostics


def more(p,nodes,route):
    tree,(A,b)=sc.system(p,nodes,route,'direct')
    states,actions,labels=na.check(p,tree)
    actions.update({k:4+int(v) for k,v in labels.items()})
    extra=[]
    scales=[]
    for k,a in actions.items():
        s=states[k]
        pred=nodes[k][1]
        h=inputs(p,s,pred)
        x=np.r_[CTX.public_features(p,s),pred['mass'],pred['bank']]
        for j,v in enumerate(CTX.legal(p,s)):
            if not v or j==a or (a not in (1,2,3) and j not in (1,2,3)):
                continue
            z=np.zeros(3)
            if 1<=a<=3:z[a-1]+=1
            if 1<=j<=3:z[j-1]-=1
            scales.append(np.linalg.norm(np.outer(z,h)))
            extra.append(np.outer(z,x).ravel())
    return np.column_stack([A*np.array(scales)[:,None],np.stack(extra)]),b*np.array(scales)


def direct(m,y):
    sizes=np.linalg.norm(m,axis=1)
    if np.any((sizes==0)&(y>0)):return None
    keep=sizes>0
    x,info=na.solve(m[keep]/sizes[keep,None],y[keep]/sizes[keep],'direct')
    if min(m@x-y)<-0.0001:return None
    return x


if __name__=='__main__':
    worlds,proposals=routes()
    for i in (675,1731):
        p=worlds[i];nodes=sc.first(p)
        A,b=more(p,nodes,proposals[i])
        rows=[]
        for j in range(255):
            t=np.r_[np.arange(147),147+j]
            d=direct(A[:,t],b)
            if d is not None and np.linalg.norm(d)<.625:rows.append((np.linalg.norm(d),j//85,j%85,d[-1]))
        print(i,len(rows),sorted(rows)[:10])
