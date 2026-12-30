"""Supplementary finite-domain analysis. No runtime tick, owner admission or permission."""
from pathlib import Path
from collections import Counter
import sys
import packet as P
import check as K
from calendar_form.contract import envelope,require

ROOT=Path(__file__).resolve().parent


def clean_drive(a,b):
    r=P.R
    hidden=[]
    for j in range(4):
        mean,peak=r.column(r.sign(a,j),r.sign(b,j),12,1,0,0)
        z=int((4*r.quant(peak)-9*r.quant(mean))/2)
        hidden.append(max(-4096,min(4096,48*((z+2048)//4096))))
    require(hidden==[4096*r.sign(b,j) for j in range(4)])
    out=[(sum(r.sign(k,j)*h for j,h in enumerate(hidden))-3*4096)*4096 for k in range(10)]
    require(out==[P.Q*(1-2*(b^k).bit_count()) for k in range(10)])
    return out


def diagnosis():
    table={(a,b):clean_drive(a,b) for a in range(16) for b in range(16)}
    counts=Counter()
    for a in range(16):
        for b in range(16):
            prev=table[a,b]
            for c in range(16):
                current=table[(a+5)%16,c]
                loss=P.gate(max(abs(x-y) for x,y in zip(prev,current)))
                require((loss==0)==(b==c))
                ids=[k for k,v in enumerate(current) if v>0]
                require(ids==([c] if c<10 else []))
                candidate=ids[0] if not loss and ids and ids[0]<9 else None
                result=c if c<9 and b==c else None
                require(candidate==result)
                counts['cases']+=1
                counts['agreement_with_direct']+=1
                if loss:
                    counts['changed']+=1
                elif candidate is not None:
                    counts['domain_repeated']+=1
                elif not ids:
                    counts['empty_signal_repeated']+=1
                else:
                    counts['reserved_repeated']+=1
    require(counts['cases']==4096)
    # One coherent, repeated four-bit sensor error. No real user intent or dispatch.
    truth=4
    sensed=6
    x=table[13,sensed]
    y=table[14,sensed]
    require(x==y and x[truth]<0 and y[sensed]>0)
    return envelope(external_actions=0,runtime_ticks=0,finite=counts,
                    repeated_fault=dict(intended=truth,sensed=sensed,loss_ppm=0,read=sensed),
                    program_sha256=K.C.digest(Path(__file__).read_bytes()),
                    result_sha256=K.C.digest((ROOT/'RESULTS.json').read_bytes()))


if __name__=='__main__':
    K.save('CONTROLS',diagnosis(),False)
