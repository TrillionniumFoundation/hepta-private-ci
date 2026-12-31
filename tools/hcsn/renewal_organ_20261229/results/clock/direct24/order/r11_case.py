"""Compile a candidate from its active addresses and grade the two comparisons."""
from pathlib import Path
from fractions import Fraction as F
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_test import fields,next_table,receipt,a,c,need,sha
from r11_box import mass,BOX,S,at,encode,original
from r11_drift import enclose
from r10_release import ALL
from r10_general import SHIFT
import r9_joint as j
KEYS=('repair','damage','extra_repair','extra_damage')
def calculate(ids,before,depth=8):
    groups,T=mass.compute(depth,ids,before)
    v=dict(zip(KEYS,T))
    sig=sha((json.dumps(v,separators=(',',':'),sort_keys=True)+'\n').encode())
    return dict(support=ids,tree=groups,computed=sig),v
def raw(ids):
    old,current=fields()
    new=next_table(current,[ids,[],[]])
    combined=sorted(set(new[0])^set(old[0]))
    return ((ids,current[0]),(combined,old[0]))
def compact(ids,depth=8):
    ans=[]
    for selected,base in raw(ids):
        q,z=calculate(selected,base,depth)
        cert=enclose(z)
        print(q['support'],cert['net'],cert['damage'],cert['drift'],flush=True)
        ans.append((q,z,cert))
    return ans
def direct(A,p,h):
    X=[(20-p)**i*p**(64-i)for i in range(65)]
    Y=[h**i*(8-h)**(63-i)for i in range(64)]
    return 8*sum(s*sum(v*r for v,r in zip(y,Y))for s,y in zip(X,A))
def cross(bundles,depth=8):
    # A separate scalar joint DP, old and new sign classifications refined together.
    _,o,n=c.p.cases()[0]
    parts=a.parts(o,n,depth)
    out=[]
    for law in ALL+SHIFT:
        name,t,p,h,sw=law
        if t!=64 or sw:continue
        for ids,base,z in bundles:
            root=c.bits(mass.f.origin()[-1])
            cols=[0]*4
            for i,v in j.compute(law,parts,ids).items():
                b=int(mass.f.lift(64,root,i)^(i in base))
                cols[0]+=v[b]+v[b+2]+v[b+4]
                cols[1]+=v[1-b]+v[3-b]+v[5-b]
                cols[2]+=v[6+b]
                cols[3]+=v[7-b]
            target=[direct(z[k],p,h)for k in KEYS]
            need(target==cols,'scalar probability check '+name)
        out.append(name)
    return out
def validate(ids):
    old=original()
    before=fields()[0][0]
    baseline=(receipt()['changed'][0],before,old)
    reports=[]
    bundles=[baseline]
    for selected,base in raw(ids):
        q,z=calculate(selected,base)
        q['scope']=enclose(z)
        bundles.append((selected,base,z));reports.append(q)
    return dict(scale=S,relative_to_r10=reports[0],relative_to_r9=reports[1],matched=cross(bundles))
