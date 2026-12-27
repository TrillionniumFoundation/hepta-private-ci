"""Minimum additional action changes, by integer hitting sets and dual cuts."""
from joint import *
from functools import lru_cache

LIMIT=2000000
MAXCUTS=256
ALL=list(range(151))
COLS=columns(UNION)


def hit(edges,budget):
    """Exact finite minimum hitting set. A dominating vertex can replace a dominated one."""
    edges=sorted(set(tuple(sorted(e)) for e in edges),key=lambda u:(len(u),u))
    masks=Counter()
    for j,e in enumerate(edges):
        require(len(e)>0,'empty edge')
        for s in e:
            masks[s]|=1<<j
    @lru_cache(maxsize=None)
    def visit(unmet):
        budget[0]+=1
        if budget[0]>LIMIT:
            raise OverflowError
        if not unmet:
            return ()
        edge=edges[(unmet&-unmet).bit_length()-1]
        candidates=sorted(edge,key=lambda u:(-(masks[u]&unmet).bit_count(),u))
        used=[]
        best=None
        for u in candidates:
            keep=unmet&~masks[u]
            if any((keep&v)==v for v in used):
                continue
            used.append(keep)
            sol=(u,)+visit(keep)
            if best is None or len(sol)<len(best):
                best=sol
        return best
    sol=visit((1<<len(edges))-1)
    require(all(set(sol).intersection(e) for e in edges),'not a cover')
    return list(sorted(sol))


class Task:
    def __init__(self,p,route,rows):
        nodes=sc.first(p)
        self.p=p
        self.g=Geometry(p,nodes,route)
        self.tree=sc.target(nodes,route)
        on={sc.context.canonical(s) for s in na.check(p,self.tree)[0].values()}
        states={sha(k.encode()):s for k,s in graph(p)[0].items() if k not in on}
        self.states=states
        self.keys=sorted(states)
        self.required={self.keys.index(r['key']) for r in rows if r['full']}
        self.cache={}
        self.before={}
        self.spans={}
        A=list(self.g.A[:,COLS])
        b=list(self.g.g+float(GAP))
        self.n=len(A)
        self.id=[-1]*self.n
        for i,k in enumerate(self.keys):
            if i in self.required:
                continue
            s=states[k]
            pred=BASE.predict(p,s)
            a=sc.action(p,s,pred)
            self.before[i]=(s,pred,a)
            h=inputs(p,s,pred)
            x=np.r_[CTX.public_features(p,s),pred['mass'],pred['bank']]
            start=len(A)
            for j,t in enumerate(CTX.legal(p,s)):
                if t and j!=a:
                    signs=np.array([int(a==u)-int(j==u) for u in (1,2,3)])
                    if np.any(signs):
                        A.append(np.r_[np.outer(signs,h).ravel(),
                                     [signs[u//85]*x[u%85] for u in UNION]])
                        b.append(pred['q'][j]-pred['q'][a])
                        self.id.append(i)
            self.spans[i]=list(range(start,len(A)))
        self.A=np.stack(A)
        self.b=np.array(b)
        self.owner=np.array(self.id)
        self.mag=np.linalg.norm(self.A,axis=1)
        require(min(self.mag)>0,'row normalization')
        self.An=self.A/self.mag[:,None]

    def probe(self,selected,pad):
        use=list(range(self.n))
        for h in selected:
            use.extend(self.spans[h])
        arr=self.An[use]
        b=(self.b[use]+pad)/self.mag[use]
        d,_=na.solve(arr,b,'direct')
        return d

    def exact(self,selected):
        z=self.g
        for h in selected:
            z=extend(z,self.p,*self.before[h])
        return z

    def separate(self,drop):
        enabled=np.ones(len(self.A),dtype=bool)
        enabled[:self.n]=False
        for j in drop:
            enabled[self.spans[j]]=False
        active=[]
        for _ in range(128):
            d=self.probe(active,float(PAD))
            if not np.all(np.isfinite(d)):
                return None,None
            if np.linalg.norm(d)>float(CAP) or min(self.A[:self.n]@d-self.b[:self.n])<0:
                weak=self.probe(active,-float(NOISE))
                if np.linalg.norm(weak)<=float(CAP):
                    return None,None
                # Discard states individually as long as the relaxed problem
                # stays outside the ball. Only a final exact cut counts.
                for h in active.copy():
                    sub=[w for w in active if w!=h]
                    w=self.probe(sub,-float(NOISE))
                    if np.linalg.norm(w)>float(CAP)+1e-8:
                        active=sub
                active.sort()
                z=self.exact(active)
                y=propose(z,COLS)
                if not y:
                    return None,None
                require(blocked(z,COLS,y) and active,'weak conflict')
                return [active,y],None
            gap=self.A@d-self.b
            gap[~enabled]=10
            j=int(np.argmin(gap))
            if gap[j]>0:
                changed,rec=audit(self.p,self.states,self.tree,d)
                diff={self.keys.index(k) for k in changed}
                require(self.required<=diff and diff<=self.required|set(drop),'state preservation')
                return None,dict(add=active,receipt=rec)
            h=self.id[j]
            active.append(h)
            enabled[self.spans[h]]=False
        return None,None

    def replay(self,row):
        for edge,y in row['cuts']:
            require(edge==sorted(set(edge)) and not self.required.intersection(edge),'edge')
            require(blocked(self.exact(edge),COLS,y),'invalid dual')
        minimum=hit([e for e,_ in row['cuts']],[0])
        require(row['lower']==len(minimum)+len(self.required),'hitting lower')
        rec=row['witness']
        if rec is not None:
            d=self.probe(rec['add'],float(PAD))
            _,proof=audit(self.p,self.states,self.tree,d)
            require(proof==rec['receipt'] and proof['changes']==row['upper'],'witness')
        require(row['upper']>=row['lower'],'bounds')

    def solve(self,upper):
        cuts=[]
        budget=[0]
        lower=len(self.required)
        witness=None
        for _ in range(MAXCUTS+1):
            try:
                drop=hit([e for e,y in cuts],budget)
            except OverflowError:
                cuts.pop()
                break
            lower=len(self.required)+len(drop)
            if lower>=upper or len(cuts)>=MAXCUTS:
                break
            c,w=self.separate(drop)
            if w is not None:
                witness=w
                upper=w['receipt']['changes']
                break
            if c is None:
                break
            cuts.append(c)
        result=dict(cuts=cuts,lower=lower,upper=upper,witness=witness,nodes=budget[0])
        self.replay(result)
        return result


def run_cover(prior=None):
    worlds,paths=routes()
    joint=json.loads((HERE/'joint.json').read_bytes())['rows']
    indiv=json.loads((HERE/'collateral.json').read_bytes())['worlds']
    out={}
    for i in TARGET:
        k=str(i)
        obj=Task(worlds[i],paths[i],indiv[k]['rows'])
        upper=joint[k]['full']['joint']['range'][1]
        if prior:
            rec=prior[k]
            require(rec['witness'] is not None or rec['upper']==upper,'upper origin')
            obj.replay(rec)
        else:
            rec=obj.solve(upper)
        print(k,rec['lower'],rec['upper'],len(rec['cuts']),rec['nodes'],flush=True)
        out[k]=rec
    return dict(rows=out,sources={k:sha((HERE/k).read_bytes()) for k in ('cover.py','joint.json','COVER.md')})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--verify',action='store_true')
    ap.add_argument('--check',action='store_true')
    arg=ap.parse_args()
    dest=HERE/'cover.json'
    prior=json.loads(dest.read_bytes())['rows'] if arg.verify else None
    raw=pack(run_cover(prior))+b'\n'
    print(len(raw),sha(raw),flush=True)
    require(len(raw)<90000,'receipt size')
    if arg.check or arg.verify:
        require(raw==dest.read_bytes(),'replay')
    else:
        with dest.open('xb') as f:
            f.write(raw)
