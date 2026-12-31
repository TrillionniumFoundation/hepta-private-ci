"""Independent finite checks of moment inequalities, transfer joins and cursor packing."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r8_receipt as receipt
import r8_adaptive as a
import r8_long as long
import r8_moment as m
import r7_core as c
from r7_core import need
def finite():
    # Three binary outcomes, all 128 causal endpoint policies and all 256 events.
    law=('toy',3,13,0,())
    p=650000;r=142
    def leaf(mask):
        z=[1]
        for t in range(3):
            a=[]
            for i,v in enumerate(z):
                q=p if mask is None else p+(1 if mask>>((1<<t)-1+i)&1 else -1)*r
                a.extend([v*(m.D-q),v*q])
            z=a
        need(sum(z)==m.D**3,'total')
        return z
    def events(z):
        out=[0]
        for v in z:out.extend([u+v for u in out])
        return out
    z=events(leaf(None))
    known=[]
    for v in z:
        P,u=divmod(v*m.S,m.D**3)
        need(u==0,'scale')
        lo=max(m.bound(P,law,r,k,False)for k in (4,40,400))
        hi=min(m.bound(P,law,r,k,True)for k in (4,40,400))
        known.append((lo*m.D**3,hi*m.D**3))
    for mask in range(128):
        for v,(lo,hi)in zip(events(leaf(mask)),known,strict=True):
            need(lo<=v*m.S<=hi,'causal check')
    return len(known)*128
def packed():
    W=c.initial()
    V=c.apply(W,sorted(long.IDX))
    count=late=0
    for i in range(49):
        for g in range(4):
            for z in range(16):
                k=z.bit_count()
                for q in range(k,k+13):
                    state=long.live.TAG|16|(i<<5)|(g<<11)|(q<<13)|(z<<18)
                    for sign in (-1,1):
                        need(long.live.act(state,sign,W)==long.act(state,sign,V),'short alias')
                        count+=1
        for q in range(17):
            for t in (96,128):
                state=t|(i<<8)|(q<<14)
                for sign in (-1,1):
                    need(long.live.act(state,sign,W)==-long.act(state,sign,V),'long mapping')
                    late+=1
    return dict(short=count,long=late)
def fixed():
    width=6
    short=a.cross(width)
    _,old,new=c.p.cases()[0]
    sig=c.j.status(old,new,width)
    shared=long.Shared(width)
    for data,law in zip(shared.data,shared.laws):
        y,v,n=c.j.mass(law,sig,width)
        Y,u,N,_=data
        need((n,v)==(N,u),'bridge total')
        bucket=[[0]*4 for _ in Y]
        for j,row in enumerate(y):
            k=17*(j//1088)+(j//16)%17
            for i,mass in enumerate(row):bucket[k][i]+=mass
        need([tuple(z)for z in bucket]==Y,'bridge joints')
    return dict(width=width,counts=short,laws=len(c.r.LAWS))
def comparison():
    import r7_verify as r7
    W=c.initial();V=W
    for row in r7.source():
        if row['status']=='candidate':V=c.apply(V,row['check']['flips'])
    fields,_=receipt.installed(receipt.source())
    model=receipt.flow.Strict()
    report=[]
    for w in [W,V,*fields[1:]]:
        old=c.summarize(model.case.X,w)
        values=[old[i]for i in receipt.flow.SLOTS]
        current=receipt.flow.six(values,model.long.score(w,138))
        radii=[m.search(z,law,500)['ppm']for z,law in zip(current,c.r.LAWS)]
        need(model.status(w,min(radii)),'confirmed radius')
        report.append(dict(field=c.sha(w),old_method_min_short=min(t['ordinary'][0]for t in values),
               moment_lower_cap499=radii,radius=min(radii)))
    return report
def main():
    out=dict(pairs=finite(),cursors=packed(),fixed=fixed())
    print(out,file=sys.stderr,flush=True)
    out['radii']=comparison()
    return out
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
