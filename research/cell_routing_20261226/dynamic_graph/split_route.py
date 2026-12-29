"""Asynchronous updates with immutable historical versions and separate source lineage."""
from collections import Counter
from fractions import Fraction as F

import torch

from version_bound import Tape, require


def fixed(n):
    return [((i+n)%(4*n),(i+2*n)%(4*n)) for i in range(4*n)]


def exposure(n,adj):
    require(len(adj)==4*n,"coverage")
    for i,(a,b) in enumerate(adj):
        require(0<=a<4*n and 0<=b<4*n and len({i//n,a//n,b//n})==3,"groups")
    cnt=Counter(j for e in adj for j in e)
    return dict(edges=2*len(adj),senders=len(cnt),peak=max(cnt.values()))


def learned(n,losses):
    require(len(losses)==4 and all(len(row)==4*n for row in losses),"scores")
    edges=[]
    for g,row in enumerate(losses):
        one=[min(range(h*n,(h+1)*n),key=lambda j:(row[j],j)) for h in range(4) if h!=g]
        a,b=sorted(one,key=lambda j:(row[j],j))[:2]
        edges.extend([(a,b)]*n)
    return edges


def neutral(seq,width,old):
    """How many incoming slots correspond to a parent-to-parent edge?"""
    return sum(len({j//2 for j in pair}&set(old[i//2])) for i,pair in enumerate(seq)) if width>1 else 0


def fixed_point(anchors,adj):
    system=torch.eye(len(adj),dtype=anchors.dtype)
    for i,(a,b) in enumerate(adj):
        system[i,a]-=.25
        system[i,b]-=.25
    return torch.linalg.solve(system,.5*anchors.flatten(1)).reshape_as(anchors)


class Circuit:
    def __init__(self,adaptive):
        self.adaptive=adaptive
        self.theory=Tape(0)
        self.origins=[self.theory.root() for _ in range(4)]
        self.prior=None
        self.width=0

    def split(self,width,d):
        require(len(d)==4*width,"width")
        if not self.width:
            require(width==1,"first")
            self.initial=float(d.abs().max())
            require(self.initial>0,"separation")
            self.live=[(torch.zeros_like(w),w,self.theory.add([(self.theory.root(),1),
                       (self.origins[g],0)])) for g,w in enumerate(d)]
        else:
            require(width==self.width*2,"split")
            self.live=[(x,y,self.theory.copy(node)) for x,y,node in self.live for _ in range(2)]
        self.width=width

    def run(self,width,d,adj):
        counts=exposure(width,adj)
        self.split(width,d)
        old_links=neutral(adj,width,self.prior)
        self.prior=adj
        initial_mass=max(self.theory.get(node).mass for x,y,node in self.live)
        versions=[self.live.copy()]
        t=0
        largest=-float("inf")
        max_stale=0
        for s in range(12):
            for k in range(len(d)):
                i=(s+k)%len(d)
                reads=[]
                for j in adj[i]:
                    delay=(t+3*i+5*j)%4
                    max_stale=max(max_stale,min(t,delay))
                    reads.append(versions[max(0,t-delay)][j])
                (x,y,u),(xx,yy,v)=reads
                a=.5*d[i]+.25*(x+xx)
                b=.5*d[i]+.25*(y+yy)
                # The anchor difference is zero across executions. Routing used all validation groups.
                provenance=self.origins if self.adaptive else [self.origins[i//width]]
                node=self.theory.add([(u,F(1,4)),(v,F(1,4))]+[(w,0) for w in provenance])
                cap=float(self.theory.get(node).mass)*self.initial
                largest=max(largest,float((a-b).abs().max())-cap)
                self.live[i]=(a,b,node)
                versions.append(self.live.copy())
                t+=1
        require(largest<=1.e-10,"initial bound")
        x,y,keys=zip(*self.live,strict=True)
        state=torch.stack(x)
        diff=float((state-torch.stack(y)).abs().max())
        end=max(self.theory.get(i).mass for i in keys)
        exact=fixed_point(d,adj)
        residual=max(float((state[i]-.5*d[i]-.25*(state[a]+state[b])).abs().max())
                     for i,(a,b) in enumerate(adj))
        gap=float((state-exact).abs().max())
        require(gap<=2*residual+1e-10,"fixed-point residual")
        require(diff<=self.initial*float(end)+1.e-10,"final bound")
        return state,dict(**counts,parents_retained=old_links,adj=adj,events=t,max_stale=max_stale,
            bytes_full=2*t*d[0].numel()*8,initial_mass=str(initial_mass),end_mass=str(end),
            initial_separation=self.initial,final_separation=diff,worst_excess=largest,
            residual=residual,fixed_point_error=gap)

    def revoke_first(self):
        bad=self.theory.retire(self.origins[0])
        return dict(invalidated=len(bad),total=len(self.theory.values),
                    outputs=sum(v in bad for _,_,v in self.live))
