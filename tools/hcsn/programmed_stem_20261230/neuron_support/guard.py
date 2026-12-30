"""Compile independent hard-tanh shape witnesses without reading any empirical sample."""
import json,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'neuron_perception'
sys.path.insert(0,str(BASE))
import encoder as E
import pipeline as P
from calendar_form.contract import canonical,envelope,require
S=E.S
Q=4096


def turn(t):
    return bytes(t[8*(7-x)+y] for y in range(8) for x in range(8))


def energy():
    # u=x*256, hidden=-4096+256*(x-k)_+. The discrete sum is exactly x squared.
    n=1024
    w=[0]*(65*n)
    for j in range(n):
        w[j//16*n+j]=4096
        w[64*n+j]=-4096-256*(j%16)
    columns=[]
    for j in range(n):
        i,k=divmod(j,16)
        columns.append([1 if k==0 else 2, int(k==0), int(k==0 and i<24), int(k==0 and i>=40)])
    bias=[sum(c) for c in zip(*columns)]
    for row in columns+[bias]:
        w.extend(row)
    require(bias==[1984,64,24,24] and len(w)==65*n+4*(n+1))
    blob=struct.pack('<8s4H2I',b'HMCELL3\0',1,64,n,4,Q,len(w))+struct.pack('<%dh'%len(w),*w)
    return blob,dict(name='stroke.energy',shape=[64,n,4],parameters=len(w),maximum=max(map(abs,w)),digest=S.h(blob))


def weights():
    original,_=E.weights()
    parts=[energy()]
    for num in (1,3):
        columns=[]
        for bank in S.bank(S.OPT):
            for t in bank:
                for _ in range(num):
                    t=turn(t)
                ds=[32*x for x in t]+[-sum(t[i]*t[i] for i in group) for group in S.order(S.OPT)]
                columns.append(ds+[0])
        for j in range(0,len(columns),32):
            parts.append(E.linear('pose.%d.%d'%(num,j//32),columns[j:j+32]))
    allow=[[Q*int(i==j) for i in range(10)]+[Q]*6+[-13*Q//2] for j in range(10)]
    parts.append(E.linear('admit.support',allow))
    require(len(parts)==16)
    return original+b''.join(struct.pack('<I',len(raw))+raw for raw,_ in parts),[d for _,d in parts]


def lock(write=False):
    ancestor=E.lock()
    require(ancestor=='c05fe30c69d1e8a3f080ca5466a8de69a553df4cbea56b22638bee4527745647')
    bundle,records=weights()
    names=('guard.py','PROTOCOL_ZH.md','source.py','guard.rs','compile_guard.py','observe.py')
    spec=envelope(external_actions=0,parent=ancestor,program={name:S.h((ROOT/name).read_bytes()) for name in names},
        artifacts=records,weights=S.h(bundle),length=len(bundle))
    return E.prior.save('LOCK',spec,write,ROOT)
