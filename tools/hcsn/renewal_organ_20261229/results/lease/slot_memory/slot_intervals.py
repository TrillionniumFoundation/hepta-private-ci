"""Two-bit robust interval thresholds and Q6 finite-state certificate."""
from fractions import Fraction as F
from slot_trace import need
from slot_native import W6,CUT8,OUT
from math import floor

ORDER=['','1','11','01','0','10','00']
def intervals(fixed):
    (d0,b0),(d1,b1),(e,f)=((F(d),F(b)) for d,b in fixed)
    updates=((e*d0,e*b0+f),(e*d1,e*b1+f))
    def box(err):
        c=(1+e)*err;low=F(1,2)
        top=(updates[0][1]+c)/(1-updates[0][0])
        for d,b in updates:
            need(d*low+b-c>=low and d*top+b+c<=top,'forward stability')
        out=[]
        for word in ORDER:
            l=low;h=low if len(word)<2 else top
            for j in word:
                d,b=updates[int(j)];l=d*l+b-c;h=d*h+b+c
            out.append((l,h))
        return out
    clear=box(F(0));extra=box(F('0.001'))
    critical=[];fixed_margin=[]
    for i,j in enumerate(CUT8):
        l,r=clear[i][1],clear[i+1][0]
        l1,r1=extra[i][1],extra[i+1][0]
        margin=F(j,256)
        need(l1<margin<r1,'threshold perturbation envelope')
        critical.append((r-l)/((r-l)-(r1-l1))/1000)
        fixed_margin.append(float(min(margin-l1,r1-margin)))
    maximum=min(critical)
    need(critical.index(maximum)==2 and maximum<F('.002'),'range')
    # Explicit equal-state histories with legal signed perturbations in exact arithmetic.
    def path(word,s):
        a=F(1,2)
        for j in word:
            d,g=updates[int(j)]
            a=a*d+g+(1+e)*s
        return a
    a='01';b='000011'
    gap=path(a,0)-path(b,0)
    eps=gap/(gap-(path(a,-1)-path(b,1)))
    need(eps<F('.002') and eps>maximum and path(a,-eps)==path(b,eps),'two distinct histories')
    c01=path(a,0);c11=path(b,0)
    need(floor(128*c01)==floor(128*c11)==80,'post-hoc Q7')
    return dict(paired_affine=[[float(x)for x in row]for row in updates],
             robust_by_word={w or 'empty':[float(l),float(h)] for w,(l,h) in zip(ORDER,extra)},
             threshold_min_margin=min(fixed_margin),cuts=list(CUT8),outputs=list(OUT),
             critical_per_half=float(maximum),critical_fraction=str(maximum),perturbation_conflict=dict(
             histories=[a,b],step_errors=[-float(eps),float(eps)],common_state=float(path(a,-eps)),
             epsilon_fraction=str(eps)),q7_collision=[a,b],q7_bin=80)

def qproof(fixed,native):
    def move(q,b,i):
        d,a=fixed[b]
        return floor(F(q)*F(d)+(1<<i)*F(a)+F(1,2))
    smallest=F(1)
    for k,(u,v) in enumerate(W6):
        need((floor(2048*F(fixed[k][0])+F(1,2)),floor(131072*F(fixed[k][1])+F(1,2)))==(u,v),'direct weights')
        for x in range(64):
            raw=u*x+v
            smallest=min(smallest,abs(F(raw,2048)%1-F(1,2)))
            need((raw+1024)//2048==move(x,k,6) and 0<=move(x,k,6)<64,'quantized coefficients')
    def scan(width):
        found={}
        work=[(1<<(width-1),0,'')]
        while work:
            q,y,path=work.pop(0)
            for b in (0,1):
                code=move(move(q,b,width),2,width)
                label=2*(y%2)+b;w=path+str(b)
                if width==6:need(native.six(q,b)==(code,label),'finite graph')
                if code not in found:
                    found[code]=(label,w);work.append((code,label,w))
                elif found[code][0]!=label:
                    return dict(bits=width,common_code=code,histories=[found[code][1],w])
        return dict(bits=width,nonempty_states=len(found),labeled_states=sorted([[k,v[0]]for k,v in found.items()]))
    trials=[scan(i) for i in range(1,7)]
    need(all('common_code' in r for r in trials[:5]) and 'common_code'not in trials[5],'min Q6')
    return dict(constant_numerators=W6,denominator=2048,exact_coefficient_tests=192,
                min_integer_distance_to_half=float(smallest),trials=trials)
