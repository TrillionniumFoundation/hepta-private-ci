"""Adaptive suffix proof. Prepend observations only to unresolved sign pairs."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
import r4_exact as r
import r5_direct as d
import r6_joint as joint
from r7_core import need
def numerical(width):
    need(type(width)is int and 0<=width<=32,'prefix at least 16')
    # Query plus 16 tail observations plus the extra prepended observations.
    bound=(width+17)*(F(6,2**60)+F(5,2**40))+F(7,10**13)
    need(bound<F(1,2**24),'inherited rounding allowance')
def extend(clock,term,bit):
    if type(term)is int:return term
    v=clock.back(term,bit)
    return clock.decide(v)or v
def parts(old,new,width):
    numerical(width)
    (x,u),(y,v)=old.boxes(),new.boxes()
    need(len(x)==len(y)==65536,'suffix orientation')
    def descend(m,e,j,a,b):
        # Take the representative with high bit 0 in the last sixteen.
        # The other representative complements all observations.
        if j==width or type(a)is int and type(b)is int:
            target=0 if type(a)is int and type(b)is int else 4 if type(b)is int else 6
            target+=2*int(target==0 and a==b)
            if type(b)is not int or b>0:yield j,e,m,target
            if type(b)is not int or b<0:yield j,e^((1<<j)-1),m^65535,target
        else:
            for bit in (0,1):
                yield from descend(m,e+(bit<<j),j+1,extend(old,a,bit),extend(new,b,bit))
    blocks=[[]for _ in range(width+1)]
    for m in range(32768):
        for j,e,t,target in descend(m,0,0,u.get(m,x[m]),v.get(m,y[m])):
            blocks[j].append((e,t,target))
    size=sum((1<<(width-j))*(1 if target==6 else 2)
             for j,rows in enumerate(blocks)for e,m,target in rows)
    need(size==1<<(16+width),'suffix cover')
    return blocks
def key(e,j):
    if not j:return (0,0,0)
    return e.bit_count(),((e^(e>>1))&((1<<(j-1))-1)).bit_count(),e>>(j-1)
def prefix(head,c,d0,first):
    out={}
    for (k,b,last),(x,y)in head.items():
        z=(k+c,d.group(k+c,b+d0+(first!=last)))
        u,v=out.get(z,(0,0))
        out[z]=(x+u,y+v)
    return out
def transfer(law,rows,j,cache):
    _,n,p,h,sw=law
    need(n==64 and all(i>=48 for i in sw),'short')
    out={}
    for e,m,slot in rows:
        t=key(e,j)
        if m not in cache:cache[m]=joint.advance_word(m,n,p,h,sw)
        (a,b),(g,f)=cache[m]
        # Prepend latest to earliest. New bit acts on the input sign before T.
        for i in range(j):
            o=e>>i&1
            y=p if o else 20-p;x=20-y
            a,b,g,f=(8-h)*x*a+h*y*g,(8-h)*x*b+h*y*f,h*x*a+(8-h)*y*g,h*x*b+(8-h)*y*f
        row=out.setdefault(t,{})
        d.add(row,(m.bit_count()*16+(m&15),slot),(a,b),(g,f))
    return out
def expand(law,blocks):
    # 0,2 are simultaneous old-/+ and new+. 4 is old unknown and
    # new+. 6 is new unknown counted under both orientations.
    cache={}
    Y=[[0]*8 for _ in range(c.f.SIZE)]
    for j,rows in enumerate(blocks):
        if not rows:continue
        head=r.prefix(law,j)
        for k,T in transfer(law,rows,j,cache).items():
            B=prefix(head,*k)if j else d.shrink(head)
            for (count,g),(x,y)in B.items():
                start=(4*count+g)*272
                for (offset,z),(a,b,s,t)in T.items():
                    cell=Y[start+offset]
                    cell[z]+=x*a+y*s
                    cell[z+1]+=x*b+y*t
    pairs=[];A=[];B=[];U=[];V=[]
    for a,b,s,t,e,f,u,v in Y:
        pairs.append([a,b,s,t]);A.append(a+s+e);B.append(b+t+f)
        U.append(u);V.append(v)
    seen=sum(map(sum,pairs))
    need(seen<=sum(A)+sum(B)and 2*(r.DEN-sum(A)-sum(B))==sum(U)+sum(V),'oriented mass')
    return (pairs,r.DEN-seen,r.DEN),([A,B,U,V],(sum(B),r.DEN-sum(A)))
class Adaptive(c.Case):
    def __init__(self,width=16,notify=None):
        need(__debug__,'assertions')
        name,old,new=c.p.cases()[0]
        need(name=='fast','clock')
        blocks=parts(old,new,width)
        self.counts=[len(t)for t in blocks]
        self.X=[];self.short=[];self.Y=[]
        same=joint.status(old,new,8)
        for law in r.LAWS:
            if law[1]==64:
                joint_mass,new_mass=expand(law,blocks)
                self.short.append(joint_mass)
                self.Y.append(new_mass)
            else:joint_mass=joint.mass(law,same,8)
            self.X.append(joint_mass)
            if notify:notify(law[0],joint_mass[1]/joint_mass[2])
def cross(width):
    # Independent fixed-length enumeration for modest widths.
    from r6_h import data
    _,old,new=c.p.cases()[0]
    stable=joint.status(old,new,width)
    ref=data(new,width)
    blocks=parts(old,new,width)
    for i,law in enumerate(r.LAWS[j]for j in (0,1,2,4)):
        x,y=expand(law,blocks)
        z=joint.mass(law,stable,width)
        need(x==z,'fixed-depth joint')
        need(y==ref[i],'fixed-depth head')
    return [len(row)for row in blocks]
