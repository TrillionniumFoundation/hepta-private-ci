"""Exact alias search on the released positive-support panel."""
from foundation import *
from itertools import combinations
from scipy.linalg import qr


def equivalences(U):
    out=[]
    for j,k in combinations(range(U.shape[1]),2):
        a,b=U[:,j],U[:,k]
        if np.array_equal(a,b):out.append([j,k,1])
        elif np.array_equal(a,2*b):out.append([j,k,2])
        elif np.array_equal(2*a,b):out.append([j,k,.5])
        elif np.array_equal(a,-b):out.append([j,k,-1])
    return out


def info(X):
    Y=np.column_stack((X,np.ones(len(X))))
    B=Y[:,[k for k in range(86)if k not in (6,75)]]
    print('aliases',equivalences(Y),'constant',np.flatnonzero(np.ptp(Y,axis=0)==0).tolist())
    print('small groups',[(j,len(np.unique(z)))for j,z in enumerate(Y.T)if len(np.unique(z))<=3])
    u,s,v=np.linalg.svd(B,full_matrices=False)
    keep=[k for k in range(86)if k not in (6,75)]
    for i,row in enumerate(v[-5:]):
        print(float(s[i-5]),[keep[j]for j in np.flatnonzero(abs(row)>.001)])
    for j in (43,76,86):
        A=Y[:,:j]
        scale=np.linalg.svd(A,compute_uv=False)
        r=int(np.sum(scale>1.e-12))
        print('rank',j,r,scale[-6:].tolist())
        ix=qr(A,mode='economic',pivoting=True)[2]
        for k in ix[r:]:
            z=np.linalg.lstsq(A[:,ix[:r]],A[:,k],rcond=1.e-16)[0]
            print('relation',int(k),[(int(i),float(round(x,7)))for i,x in
                zip(ix[:r],z,strict=True)if abs(x)>.001])
    print('delay signatures',np.unique(X[:,15:36:4],axis=0).shape[0])


if __name__=='__main__':
    f,w=open_train()
    info(matrix(f,w))
