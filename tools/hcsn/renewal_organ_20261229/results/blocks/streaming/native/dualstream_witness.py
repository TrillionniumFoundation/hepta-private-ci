"""Native adversarial checks. Arguments are the three freshly built pins and ELF directory."""
from pathlib import Path
import ctypes as C
import sys,json,itertools
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H))
from dualstream import Kernel,IN,OUT,INITIAL,wire,reference,check
def audit(receipt,folder):
    group=json.loads(Path(receipt).read_text())['build']
    K=[Kernel(Path(folder)/(z['head']+'.so'),z['elf'],z['head'])for z in group]
    check([p['head']for p in group]==['B','A','pair'],'order')
    def frame(words,v,state,d):
        # Raw native calls are necessary here to probe violations of the public noise contract.
        src=C.create_string_buffer(wire(words,v,state,d,4),IN.size)
        answers=[];exp,s=reference(words,v,state,d)
        for j,k in enumerate(K):
            dst=C.create_string_buffer(OUT.size)
            check(k._fn(src,IN.size,dst,OUT.size)==0,'status')
            y=OUT.unpack(dst.raw)
            check(tuple(zip(y[4::2],y[5::2]))==s,'different state')
            if not j:check(y[:4]==exp,'base')
            for i,(_,a)in enumerate(s):
                t=i//10
                val=(y[t]>>(i%10))&1
                if j==1:check(val==(a<=(231,226,218,206)[t]),'A')
                if j==2:check(val==(4*a-state[i][1]<=706),'pair')
            answers.append(y[:4])
        return answers,s
    lo=[197,194,180,161]
    mx=[-10000]*4;mn=[10000]*4
    count=0;frames=0
    for v,b,err,i in itertools.product(range(2),range(2),(-3,3),range(0,95,10)):
        state=[(48,min(255,lo[t//10]+i+t%10))for t in range(40)]
        inp=(1023*b,)*4
        out,after=frame(inp,v,state,((err,)*10,)*40)
        check(out[2]==inp,'pair error')
        frames+=1
        for t,(_,a)in enumerate(after):
            k=t//10;check(lo[k]<=a<=255,'A envelope')
            if lo[k]+i+t%10>255:continue
            count+=1;z=4*a-state[t][1]
            if b:mx[k]=max(mx[k],z)
            else:mn[k]=min(mn[k],z)
    check(mn==[719,719,719,717]and mx==[695,661,614,555],'extrema')
    def witness(bits,versions,errors):
        state=INITIAL;trail=[]
        for n,(b,v)in enumerate(zip(bits,versions)):
            first=tuple(u for t in range(5)for u in errors(5*n+t+1))
            out,state=frame((int(b),0,0,0),int(v),state,[first]+[(0,)*10]*39)
            trail.append(dict(BA=state[0],bits=[z[0]&1 for z in out]))
        return trail,state
    two,_=witness('1','0',lambda t:(-2,-2))
    a,s=witness('1110','0000',lambda t:(0,-3))
    b,q=witness('0001','0000',lambda t:(0 if t<=14 else -2 if t==15 else -3,3))
    check(s==q and s[0]==(50,232),'three collision')
    common=lambda t:(0,-2 if t<=5 else -4)
    c,s=witness('110','110',lambda t:common(t)if t<=10 else(-int(t==15),-4))
    e,q=witness('111','110',lambda t:common(t)if t<=10 else(-4,4))
    check(s==q and s[0]==(50,226)and c==e,'four collision')
    return dict(head_order=['B','A','pair'],extreme_frames=frames,unique_extremes=count,
        min_zero=mn,max_one=mx,two_B_failure=two,three_A_collision=[a,b],four_pair_collision=[c,e])
if __name__=='__main__':print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=1))
