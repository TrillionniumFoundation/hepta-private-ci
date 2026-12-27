"""Independent rounding-boundary and reverse CVaR checks."""
from robust import *
from radius import tolerance
from bisect import bisect_left
import struct


def analytic(dot,rival,other):
    # The nearest-even rounding basin for a WAIT score starts at a midpoint.
    # If WAIT wins ties compare with predecessor. Otherwise require successor.
    win_tie=other>1
    flank=math.nextafter(rival,-math.inf if win_tie else math.inf)
    edge=(F(rival)+F(flank))/2-F(dot)
    odd=struct.unpack('>Q',struct.pack('>d',rival))[0]&1
    strict=bool(odd)if win_tie else not bool(odd)
    k=ceil_word(edge,strict)
    assert LEFT<k<=RIGHT
    return k


def verify_boundaries(w,m,tables):
    actor=w.Policy(m);W,B,V,C=tensors(m)
    proof=Counter()
    for i,table in enumerate(tables):
        graph,o,_=w.entries[f'{i:04d}']
        p=o['public']
        cached={}
        next_key=RIGHT+1
        for item in reversed(table):
            assert item.hi==next_key-1
            start=LEFT;end=RIGHT
            for j,a in item.actions.items():
                if j not in cached:
                    s=o['states'][j];mask=graph['masks'][j]
                    val=actor.predict(p,s)['q']
                    other=min((k for k in range(6)if k!=1 and mask[k]),key=lambda k:-val[k])
                    if mask[1]:
                        mass,bank,context=actor.represent(p,s)
                        dot=float((V@np.tanh(W@np.r_[context,mass,bank]+B))[0])
                        t=analytic(dot,val[other],other)
                        proof['analytic']+=1
                        if val[other]==0:proof['zero_competitor']+=1
                    else:t=RIGHT+1
                    cached[j]=t,other
                t,r=cached[j]
                if a==1:start=max(t,start)
                else:
                    assert a==r
                    end=min(t-1,end)
            assert item.lo==start and item.hi==end
            next_key=start
            proof['local_intervals']+=1
        assert next_key==LEFT
    return proof


class Cumulative:
    """Prefix sums of mass and first moment in increasing order of loss."""
    def __init__(self,tables,U):
        self.loss=sorted({-x for row in tables for v in row for x,c in v.pmf})
        self.bins={x:j+1 for j,x in enumerate(self.loss)}
        self.N=len(self.loss)
        self.p=[0]*(self.N+1);self.x=[0]*(self.N+1)
        self.calls=0
        self.U=U

    def apply(self,record,sign):
        for (x,c),p in record.pmf.items():
            n=sign*units(p,self.U//128)
            value=units(-x,n)
            self.calls+=n*c
            j=self.bins[-x]
            while j<=self.N:
                self.p[j]+=n;self.x[j]+=value
                j+=j&-j

    def prefix(self,j):
        v=m=0
        while j:
            v+=self.x[j]
            m+=self.p[j]
            j-=j&-j
        return m,v

    def check(self,y):
        D,t=self.prefix(self.N)
        assert D==self.U
        k=self.bins[y.eta]
        a,b=self.prefix(k)
        m,_=self.prefix(k-1)
        assert 20*(D-a)<D<=20*(D-m)
        # CVaR from the optimizing quantile's hinge, no worst-5% traversal.
        risk=units(y.eta,D-20*(D-a))+20*(t-b)
        assert y.mean==-t and self.calls==y.calls and risk==y.risk
        assert 100*y.J==100*y.mean-25*risk-y.calls


def reverse(tables,items,U):
    order=defaultdict(list)
    for i,row in enumerate(tables):
        for part in row:order[part.hi].append((i,part))
    cumulative=Cumulative(tables,U)
    cur=[None]*128
    checked=0;duplicates=0
    for piece in reversed(items):
        updates=order.pop(piece.hi)
        duplicates+=int(len(updates)>1 and piece.hi!=RIGHT)
        for i,part in updates:
            if cur[i]is not None:cumulative.apply(cur[i],-1)
            cumulative.apply(part,1)
            cur[i]=part
        cumulative.check(piece.val)
        checked+=1
    assert not order
    return dict(all_segments=checked,same_key_world_changes=duplicates)


def confirm(f,w,m,tables,items,report,U,source):
    targets=defaultdict(set)
    for name,opt in report['best'].items():
        if opt is None:continue
        t=items[opt['index']]
        targets[t.lo].add(name)
        targets[t.hi].add(name)
    targets[source].add('source')
    got=hashlib.sha256()
    orig=pack(m)
    minimum=None
    for b,names in sorted(targets.items()):
        buf=bytearray(orig)
        try:
            buf[:]=pack(replace_bias(m,number(b)))
            actor=w.Policy(json.loads(buf))
            counter=Counter()
            answer=[]
            for i in range(128):
                graph,o,_=w.entries[f'{i:04d}']
                stream=f.e.DynamicActions('wait',actor,o['public'],o['states'],o['masks'],
                                          w.legal,w.argmax,counter)
                pmf,visited=f.verify.forward(graph,stream,counter)
                model=locate(tables[i],b)
                assert pmf==model.pmf and visited==set(model.actions)
                assert all(stream.prediction(j)[1]==model.actions[j] for j in visited)
                answer.append(model)
                got.update(pack(f.verify.encode(pmf)))
            expected=locate(items,b)
            assert Value.frozen(f.verify.metrics(average(answer)),U)==expected.val
        finally:
            buf[:]=orig
            assert bytes(buf)==pack(m)==orig
    return dict(reloads=len(targets),worlds=128*len(targets),restored=True,digest=got.hexdigest())


def run():
    f,w=open_train()
    for k,m in models(f).items():
        data,meta=all_parts(f,w,m,k)
        b=bitkey(head(m)[0,48])
        rows,info,U=schedule(f,data,b)
        save_local('count_'+k+'.json',meta)
        save_local('mix_'+k+'.json',info)
        commands=json.loads((ROOT/('choices_'+k+'.json')).read_bytes())
        sensitivity=tolerance(rows,b,U,info['anchors'])
        save_local('radii_'+k+'.json',sensitivity)
        v=verify_boundaries(w,m,data)
        assert v['analytic']==meta['tested_pivots']
        scan=reverse(data,rows,U)
        assert scan['same_key_world_changes']==meta['simultaneous']
        real=confirm(f,w,m,data,rows,commands,U,b)
        proof=dict(boundaries=dict(v),reverse=scan,native=real)
        print('cross',k,proof,flush=True)
        save_local('verified_'+k+'.json',proof)
        del rows,data


if __name__=='__main__':run()
