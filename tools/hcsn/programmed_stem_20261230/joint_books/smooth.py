"""From pinned COL1 weights to suffix counts, continuation counts and forecasts."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_story')]
from control import np,digest,check
from sparse_read import Sparse,Summary,MAGIC,ROW

def continuation(blocks,h):
    # A distinct entry at order j+1 gives one left predecessor to (context_j,byte).
    out=[]
    for depth in range(h):
        source=blocks[depth+1]
        r=np.zeros(len(source),ROW)
        r['order']=depth
        r['history']=source['history']&np.uint64((1<<(8*depth))-1)
        r['column']=source['column']
        r=r[np.lexsort((r['column'],r['history']))]
        i=np.r_[0,1+np.flatnonzero((np.diff(r['history'])!=0)|(np.diff(r['column'])!=0))]
        z=r[i]
        z['value']=np.diff(np.r_[i,len(r)])
        check(z['value'].max()<=256 and z['value'].sum()==len(source),'predecessors')
        out.append(z)
    return out+[blocks[h]]

class Model(Sparse):
    def __init__(self,blocks,c):
        super().__init__(blocks,c.original.alpha)
        self.N=int(blocks[0]['value'].sum())
        self.D=c.discount
        self.rows=self.rows[:]
        raw=MAGIC+np.concatenate(blocks).tobytes()
        self.measure=dict(entries=[len(b) for b in blocks],file=digest(raw),bytes=len(raw))
    def conditional(self,keys,n,skip=False):
        p=np.broadcast_to(self.zero,(len(n),256)).copy()
        prev=np.full(len(n),self.N,'<i8')
        redundant=np.zeros(len(n),'u1')
        for i,(allkeys,start,length,den,col,val) in enumerate(self.rows,1):
            key=keys[i-1]
            j=np.minimum(np.searchsorted(allkeys,key),len(allkeys)-1)
            good=np.flatnonzero((n>=i)&(allkeys[j]==key))
            idx=j[good]
            total=den[idx]-length[idx]
            if skip:
                check((total<=prev[good]).all(),'subsets')
                keep=total!=prev[good]
                redundant[good[~keep]]+=1
                prev[good]=total
                good,idx,total=good[keep],idx[keep],total[keep]
            if not len(idx):continue
            size=length[idx]
            gather=np.repeat(good,size)
            positions=np.repeat(start[idx]-np.cumsum(size)+size,size)+np.arange(len(gather))
            if skip:
                p[good]*=size[:,None]
                p[gather,col[positions]]+=val[positions]
                p[good]/=den[idx,None]
            else:
                p[good]*=(self.D*size)[:,None]
                p[gather,col[positions]]+=val[positions]-self.D
                p[good]/=total[:,None]
        return p,redundant

def produce(blocks,c):
    bank={'raw':Model(blocks,c),'kn4':Model(continuation(blocks,4),c),'kn8':Model(continuation(blocks,8),c)}
    b=blocks[1]
    bi=np.full((256,256),c.original.alpha)
    bi[b['history'],b['column']]+=b['value']
    bank['bigram']=bi/bi.sum(axis=1,keepdims=True)
    return bank

def evaluate(data,c,bank):
    key,y,n=data
    stats={k:Summary() for k in ('bigram','wb4','wb8','skip','discount','kn4','kn8')}
    reused=[]
    for off in range(0,len(y),1024):
        s=slice(off,off+1024)
        k=key[:,s]
        stats['bigram'].add(bank['bigram'][k[0]],y[s])
        for d,p,_ in bank['raw'].predict(k,n[s],(4,8)):stats['wb'+str(d)].add(p,y[s])
        for m in ('skip','discount','kn4','kn8'):
            p,e=bank[m if m.startswith('kn') else 'raw'].conditional(k,n[s],m=='skip')
            if m=='skip':reused.append(e)
            stats[m].add(p,y[s])
    reuse=np.concatenate(reused)
    exact=reuse==0
    z=stats['wb8'].finish(exact)
    check(z==stats['skip'].finish(exact),'unchanged keys')
    strata={k:{m:stats[m].finish(mask) for m in ('wb4','wb8','skip','kn8')}
            for k,mask in [('0',exact),('1-2',(reuse>0)&(reuse<3)),('3+',reuse>=3)]}
    return dict(scores={m:v.finish() for m,v in stats.items()},groups=strata,
                redundant=np.bincount(reuse,minlength=9).tolist())

def no_samples(data,c):
    key,y,n=data
    stats={k:Summary() for k in ('prior','pair','triple')}
    for off in range(0,len(y),1024):
        s=slice(off,off+1024)
        bi,tri=c.hand(key[:,s],n[s])
        for m,v in zip(stats,[np.broadcast_to(c.original.manual,bi.shape),bi,tri]):
            stats[m].add(v,y[s])
    return {k:v.finish() for k,v in stats.items()}
