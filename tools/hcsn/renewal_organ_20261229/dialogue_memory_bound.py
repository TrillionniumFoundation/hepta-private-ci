"""Synthetic memory identifiability. No data, model heads, files of predictions or labels."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import argparse
import json
import sys
import numpy as np

Q=1<<24
S=1<<38
U={'start':(0,0,0),'signal':(4,4,8),'request':(6,4,10),'weak':(28,3,28)}
LABEL={'A':0,'B':2,'C':1}
N=Q+1


def check(ok,label):
    if not ok:
        raise ValueError(label)


def pack(b,a,r,s):
    check(0<=b<=Q and 0<=a<=Q and 0<=min(r,s)<=max(r,s)<32,"packed range")
    return ((b*N+a)*32+r)*32+s


def unpack(code):
    z,s=divmod(code,32)
    z,r=divmod(z,32)
    b,a=divmod(z,N)
    return b,a,r,s


def one(code,label,mode,control):
    b,a,r,s=unpack(code)
    u,v,w=U[mode]
    if control:
        u,v=u+v,0
    y,p=divmod(u*b+v*a+(32-u-v)*Q*label+r,32)
    z,q=divmod(w*a+(32-w)*Q*label+s,32)
    return pack(y,z,p,q)


class Tap:
    def __init__(self,engine):
        self.engine=engine
        self.trace=[]

    def step(self,x,w,r):
        out=self.engine.step(x,w,r)
        self.trace.append(out)
        return out


def replay(engine,seq,action=None):
    # A/B/C denote classes. Request and strong are independently synthetic switch bits.
    old=[[0]*3 for _ in range(2)]
    ideal=[[(F(0),F(0))]*3 for _ in range(2)]
    commands=[]; modes=[]
    for i,char in enumerate(seq):
        mode=('start' if i==0 else action.get(i,'weak') if isinstance(action,dict) else
              action if i==1 and action else 'weak')
        label=LABEL[char]
        strong=int(mode=='signal')
        text='find me weather' if mode=='request' else 'synthetic'
        row=(label,label,label,strong,label,label,label,strong,0,label)
        commands.append((not i,text,row))
        modes.append(mode)
    tap=Tap(engine)
    sequence=[];states=[];times=[None,None];peak=[F(0)]*3
    for i,obs in enumerate(m.run(tap,commands)):
        label=LABEL[seq[i]]
        check(len(tap.trace)==16 and obs[::2]==obs[1::2],"head symmetry")
        for side in (0,1):
            u,v,w=U[modes[i]]
            if side:
                u,v=u+v,0
            for j in range(3):
                hot=int(j==label)
                old[side][j]=one(old[side][j],hot,modes[i],side)
                b,a,r,s=unpack(old[side][j])
                B,A=ideal[side][j]
                B,A=(u*B+v*A+(32-u-v)*Q*hot)/32,(w*A+(32-w)*Q*hot)/32
                ideal[side][j]=B,A
                peak[side]=max(peak[side],abs(b-B))
                peak[2]=max(peak[2],abs(a-A))
            for j in range(80):
                lane=j if j<7 else j-7
                expected=unpack(old[side][lane]) if lane<3 else (0,0,0,0)
                y,z=tap.trace[side*8+j//10]
                k=j%10
                b,a,r,s=expected
                check((y[k],y[k+10],z[k],z[k+10])==(b,a,r*(S//32),s*(S//32)),"integer mismatch")
            decoded=[unpack(x) for x in old[side]]
            winner=max(range(3),key=lambda j:decoded[j][0])
            check(obs[12-2*side]==winner,"decision mismatch")
            if i and times[side] is None and all(z[0]==z[1]==Q*int(j==label)
                                                for j,z in enumerate(decoded)):
                times[side]=i
        states.append([unpack(old[0][j]) for j in (0,2)])
        sequence.append(list(obs[::2]))
        tap.trace.clear()
    check(peak[0]<2 and peak[1]<1 and peak[2]<1,"ideal envelope")
    return dict(arms=sequence,states=states,fixed=times,error=list(map(float,peak)))


def survival(k,control):
    return F(31,32)**k if control else (1+F(3*k,28))*F(7,8)**k


def threshold(mass,control):
    n=next(k for k in range(1,25) if 2*mass*survival(k,control)<1)
    margins=[(2*mass*survival(k,control)-1)*Q for k in (n-1,n)]
    check(margins[0]>4 and margins[1]<-4,"threshold gap")
    return dict(weak=n,margins_q24=list(map(float,margins)))


def collision_depth():
    # Binary words of each fixed length. All divisions are nonnegative integer floors.
    x=tuple(np.array([v],dtype=np.int64) for v in (Q,Q,0,0,0,0,0,0))
    for depth in range(1,20):
        rows=[]
        for j in (0,4):
            b,a,r,s=x[j:j+4]
            u=28*b+3*a+r
            v=28*a+s
            ub=np.column_stack((u+Q,u) if j==0 else (u,u+Q)).ravel()
            va=np.column_stack((v+4*Q,v) if j==0 else (v,v+4*Q)).ravel()
            rows.extend((ub//32,va//32,ub%32,va%32))
        x=tuple(rows)
        keys=(x[0]*32+x[2])*(N*32)+(x[4]*32+x[6])
        duplicates=len(keys)-np.unique(keys).size
        if duplicates:
            return dict(weak=depth,words=len(keys),excess=int(duplicates))
    raise ValueError("no collision")


def fixed_envelope():
    # Exact max of n - d floor(n/32) over the prefix [0,z].
    def envelope(z,d):
        k,r=divmod(z,32)
        return (32-d)*k+(max(r,d-1) if k else r)
    b=a=u=32*Q+31
    exact_b=exact_a=exact_u=b
    cutoff={};attained={}
    for i in range(1,650):
        b,a,u=envelope(b,4)+3*(a//32),envelope(a,4),envelope(u,1)
        exact_b,exact_a,exact_u=(exact_b-4*(exact_b//32)+3*(exact_a//32),
                                 exact_a-4*(exact_a//32),exact_u-exact_u//32)
        for name,upper,actual in (("ready",a,exact_a),("coupled",b,exact_b),("uncoupled",u,exact_u)):
            check(upper>=actual,"envelope")
            if upper<32:
                cutoff.setdefault(name,i)
            if actual<32:
                attained.setdefault(name,i)
    check(cutoff==attained and len(cutoff)==3,"sharpness")
    return cutoff


def main():
    global m
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('--native',type=Path)
    args=parser.parse_args()
    sys.path.insert(0,str(args.source.resolve()))
    import dialogue_memory as m
    check(Q==m.Q and S==m.S and all(tuple(m.TRANSFERS[k])==(u,v,32-u-v,w,32-w)
          for k,(u,v,w) in U.items()),"coefficients")
    check(m.request("find me weather") and not m.request("find me that weather") and
          not m.request("synthetic"),"text conditions")
    engine=m.h.CarryNative(args.native) if args.native else m.h.CarryAssembly()
    parts={}
    for mode,mass in [('start',F(1)),('request',F(22,32)),('signal',F(24,32))]:
        head='A' if mode=='start' else 'AB'
        base=1 if mode=='start' else 2
        history=replay(engine,head+('B'*640 if mode=='start' else 'A'*23),
                       None if mode=='start' else mode)
        first=LABEL[head[-1]]
        cuts=[threshold(mass,flag) for flag in (False,True)]
        for side,cut in enumerate(cuts):
            idx=next(i for i,row in enumerate(history['arms'][base:],1) if row[6-side]!=first)
            check(idx==cut['weak'],"switch")
        parts[mode]=dict(coupled=cuts[0],uncoupled=cuts[1],peak_errors=history['error'])
        if mode=='start':
            parts[mode]['integer_plateau_steps']=history['fixed']
    examples={}
    for name,seq in (('three_classes','A'+'B'*10+'CC'),('binary','A'+'B'*11+'AA')):
        case=replay(engine,seq)
        last=case['arms'][-1]
        check(last[-1]==2 and last[-1] not in last[:-1],"joint separation")
        examples[name]=dict(word=seq,terminal=last)
    for name,seq in (("requests_three","ACB"+"C"*7+"AA"),("requests_binary","ABA"+"B"*8+"AA")):
        case=replay(engine,seq,{1:"request",2:"request"})
        last=case["arms"][-1]
        check(last[-1] not in last[:-1],"request separation")
        examples[name]=dict(word=seq,terminal=last)
    pulse=replay(engine,'A'+'B'*11+'AAA')
    check([v[-1] for v in pulse['arms'][-4:]]==[0,2,2,0],"pulse")
    examples['pulse']=dict(coupled=[r[-1] for r in pulse['arms'][-4:]],
                           b_by_class=[[d[0] for d in r] for r in pulse['states'][-4:]])
    witnesses=[]
    for left,right,tail in [('1110101001101111001','1110011101110011010','1'),
                            ('1000110011010111101','0010101001111001111','0011')]:
        seqs=['A'+s.replace('0','A').replace('1','B') for s in (left,right)]
        suffix=tail.replace('0','A').replace('1','B')
        cases=[replay(engine,q+suffix) for q in seqs]
        states=[h['states'][len(left)] for h in cases]
        keys=[[(b,r) for b,a,r,s in state] for state in states]
        winners=[h['arms'][-1][-1] for h in cases]
        check(keys[0]==keys[1] and winners[0]!=winners[1],"boundary not sufficient")
        witnesses.append(dict(prefixes=seqs,suffix=suffix,states=states,winners=winners))
    onset=collision_depth()
    check(onset['weak']==19,"binary onset")
    cut=fixed_envelope()
    check(parts["start"]["integer_plateau_steps"]==[cut["coupled"],cut["uncoupled"]],"plateau")
    print(json.dumps(dict(source_sha256=sha256(Path(m.__file__).read_bytes()).hexdigest(),
        backend=engine.backend,calls=engine.calls,synthetic_users=engine.calls//16,
        arms=m.ARMS,thresholds=parts,examples=examples,collision_onset=onset,collisions=witnesses,
        fixed_point_exact_worst=cut,
        packed_bits_per_class=(N*N*1024-1).bit_length(),dialogue_files_read=0),
        indent=2,sort_keys=True))


if __name__=='__main__':
    main()
