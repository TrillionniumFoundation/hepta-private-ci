"""Independent binary64 reference and cross-check against the original guard."""
from math import fsum,isclose
from pathlib import Path
import sys
from struct import pack,unpack_from

from byte_local import WIDTHS
from massive_panel import body,require
from utf8_content import STOP,UNIT,LETTERS,encode,frame
from utf8_guard import INTERVALS,PRIOR,Reader,kernel_range
from utf8_native_cases import suite
from utf8_native_suffix import Native,Reference,verify_image
from utf8_suffix import context,discount

IMAGE="665449b2f49b489960bf0f71c28f06fcf3565867d6dca32f30de35a3d6f9f480"
FORMAT="<Qdddddd"


class Kernel(Native):
    pin=IMAGE
    workspace=4279968
    stride=56


def mix(weights,values):
    terms=[w*x for w,x in zip(weights,values,strict=True)]
    total=0.
    for t in terms:
        total+=t
    return total,[t/total for t in terms]


def values(reader,y):
    mem=reader.mem
    slot=reader.prefix.slot()
    s=slot[0]
    native,glob=reader.head.trained(slot,y)
    if s:
        domain=frozenset(LETTERS[s])
        counts=mem.tails.get(domain,{})
        local=(counts.get(y,0)*len(domain)+64)/((counts.get(-1,0)+64)*len(domain))
        return (local,native,glob,local,local)
    j=mem.category(y)
    n,w=mem.types[j],WIDTHS[j]
    v=mem.leads[y]
    prior=(2*n+1)/(2*(mem.size+2))
    local=prior*((w*v+8)/((n+8)*w))
    outer=(4*n+1)/(4*(mem.size+1))
    smooth=sum(mem.leads[x]*(6//len(kernel_range(x,j))) for x in kernel_range(y,j))
    near=outer*((12+w*(smooth+6*v))/(12*w*(n+1)))
    hybrid=outer*reader.head.latin(slot,y) if j==0 else near
    return (local,native,glob,near,hybrid)


class Oracle(Reference):
    def ref(self,items,sampling=False):
        def reset():
            return Reader(self.head),[STOP],(.5,.5),PRIOR,(.5,.5)
        r,h,f,g,q=reset()
        out=bytearray()
        for x in items:
            slot=r.prefix.slot()
            s=slot[0]
            keys=context(s,h)
            sn,sd=self.native.factors(slot,STOP) if s==0 else (0,1)
            def predict(y):
                v=values(r,y)
                raw=v[1]
                suffix=discount(self.params,keys,y,raw)
                a,nf=mix(f,(v[0],v[3]))
                b,ng=mix(g,v)
                c,nq=mix(q,(b,suffix))
                return (raw,suffix,sn/sd,a,b,c),(nf,ng,nq)
            if sampling:
                u,v=divmod(x,UNIT)
                if u*sd<sn*UNIT:
                    y=STOP
                else:
                    cdf=0.
                    for y in LETTERS[s]:
                        require(y!=STOP,"nonterminal")
                        step,_=predict(y)
                        cdf+=step[-1]
                        if v/UNIT<cdf:
                            break
            else:
                y=x
            if y==STOP:
                require(s==0,"termination")
                row=(0.,0.,sn/sd,0.,0.,0.)
                r,h,f,g,q=reset()
            else:
                row,(f,g,q)=predict(y)
                orig=r.step(y)
                require(isclose(row[4],orig[-1],rel_tol=1e-11,abs_tol=1e-15),"guard")
                h=[*h[-4:],y]
            out.extend(pack(FORMAT,y,*row))
        require(sampling or h==[STOP],"complete")
        return bytes(out)

    def run(self,lib,seq,gen=False,table_check=True):
        rc,actual,image,elapsed=lib.invoke(frame(self.training,seq,int(gen)),len(seq),inspect=table_check)
        require(rc==0,"status")
        depth=verify_image(image,self.native,self.params) if table_check else None
        expected=self.ref(seq,gen)
        if actual!=expected:
            i=next(j for j,(a,b) in enumerate(zip(actual,expected,strict=True)) if a!=b)//56
            raise ValueError((i,unpack_from(FORMAT,actual,56*i),unpack_from(FORMAT,expected,56*i)))
        return actual,elapsed,depth


if __name__=="__main__":
    sys.stdout.buffer.write(body(suite(Path(sys.argv[1]),Kernel,Oracle,FORMAT))+b"\n")
