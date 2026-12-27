from problem import *
from shrink import alterations
G=3.25e-5
def design(c,x,ids):
    gap,z,h,pre,A=forward(c,x)
    T=c.competition.copy()
    s=1/256
    u=z[c.index,3]
    T[:,3]*=(np.tanh((u+s)/2)-np.tanh((u-s)/2))/(2*s)
    chord=(np.tanh(pre+s)-np.tanh(pre-s))/(2*s)
    W=(T@A[:,:48])*chord[c.index]
    full=np.column_stack(((T[:,:,None]*h[c.index,None,:]).reshape(len(T),196),
                         (W[:,:,None]*c.features[c.index,None,:]).reshape(len(T),4128)))
    rhs=G-gap+full[:,ids]@x[ids]
    norm=np.maximum(1.e-12,np.linalg.norm(full[:,ids],axis=1))
    C=full/norm[:,None];rhs=rhs/norm
    K=C[:,ids]@C[:,ids].T
    K[np.diag_indices_from(K)]+=2**-34
    L=np.linalg.cholesky(K)
    y=nnls(L.T,solve_triangular(L,rhs,lower=True),maxiter=2048)[0]
    active=y>1.e-8
    return C[active],y[active]

def update(c,x,ids,n=14,margin=G):
    prior=np.zeros(4324)
    prior[ids]=x[ids]
    z=move(c,ids,prior,margin,n)
    return z

def quality(c,x):
    gap=forward(c,x)[0]
    return np.linalg.norm(x)+200*np.linalg.norm(np.minimum(gap-G*.96,0))

def exchange(c,x,ids,n=5,steps=8):
    value=quality(c,x)
    for j in range(steps):
        V,y=design(c,x,ids)
        offers=alterations(ids,V,y,n)
        choices=[]
        for r,k in offers:
            slots=ids.copy();slots[r]=k;slots.sort()
            z=update(c,x,slots,8)
            choices.append((quality(c,z),slots,z))
        val,ii,z=min(choices,key=lambda r:r[0])
        z1=update(c,z,ii)
        v=quality(c,z1)
        if v+2.e-7>=value:break
        x=z1;ids=ii;value=v
    return x,ids

def choose(c,x,ids,n=3):
    V,y=design(c,x,ids)
    remove=alterations(ids,V,y)[:n]
    choices=[]
    for j in remove:
        slots=np.delete(ids,j)
        z=update(c,x,slots)
        choices.append((quality(c,z),z,slots))
    return min(choices,key=lambda t:t[0])[1:]

def grow(c,x,ids,n=5):
    V,y=design(c,x,ids)
    K=V[:,ids]@V[:,ids].T
    K[np.diag_indices_from(K)]+=2**-32
    L=solve_triangular(np.linalg.cholesky(K),V,lower=True)
    score=(V.T@y)**2/(1+(L*L).sum(0))
    score[ids]=0
    choices=[]
    for j in np.argsort(-score)[:n]:
        slots=np.sort(np.r_[ids,j])
        z=update(c,x,slots)
        choices.append((quality(c,z),z,slots))
    return min(choices,key=lambda t:t[0])[1:]

def run(key,seq=(0,)):
    c,ids,x=initial(key)
    z=update(c,x,ids)
    rows=[]
    for it in seq:
        while len(ids)<it:
            z,ids=grow(c,z,ids)
        while len(ids)>max(30,it):
            z,ids=exchange(c,z,ids,n=9)
            rows.append((ids,z))
            if quality(c,z)>.646:break
            z,ids=choose(c,z,ids)
    return rows
