"""Native HIA replay of a binary64 prefix-loss guard. See README_ZH.md."""
import argparse
from collections import Counter
import ctypes as C
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import struct
import sys
from tempfile import TemporaryDirectory

from prefix import BUDGET,HERE,OUT,PINS,check,digest,np,panel,verify
from guard import scaled,S

ASSEMBLY='758b2fee370d37557a2002c599a7e59c84ae164c653f0830b879cc81abb0ca84'
RESULT='01884a78f945085cf9213dde5b98a2db7873845ea5fce8d6f8cb7d5fa4caac14'
BASE=1<<62
LIMIT=S*S


def words(a,p,balance):
    available=min(LIMIT,(balance.numerator*LIMIT)//balance.denominator)
    hi,lo=divmod(available,BASE)
    return scaled(a),scaled(p),lo,hi


def oracle(a,p,low,high):
    if not (S//16<=a<=15*S//16 and S//16<=p<=15*S//16 and
            low<BASE and low+BASE*high<=LIMIT):return S,24
    z=low+BASE*high
    goal=min(p,math.isqrt(a*a+z)) if p>=a else max(p,S-math.isqrt((S-a)**2+z))
    # Given the certified result, count the executed bisections without
    # using the HIA multiplication sequence.
    right=abs(p-a)+1
    left=loops=0
    boundary=abs(goal-a)
    while left+1<right:
        mid=(left+right)//2
        if mid>boundary:right=mid
        else:left=mid
        loops+=1
    check(left==boundary and loops<=61,'bisection')
    return goal,40+36*loops


def unpack(q,a,p):
    check(q!=S,'invalid input')
    x=q/S
    if (p>a and scaled(x)>q) or (p<a and scaled(x)<q):
        x=math.nextafter(x,a)
    return x


def settle(available,a,x,value):
    if value is None:return available
    y=Fraction(float(value))
    if not 0<=y<=1:raise ValueError('invalid outcome')
    anchor=Fraction(float(a))
    prediction=Fraction(float(x))
    post=available+(anchor-prediction)*(anchor+prediction-2*y)
    check(post>=0,'negative balance')
    return post


class HIA:
    def __init__(self,repo,folder):
        sys.path.insert(0,str(repo.resolve()))
        from tools.hcsn.analytic_q42_20261229.evaluate import build
        from hepta.hia_program import verify_program
        from hepta.hia_agent_assembly import assemble_program
        path=HERE/'guard.hepta'
        check(digest(path)==ASSEMBLY,'source')
        self.owner,self.artifact=build(path,folder/'guard.so')
        self.program=verify_program(assemble_program(path.read_bytes()))
        check(self.artifact['core_sha256']==self.program.sha256,'program')
        self.project=self.owner.project
        self.project.argtypes=[C.c_uint64]*4
        self.project.restype=C.c_uint64

    def vm(self,args):
        from hepta.hia_program_runtime import execute_program
        r=execute_program(self.program,'project',list(args),max_steps=2236,max_heap_bytes=0,max_call_depth=1)
        check(r['status']=='returned','interpreter')
        return r['values'][0],r['steps']


def edges(api):
    rng=random.Random(182)
    lower,upper=S//16,15*S//16
    probes=[]
    for a in (lower,S//2,upper):
        for p in (lower,S//2,upper):
            for limit in (0,1,BASE-1,BASE,BASE+1,LIMIT//256,LIMIT-1,LIMIT):
                probes.append((a,p,limit%BASE,limit//BASE))
    # Positions adjacent to carry and indifference boundaries.
    for k in range(61):
        delta=1<<k
        value=delta*(delta+2*lower)
        for amount in (value-1,value,value+1):
            for a,p in ((lower,upper),(upper,lower)):
                probes.append((a,p,amount%BASE,amount//BASE))
    for _ in range(128):
        limit=rng.randint(0,LIMIT)
        probes.append((rng.randint(lower,upper),rng.randint(lower,upper),limit%BASE,limit//BASE))
    valid=len(probes)
    probes.extend([(lower-1,lower,0,0),(upper+1,upper,0,0),(lower,lower-1,0,0),
                   (upper,upper+1,0,0),(lower,upper,BASE,0),(lower,upper,0,1+(LIMIT//BASE)),
                   (lower,upper,1,LIMIT//BASE),(lower,upper,(1<<64)-1,(1<<64)-1)])
    h=sha256()
    ticks=[]
    for j,args in enumerate(probes):
        goal,steps=oracle(*args)
        check((goal!=S)==(j<valid),'fixture')
        check(api.project(*args)==goal and api.vm(args)==(goal,steps),'boundary')
        h.update(struct.pack('<6Q',*args,goal,steps))
        ticks.append(steps)
    return dict(valid=valid,invalid=len(probes)-valid,vm_calls=len(probes),
                steps=sum(ticks),maximum=max(ticks),digest=h.hexdigest())


def evaluate(api,a,p,y,mask,reference,all_vm):
    out=np.empty_like(a)
    rates=[]
    evidence=sha256()
    steps=reads=observed_ticks=0
    bits=0
    for j in range(y.shape[1]):
        available=BUDGET
        stats=Counter(same=0,admitted=0,partial=0,returned=0)
        for t in range(len(y)):
            anchor=a[t,j]
            proposal=p[t,j]
            data=words(anchor,proposal,available)
            q=api.project(*data)
            expected,ticks=oracle(*data)
            check(q==expected,'guard')
            if all_vm or t in (0,len(y)-1):
                check(api.vm(data)==(q,ticks),'interpreter')
                reads+=1
                observed_ticks+=ticks
            steps+=ticks
            evidence.update(struct.pack('<6Q',*data,q,ticks))
            x=unpack(q,anchor,proposal)
            out[t,j]=x
            if anchor==proposal:label='same'
            elif proposal==x:label='admitted'
            elif anchor==x:label='returned'
            else:label='partial'
            stats[label]+=1
            available=settle(available,anchor,x,y[t,j] if mask[t,j] else None)
            bits=max(bits,available.numerator.bit_length(),available.denominator.bit_length())
        _,balance,limited,at_anchor=verify(a[:,j],p[:,j],y[:,j],mask[:,j],out[:,j],BUDGET)
        check(available==balance and stats['partial']+stats['returned']==limited and
              stats['returned']==at_anchor and sum(stats.values())==len(y),'usage')
        rates.append(dict(stats))
    count=Counter()
    for rate in rates:count.update(rate)
    h=sha256(np.asarray(out,dtype='<f8').tobytes()).hexdigest()
    check(h==reference['score']['digest'] and count['returned']==reference['at_anchor_after_limit']
          and count['partial']+count['returned']==reference['limited'],'float trace')
    return dict(breakdown=rates,total=dict(count),transcript=evidence.hexdigest(),prediction=h,
                native_calls=int(a.size),vm_calls=reads,vm_steps=observed_ticks,
                input_output_bytes=40*int(a.size),derived_steps=steps,balance_max_bits=bits)


def run(repo,root,all_vm=False):
    result=OUT/'RESULT.json'
    check(digest(result)==RESULT,'reference')
    reports=json.loads(result.read_bytes())['panels']
    with TemporaryDirectory() as d:
        api=HIA(repo,Path(d))
        fixtures=edges(api)
        tables={}
        for key in PINS:
            arms,y,mask=panel(root,key)
            base=arms.pop('physical')
            item={}
            for name,a in arms.items():
                item[name]=evaluate(api,a,base,y,mask,reports[key]['guarded'][name],all_vm)
                print('checked',key,name,file=sys.stderr,flush=True)
            tables[key]=item
    fields=['native_calls','vm_calls','input_output_bytes','vm_steps','derived_steps']
    totals={k:sum(v[k] for g in tables.values() for v in g.values()) for k in fields}
    return dict(assembly=ASSEMBLY,artifact=api.artifact,reference=RESULT,code=digest(Path(__file__)),
                fixtures=fixtures,panels=tables,totals=totals,all_vm=all_vm,post_hoc=True,
                native_projection=True,host_ledger=True,reran_network=False,production=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','root'):parser.add_argument(k,type=Path)
    parser.add_argument('--all-vm',action='store_true')
    a=parser.parse_args()
    print(json.dumps(run(a.repo,a.root,a.all_vm),indent=2,sort_keys=True,allow_nan=False))
