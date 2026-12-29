"""Post-protocol HIA measurement of a twelve-slot fixed-point readout."""
import ctypes as C
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import random
import struct
import sys
from tempfile import TemporaryDirectory

from issue import Bank, N, HERE, EXPERTS, PARENT, cache_model, check, np, sha
from evaluate import material

COUNT=len(EXPERTS)
Q=1<<48
S=1<<61
SHIFT=1<<42
SIGN=1<<64
OLD_CORE='6ce38bd45a1d72f76b5f9abc9dd2a52a9b6c8a66068c03afa3c921a6ddea3e74'
WRITER='e814c3d5e288353ad0d92e8662b615b95643be33defc04fc2568274471d828bd'


def specialize(repo):
    path=repo/'tools/hcsn/signed_q48_20261229/mix.hepta'
    source=path.read_bytes()
    check(COUNT==12 and sha(source)==OLD_CORE,'original source')
    check(source.count(b'1208')==2 and source.count(b'2416')==1,'specialization')
    return source.replace(b'1208',b'96').replace(b'2416',b'192')


def row(w):
    q=[float(x).as_integer_ratio() for x in w]
    check(len(q)==COUNT and all(a>0 for a,b in q),'strictly positive')
    scale=max(b for a,b in q)
    integer=[a*(scale//b) for a,b in q]
    mass=sum(integer)
    pack=[divmod(a*(Q-COUNT),mass) for a in integer]
    out=[a+1 for a,b in pack]
    top=sorted(range(COUNT),key=lambda i:(-pack[i][1],i))
    for j in top[:Q-sum(out)]:
        out[j]+=1
    check(sum(out)==Q and min(out)>0,'conservation')
    err=sum(abs(a*mass-b*Q) for a,b in zip(out,integer))
    check(err<=3*COUNT*mass,'integer error')
    return tuple(out),err/(mass*Q),abs(scale-mass)/scale


class HIA:
    def __init__(self,repo,folder):
        from hepta.hia_core_api import build_core
        from hepta.hia_agent_assembly import assemble_program
        from tools.hcsn.analytic_q42_20261229.evaluate import build
        from tools.hcsn.signed_q48_20261229.native import decode
        self.decode=decode
        writer=repo/'tools/hcsn/analytic_q42_20261229/edit.hepta'
        check(sha(writer.read_bytes())==WRITER,'writer pin')
        self.a,self.winfo=build(writer,folder/'writer.so')
        self.write=self.a.edit_mass
        self.write.restype=C.c_uint64
        self.write.argtypes=C.c_uint64,C.c_uint64
        src=specialize(repo)
        check(src==(HERE/'mix12.hepta').read_bytes(),'visible HIA')
        destination=folder/'mixture.so'
        result=build_core(assemble_program(src),destination,kind='shared',backend='native',
                          foreign_buffer_exports=(('signed_mix',192),))
        check(result['ok'] and sha(destination.read_bytes())==result['artifact_sha256'],'emit')
        self.rinfo={k:result[k] for k in ('artifact_sha256','core_sha256','target','profile',
                                         'artifact_bytes','machine_text_bytes','implementation_sha256')}
        self.rinfo['source']=sha(src)
        self.b=C.CDLL(str(destination.resolve()))
        self.dot=self.b.signed_mix
        self.dot.restype=C.c_uint64
        self.dot.argtypes=(C.c_void_p,C.c_uint64)*3
        self.stats=Counter()

    def move(self,prior,new):
        check(len(prior)==len(new)==COUNT and min(prior)>0 and min(new)>0 and sum(prior)==sum(new)==Q,'mass')
        if prior==new:
            self.stats['unchanged']+=1
            return prior
        a=list(prior)
        i=j=0
        while True:
            while i<COUNT and a[i]<=new[i]:i+=1
            while j<COUNT and a[j]>=new[j]:j+=1
            if i==COUNT or j==COUNT:break
            shift=min(SHIFT,a[i]-new[i],new[j]-a[j])
            before=a[i]+a[j]
            x=self.write(a[i],SHIFT-shift)
            y=self.write(a[j],SHIFT+shift)
            check(x+y==before and min(x,y)>0 and x==a[i]-shift and y==a[j]+shift,'paired move')
            a[i],a[j]=x,y
            self.stats['calls']+=2
            self.stats['full_steps']+=int(shift==SHIFT)
        check(tuple(a)==new,'transaction')
        return tuple(a)

    def raw(self,w,h):
        check(len(w)<=12 and len(h)<=12,'capacity')
        x=struct.pack('<'+'Q'*len(w),*w)
        y=b''.join((v+SIGN).to_bytes(16,'little') for v in h)
        a=C.create_string_buffer(x)
        b=C.create_string_buffer(y)
        stage=bytearray(b'\xac'*64)
        rc=self.dot(a,len(x),b,len(y),C.addressof(C.c_uint8.from_buffer(stage,8)),48)
        check(stage[:8]==stage[-8:]==b'\xac'*8 and a.raw==x+b'\0' and b.raw==y+b'\0','sentinel')
        if rc:
            check(stage==b'\xac'*64,'invalid wrote data')
            return rc,None
        return rc,self.decode(stage[8:-8])

    def read(self,w,h):
        code,data=self.raw(w,h)
        total=sum(x*y for x,y in zip(w,h,strict=True))
        check(code==0 and data[0]==total and data[1]==round(F(total,Q)),'signed dot')
        return data[1]


def trial(hia):
    rng=random.Random(66948)
    start=row([1.]*12)[0]
    peak=(Q-11,)+(1,)*11
    extreme=(1,)*11+(Q-11,)
    next_row=hia.move(start,peak)
    next_row=hia.move(next_row,extreme)
    check(hia.move(next_row,start)==start,'far move')
    p=[Q//2,Q//2-10]+[1]*10
    for i in (-SIGN,-4,-3,-2,-1,0,1,2,3,SIGN-1):
        v=[i+1]+[i]*11
        check(hia.read(p,v)==i+i%2,'tie')
    for i in range(1024):
        a=row([2**rng.uniform(-55,0) for _ in range(12)])[0]
        hia.read(a,[rng.randint(-SIGN,SIGN) for _ in a])
    for w,v,code in [(start[:-1],[0]*12,1),(start,[0]*11,1),([0]+list(start[1:]),[0]*12,2),
                     (start,[SIGN+1]+[0]*11,2),([1]*12,[0]*12,3)]:
        check(hia.raw(w,v)[0]==code,'rejection')
    hia.stats.clear()
    return dict(random=1024,ties=10,rejections=5)


def centered(p):
    values=[]
    for x in p:
        a,b=float(x).as_integer_ratio()
        check(16*a>=b and 16*a<=15*b and S%b==0,'exact coordinate')
        values.append((S//b)*a-S//2)
    return tuple(values)


def replay(repo,weights,root,private,receipt):
    sys.path.insert(0,str(repo.resolve()))
    summary=json.loads(receipt.read_bytes())
    _,_,truth,p=material(root,private,summary)
    model=cache_model(weights)
    check(model.expected==PARENT,'projection parent')
    u=model.tensor('input_projection.weight')[:,:COUNT].astype(float)
    book=Bank()
    initial=row([1.]*COUNT)[0]
    lanes=[initial]*42
    digests={k:sha256() for k in ('scores','patch','q48','patched_from_q48','native')}
    l1=mass=peak=abs_peak=max_diff=0.
    changed=touch=moves=0
    absolute_bound=3*COUNT/Q*(7/16)+0.5/S
    small=Q
    with TemporaryDirectory() as tmp:
        api=HIA(repo,Path(tmp))
        diagnostic=trial(api)
        for j in range(N):
            inputs,w,post=book.predict(j,p[j,...,:10])
            check(np.array_equal(p[j,...,16],post[...,4]) and np.array_equal(inputs,p[j,...,:12]),'causal replay')
            digests['scores'].update(w.tobytes())
            targets=np.empty((42,COUNT),'<u8')
            values=np.empty(42,'<i8')
            for k,(a,b) in enumerate(zip(w.reshape(42,COUNT),inputs.reshape(42,COUNT),strict=True)):
                target,d,m=row(a)
                prior=lanes[k]
                lanes[k]=api.move(prior,target)
                moves+=sum(x!=y for x,y in zip(prior,target,strict=True))
                targets[k]=lanes[k]
                small=min(small,min(lanes[k]))
                pos=centered(b)
                r=api.read(lanes[k],pos)
                values[k]=r
                # Compare native output with the exact rational sum of binary64 inputs and weights.
                parts=[float(z).as_integer_ratio() for z in a]
                scale=max(y for x,y in parts)
                integer=[x*(scale//y) for x,y in parts]
                expected=sum(x*(y+S//2) for x,y in zip(integer,pos,strict=True))
                err=abs((r+S//2)*scale-expected)/(S*scale)
                check(err<=absolute_bound+(15/16)*m,'quantization')
                abs_peak=max(abs_peak,err)
                l1=max(l1,d)
                mass=max(mass,m)
            observed=.5+values.astype(float)/S
            peak=max(peak,float(np.max(abs(observed-post[...,4].ravel()))))
            digests['native'].update(values.tobytes())
            digests['q48'].update(targets.tobytes())
            baseline=np.empty((42,1025),'<f4')
            baseline[:,:-1]=(w.reshape(42,COUNT)@u.T)/32.
            baseline[:,-1]=.5
            candidate=baseline.copy()
            candidate[:,:-1]=(targets.astype(float)/Q@u.T)/32.
            changes=baseline.view('<u4')!=candidate.view('<u4')
            changed+=int(changes.sum())
            touch+=int(np.any(changes,axis=1).sum())
            max_diff=max(max_diff,float(np.max(abs(baseline-candidate))))
            digests['patch'].update(baseline.tobytes())
            digests['patched_from_q48'].update(candidate.tobytes())
            book.learn(j,truth[j])
        counts=dict(api.stats)
        api.stats.clear()
        for k,prior in enumerate(lanes):
            lanes[k]=api.move(prior,initial)
        check(lanes==[initial]*42,'round trip')
        cleanup=dict(api.stats)
        for k in ('scores','patch'):
            check(digests[k].hexdigest()==summary['digest'][k],'issued '+k)
        return dict(issue=sha(receipt.read_bytes()),read=api.rinfo,write=api.winfo,
                    sha256={k:v.hexdigest() for k,v in digests.items()},
                    rows=42*N,coordinates=42*N*COUNT,scale=S,total=Q,smallest=small,
                    largest_l1=l1,largest_input_mass_error=mass,
                    max_native_error_vs_exact_float_inputs=abs_peak,
                    exact_bound_with_observed_mass_error=absolute_bound+(15/16)*mass,
                    max_native_error_vs_issued_double=peak,max_row_difference=max_diff,
                    modified_f32_scalars=changed,modified_f32_rows=touch,
                    modified_q48_slots=moves,closed_loop=counts,restore=cleanup,diagnostic=diagnostic,
                    restored_rows=len(lanes),test_only=True,recurrence_recomputed=False,
                    production=False,all_native_products_and_rounding_exact=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private','receipt'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(replay(x.repo,x.weights,x.inputs,x.private,x.receipt),
                     indent=2,sort_keys=True,allow_nan=False))
