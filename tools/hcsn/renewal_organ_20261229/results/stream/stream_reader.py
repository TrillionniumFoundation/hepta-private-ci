"""Frozen conditional reader for six HIA comparison labels, standard library inference."""
import math,struct,hashlib

Q=1<<24
N=6
EXPERTS=('syntax','history','signature','repeat','pattern','literal')
CONTROLS=('key_KT','signature_KT','syntax_equal','history_KT','syntax_within_file')
MIX=('static','bayes','single_8','single_128','two_scales','single_state','hcsn','regret_mix')
METHODS=EXPERTS+CONTROLS+MIX
def check(ok):
    if not ok:raise ValueError('reader consistency')
def bank():
    # Nominal dt=.525, drive on the 257-element closed grid.
    out=[]
    for i in range(257):
        x=.825-i/256
        h=max(x,0.)
        t=math.exp(-h)
        gap=-math.expm1(-h)
        call=gap**2*((469/2474)*(2+t)+(2944/11133)*(3+2*t+t*t))+(640/3711)*(h*math.exp(-4*h)-gap)
        put=(1+3*h)*math.exp(-3*h)
        hit=(.625+.5*h)*t*t if x>=0 else 1-.375*math.exp(2*x)
        dt=.525
        rare=.5+hit
        eq=.5/rare
        db=math.exp(-.75*dt)
        da=math.exp(-rare*dt)
        dist=abs(rare-.75)*dt
        g=.1875*hit*dt*max(da,db)*(-math.expm1(-dist)/dist if dist else 1.)
        steady=(3*min(1.,max(0.,call))+9*put+4*eq*hit)/16
        u=(1-db)*steady
        row=tuple(math.floor(Q*w) for w in (db,g,u-g*eq,da,(1-da)*eq,u))
        check(min(row)>=0 and sum(row[:3])<=Q and sum(row[3:5])<=Q and row[0]+row[-1]<=Q)
        out.append(struct.pack('<6I',*row))
    return b''.join(out)

def weighted(models,weights):
    return tuple(sum(a*b for a,b in zip(col,weights))for col in zip(*models))
def softmax(score):
    top=max(score)
    z=[math.exp(s-top)for s in score]
    total=sum(z)
    return tuple(v/total for v in z)
class Node:
    __slots__=('mass','visits','gate','route')
    def __init__(self):
        self.mass=[.5]*N
        self.visits=3.
        self.gate=0.
        self.route={}
    def dist(self):
        return tuple(u/self.visits for u in self.mass)
    def record(self,y):
        self.mass[y]+=1
        self.visits+=1

class Tree:
    """Local KT vs refined conditional, half prior per node."""
    def __init__(self):
        self.root=Node()
        self.pending=None
    def offer(self,keys):
        check(self.pending is None)
        node=self.root
        trail=[]
        for tag in keys:
            trail.append((node,node.dist()))
            child=node.route.get(tag)
            if child is None:
                child=node.route[tag]=Node()
            node=child
        refined=plain=node.dist()
        info=[]
        for branch,local in reversed(trail):
            info.append((branch,local,refined))
            a=1/(1+math.exp(max(-700.,min(700.,branch.gate))))
            refined=tuple(a*u+(1-a)*v for u,v in zip(local,refined))
            plain=tuple((u+v)/2 for u,v in zip(local,plain))
        self.pending=node,info
        return refined,plain
    def reveal(self,y):
        end,info=self.pending
        end.record(y)
        for branch,local,refined in info:
            branch.gate+=math.log(refined[y]/local[y])
            branch.record(y)
        self.pending=None

class Router:
    """Predict from public metadata and past evidence only."""
    def __init__(self,weights):
        check(weights==bank())
        self.rows=tuple(struct.iter_unpack('<6I',weights))
        self.experts=[Tree()for _ in EXPERTS]
        self.buckets=[{}for j in range(3)]
        self.long=[0.]*len(EXPERTS)
        self.fast=[0.]*len(EXPERTS)
        self.slow=[0.]*len(EXPERTS)
        self.short_loss=[0.]*3
        self.B=[Q//2]*len(EXPERTS)
        self.A=[Q//2]*len(EXPERTS)
        self.only=[Q//2]*len(EXPERTS)
        self.pending=None
        self.digest=hashlib.sha256()
        self.calls=0
        self.reset()
    def reset(self):
        check(self.pending is None)
        self.local=Tree()
        self.recent=[]
        self.h=[]

    def offer(self,key,features):
        check(self.pending is None)
        u,v,r,n,w,z,q,m,link,order,seen,a,b,c,d=features
        check(link==-1 or 0<=link<len(self.h))
        prev=-1 if link==-1 else self.h[link]
        root=(key,v,u,w)
        sig=(r,z,q,n,m)
        older=self.h[-1] if self.h else -1
        newest=tuple(self.h[-2:])
        reverse=tuple(reversed(self.recent[-4:]))+((-1,-1),)*(4-min(4,len(self.recent)))
        keys=(
            (key,root,sig,(prev,order),(c,d,seen),(a,b),newest),
            (key,*reverse),
            (key,root,sig,*reverse),
            (prev,order,key,(c,d),root,sig,older),
            ((d,seen),key,(b,c),a,root,sig,newest),
            ((v,z),key,(n,m),prev,(u,w),(r,q),newest))
        proposals=[tree.offer(x) for x,tree in zip(keys,self.experts)]
        experts=[e[0] for e in proposals]
        prior=[]
        for tbl,k in zip(self.buckets,(key,(root,sig),(key,older))):
            if k not in tbl:tbl[k]=Node()
            prior.append(tbl[k])
        control=[prior[0].dist(),prior[1].dist(),proposals[0][1],prior[2].dist(),self.local.offer(keys[0])[0]]
        weights=[[1/len(EXPERTS)]*len(EXPERTS),softmax(self.long),softmax(self.fast),softmax(self.slow),
                 softmax([(u+v)*.5 for u,v in zip(self.fast,self.slow)]),
                 softmax([8*u/Q for u in self.only]),softmax([8*u/Q for u in self.B])]
        mix=[weighted(experts,x)for x in weights]
        conservative=[mix[0],mix[1],mix[6]]
        mix.append(weighted(conservative,softmax(self.short_loss)))
        self.pending=key,prior,experts,conservative
        return experts+control+mix
    def reveal(self,y,callback=None):
        check(self.pending is not None and 0<=y<N)
        key,prior,experts,conservative=self.pending
        for node in prior:node.record(y)
        for tree in self.experts:tree.reveal(y)
        self.local.reveal(y)
        self.recent.append((key,y))
        self.h.append(y)
        for j,dist in enumerate(conservative):self.short_loss[j]+=math.log(dist[y])
        center=math.log(sum(p[y]for p in experts)/len(experts))
        for j,p in enumerate(experts):
            reward=math.log(p[y])
            self.long[j]+=reward
            self.fast[j]=self.fast[j]*(7/8)+reward
            self.slow[j]=self.slow[j]*(127/128)+reward
            drive=min(256,max(0,round(128+32*(reward-center))))
            row=self.rows[drive]
            db,g,rb,da,ra,flat=row
            x,y0,t=self.B[j],self.A[j],self.only[j]
            new=((db*x+g*y0+Q//2)//Q+rb,(da*y0+Q//2)//Q+ra,(db*t+Q//2)//Q+flat)
            check(min(new)>=0 and max(new)<=Q)
            if callback:
                new=callback(x,y0,t,drive,row,new)
            self.B[j],self.A[j],self.only[j]=new
            self.calls+=1
            self.digest.update(struct.pack('<7I',x,y0,t,drive,*new))
        self.pending=None
