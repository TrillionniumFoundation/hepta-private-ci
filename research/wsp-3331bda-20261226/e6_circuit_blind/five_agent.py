"""Find a bridge + signed protocol despite one unknown READ or REPAIR drift.

No actor, known routing, answers, or remote interfaces are used here.
"""
import decode as alg
import integer as fp
from decode import np,need,combinations
from itertools import product
from fractions import Fraction
from subprocess import run

BITS=24
U=fp.U
STEP=1<<(fp.S-BITS)
R=STEP//2+100000
PAIRS=np.array(list(alg.permutations(range(4),2)),dtype=np.int64)


def fixed_rows(exe,tensors,x):
    assert x.shape==(3,85)
    words=[]
    for block,maximum in zip((x,*alg.unpack(tensors)),(1,1,1,.5,1),strict=True):
        need(np.max(abs(block))<=maximum)
        words.extend(round(Fraction(w)*U)for w in block.flat)
    words.extend([len(alg.CROSS),*alg.CROSS.flat])
    payload=fp.anchors()+' '.join(map(str,words))+'\n'
    result=run([str(exe)],input=payload.encode(),stdout=-1,check=True)
    return np.frombuffer(result.stdout,dtype='=i8').reshape(len(alg.CROSS),3,8)


def overlap(four):
    """All pairs within 2R in every coordinate. Bucket positions are exact."""
    width=2*R+1
    hits=set()
    for off in product((0,width),repeat=4):
        bins=(four+off)//(2*width)
        tag=np.ascontiguousarray(bins).view('V32').ravel()
        index=np.argsort(tag)
        dup=np.flatnonzero(tag[index[1:]]==tag[index[:-1]])
        for a in dup:
            b=a+1
            while b<len(tag)and tag[index[b]]==tag[index[a]]:
                hits.add(tuple(sorted((int(index[a]),int(index[b])))))
                b+=1
    pairs=np.asarray(sorted(hits),dtype=np.int64).reshape(-1,2)
    i,j=pairs.T
    return pairs[np.max(abs(four[i]-four[j]),axis=1)<=2*R]


def remove_stop(record):
    need(record.dtype==np.int64 and record.ndim==1 and np.all(abs(record)<64<<BITS)
         and np.all(record>-(64<<BITS)))
    zeros=np.flatnonzero(record==0)
    need(len(zeros)>0)
    return np.sort(np.delete(record,zeros[0]))*STEP


class Five:
    def __init__(self,exe,tensors,g,T,confusion,plans,X9):
        need([alg.legal(*q)for q in plans]==[(0,),(0,1),(),(0,2),(0,2)])
        need(alg.repair_cache(T,alg.cache_reference(g))[0] is None)
        order,slots,x=alg.decode_codes(g,T,confusion,plans[:3],X9)
        z=[alg.features(p,s,alg.canonical(T,order),confusion)[np.argsort(slots)]
              for p,s in plans[3:]]
        self.slots=slots
        self.first=fixed_rows(exe,tensors,x)
        self.last=fixed_rows(exe,tensors,np.stack(z+[x[0]]))[:,:2,:4]
        a=self.first[:,0,PAIRS[:,0]].ravel()
        b=self.first[:,0,4+PAIRS[:,1]].ravel()
        t=self.first[:,2,4+PAIRS[:,1]].ravel()
        c=self.first[:,1,PAIRS[:,0]].ravel()
        d=self.first[:,1,4+PAIRS[:,1]].ravel()
        need(np.min(abs(t))>3000)
        self.signed=t
        self.fixed=np.column_stack((np.sort(np.column_stack((a,b,-b)),axis=1),abs(t)))
        self.sub=np.sort(np.column_stack((c,d,-d)),axis=1)

    def certificate(self):
        # Two triples can both survive insertion of one arbitrary value per
        # triple only if at least two members of their original triples match.
        pairs=overlap(self.fixed)
        i,j=pairs.T
        cols=np.array(list(combinations(range(3),2)))
        gap=None
        if len(pairs):
            left=self.sub[i][:,cols]
            right=self.sub[j][:,cols]
            gap=int(np.max(abs(left[:,:,None]-right[:,None,:]),axis=-1).min())
            need(gap>2*R)
        slopes=self.last[:,0]-self.last[:,1]
        u,v=np.triu_indices(4,1)
        slope=int(np.min(abs(slopes[:,u]-slopes[:,v])))
        need(slope>4*R)
        return dict(first_candidates=len(self.fixed),close_pairs=len(pairs),
               two_match_gap=gap,required_above=2*R,slope_min=slope,slope_above=4*R,
               step=STEP,dyadic=fp.S)

    def diagnose(self,records,command,sums):
        need(len(records)==3 and command in (0,1) and sums.shape==(2,))
        need(sums.dtype==np.int64 and np.all(sums<64<<BITS)and np.all(sums>-(64<<BITS)))
        one,two,end=map(remove_stop,records)
        need((len(one),len(two),len(end))==(3,4,2)and end[1]>=0)
        near=np.maximum(np.max(abs(self.fixed-np.r_[one,end[1]]),axis=1),
                        abs(self.fixed[:,3]+end[0]))<=R
        cand=np.flatnonzero(near)
        keep=np.zeros(len(cand),dtype=bool)
        for cols in combinations(range(4),3):
            keep|=np.max(abs(self.sub[cand]-two[list(cols)]),axis=1)<=R
        need(int(keep.sum())==1)
        row=int(cand[keep][0])
        sign=1 if (self.signed[row]>0)==bool(command)else -1
        h,r=divmod(row,len(PAIRS))
        wait,belief=map(int,PAIRS[r])
        options=[]
        for read,repair in alg.permutations(sorted({0,1,2,3}-{wait,belief})):
            diff=sums*STEP-self.last[h,:,wait]-self.last[h,:,repair]
            low,high=int(diff.max())-R,int(diff.min())+R
            if low>high:continue
            delta=int(two.sum())-int(self.first[h,1,wait])-int(self.first[h,1,read])
            bound=(delta-4*R,delta+4*R)
            if low>0 or high<0:
                if not bound[0]<=0<=bound[1]:continue
                effect='repair'
            elif bound[0]>0 or bound[1]<0:effect='read'
            else:effect='unresolved'
            options.append(((wait,read,repair,belief),effect,bound,(low,high)))
        need(len(options)==1)
        route,kind,read,repair=options[0]
        return (tuple(map(int,alg.CROSS[h])),np.array(route),sign),kind,read,repair
