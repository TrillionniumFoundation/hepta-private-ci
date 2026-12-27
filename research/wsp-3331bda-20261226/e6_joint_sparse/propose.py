"""Optional numerical proposals, independent of constructive edits and proof validation."""
from problem import *
from itertools import product
import warnings
SEED={'627': ([1.1909978927047717, 4.593146727008143, 0.0693623558855343, 0.8306830437209544, 4.685390913523808, 0.25490407509259416, 0.4699251952426954, 0.07053824726918913], 0.005013544388091977), '10': ([1.2711202585768424, 4.895449235896543, 0.07613318304946334, 0.8811463841968027, 5.008116766401337, 0.2485049442205081, 0.5053468614981625, 0.05713469044754461], 0.005796261238764371)}
FAR={'627': [1160, 1160, 1160, 1160, 1160, 1160, 7388, 3445, 8346, 1350, 1160, 1160, 1160, 1160, 1160, 1160, 1653, 1160, 1160, 1160, 1394, 1160, 1160, 1793, 1160, 1160, 1160, 1160, 1396, 5738, 2533, 6868, 2100, 1160, 1160, 21805, 1160, 1160, 1160, 1160, 1160, 1160, 13575, 1160, 1160, 2682, 1160, 1160], '10': [1160, 1160, 1160, 1160, 1160, 1160, 5624, 3323, 8478, 1349, 1160, 1160, 1160, 1160, 1160, 1160, 1465, 1160, 1160, 1160, 1348, 1160, 1160, 1871, 1160, 1160, 1160, 1160, 1407, 5749, 2536, 5046, 2136, 1160, 1160, 21909, 1160, 1160, 1160, 1160, 1160, 1160, 13540, 1160, 1160, 2147, 1160, 1160]}
J=np.array([11,25,31,40,44,57,66,79])
def criteria(key,side):
 c=initial(key)[0]
 T=c.competition[J].copy()
 states=c.index[J]
 assert np.array_equal(states,STATES[[0,1,2,3,5,6,7,8]])
 s=np.array([.18,0.,.088,.051,0.,0.,.26,.46])
 a=(1-np.tanh(s/2)**2)/2
 b=(np.tanh(s/2)-a*s)
 rhs=np.zeros(len(J))+15.e-6
 rhs-=b
 lo,hi=[(0.,.25),(.25,.5),(0.,.15),(.15,.20),(.20,.25)][side]
 a[0]=(np.tanh(hi/2)-np.tanh(lo/2))/(hi-lo)
 rhs[0]=15.e-6+np.tanh(lo/2)-a[0]*lo
 T[:,3]*=a
 return c,T,states,rhs
def oracle(c,T,states,m,l,full=False):
 X=c.features[states];Z=c.pre[states].T;Y=T*m[:,None]
 H=c.hidden[states].T
 W=O[:,:48].T
 ix=np.array([0,1,2,3,4,7,8,*range(76,86)]) if not full else np.arange(86)
 X=X[:,ix]
 start=np.stack([np.zeros(len(ix)),*[(X[1]-X[4])*s for s in (-1.4,1.4)],*[(X[0]-X[3])*s for s in (-.25,.25)]])
 if not full:start=start[:3]
 mask=np.array(list(product((0.,1.),repeat=4)))[:,None,:]
 if not full:mask=mask[:4]
 u=np.broadcast_to(start[:,None,None,:],(len(start),len(mask),48,len(ix)))
 for k in range(230 if full else 80):
    h=np.tanh(Z+u@X.T)
    v=h@Y
    d=v*mask
    if not full:d[...,:2]=np.where(v[...,:2]**2>l,v[...,:2],0)
    slope=((W+d)@Y.T*(1-h*h))@X
    rate=.34
    delta=u+rate*slope
    r=np.sqrt(l)
    q=np.sign(delta)*np.where(abs(delta)>r*(1+rate),abs(delta)/(1+rate),np.maximum(0.,abs(delta)-rate*r))
    u=q/np.maximum(1.,np.linalg.norm(q,axis=-1,keepdims=True)/R)
 h=np.tanh(Z+u@X.T)
 v=h@Y
 d=np.where(v*v>l,v,0.)
 r=np.minimum(1.,abs(u)/np.sqrt(l))
 cost=(u*np.where(r>0,u/np.where(r>0,r,1),0)).sum(-1)+(d*d).sum(-1)
 count=r.sum(-1)+np.count_nonzero(d,axis=-1)
 score=2*(((h-H[:48])@Y)*W+v*d).sum(-1)-cost-l*count
 ids=np.argmax(score.reshape(-1,48),axis=0)
 p=np.arange(48)
 hb=h.reshape(-1,48,len(J))[ids,p]
 db=d.reshape(-1,48,4)[ids,p]
 delta=(hb-H[:48])*(W@T.T)+hb*(db@T.T)
 best=score.reshape(-1,48)[ids,p]
 v49=Y.sum(0);d49=np.where(v49*v49>l,v49,0.)
 best=np.r_[best,np.maximum(0,v49*v49-l).sum()]
 cost=np.r_[cost.reshape(-1,48)[ids,p],d49@d49]
 count=np.r_[count.reshape(-1,48)[ids,p],np.count_nonzero(d49)]
 delta=np.vstack((delta,d49@T.T))
 assert np.max(abs(2*delta@m-cost-l*count-best))<1.e-8
 return best,delta,cost,count

def run(key,side,n=32):
 c,T,states,rhs=criteria(key,side)
 seed,l=SEED[key]
 m=np.array(seed)
 base=2*((T*c.logits[states]).sum(1)-rhs)
 obj=np.r_[base,R*R,np.ones(49)]
 cuts=[];counts=[]
 pivot=np.r_[m/l,1/l]
 lb=(pivot*.84);ub=(pivot*1.16)
 lb[[2,5,7]]=0.;ub[[2,5,7]]=pivot[[2,5,7]]*1.5
 lb[5]=min(lb[5],25)
 highest=None
 for it in range(n):
    b,delta,cost,count=oracle(c,T,states,m,l)
    val=-(R**2+base@m+b.sum())/l
    if highest is None or val>highest[0]:
        highest=val,m,l
    mat=np.column_stack((2*delta,-cost,-np.eye(49)))
    cuts.append(mat[count>0]);counts.append(count[count>0])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        lp=linprog(obj,A_ub=np.vstack(cuts),b_ub=np.concatenate(counts),bounds=list(zip(lb,ub))+[(0,None)]*49,
              method='highs',options={'threads':1})
    assert lp.success
    if val> -lp.fun-.0001:break
    v=lp.x[:9]
    if it<12:v=.67*v+.33*np.r_[m/l,1/l]
    l=1/v[8];m=v[:8]*l
 val,m,l=highest
 b=oracle(c,T,states,m,l,True)[0]
 if key=='627' and side in (2,3):
    q={6:44,14:183,31:388};extra=2
 elif key=='627' and side==4:
    q={6:50,14:234,31:477};extra=3
 else:
    q={6:85,14:350,31:540};extra=6
 caps=[int(np.ceil(z*10**6))+q.get(i,extra)for i,z in enumerate(b[:48])]
 return dict(multipliers=[round(float(v)*10**7)for v in m],price=float(l),caps=caps)


def proposals():
 out={}
 for key,sides in [('627',[2,3,4,1]),('10',[0,1])]:
    table=[run(key,side)for side in sides]
    m=[round(v*10**7)for v in [.72207,4.35549,0.,.56375,5.17001,0.,.23135,0.]]
    table.append(dict(multipliers=m,price=.007,caps=FAR[key]))
    out[key]=table
 return out


if __name__=='__main__':
 print(json.dumps(proposals(),indent=2,sort_keys=True))
