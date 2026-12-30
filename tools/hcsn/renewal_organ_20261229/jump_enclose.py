"""A posteriori rational enclosures for archived finite jump actions and references."""
import hashlib,subprocess,sys,json,math
from pathlib import Path
from fractions import Fraction as F
from functools import lru_cache
from collections import Counter
S=10**112
def check(x,loc):
    if not x: raise ValueError(loc)
def ceil(a,b):return -((-a)//b)
def up(x):return F(math.ceil(x*S),S)
def units(x):return str(math.ceil(x*S))
def root(v):
    z=math.isqrt((v.numerator*S*S)//v.denominator)
    return F(z,S),F(z+1,S)

def logunit(a,b):
    # 1 <= a/b <= 2, 2 atanh((a-b)/(a+b)). Positive powers only.
    check(0<b<=a<=2*b,'log range')
    l=(a-b)*S//(a+b)
    r=ceil((a-b)*S,a+b)
    ll=l*l//S
    rr=ceil(r*r,S)
    u=v=0
    for k in range(1,240,2):
        u+=l//k
        v+=ceil(r,k)
        l=l*ll//S
        r=ceil(r*rr,S)
    check(9*S<4*241*3**241,'log tail')
    return 2*u,2*v+1
LN2=logunit(2,1)
@lru_cache(maxsize=4096)
def lc(x):
    check(abs(x)<=2,'cosh range')
    if not x:return F(0),F(0)
    z=x*x
    a,b=z.numerator,z.denominator
    l=r=u=v=S
    for k in range(2,109,2):
        t=b*k*(k-1)
        l=l*a//t
        r=ceil(r*a,t)
        u+=l
        v+=r
    check(2**111*S<math.factorial(110),'cosh tail')
    v+=1
    def end(w,side):
        if w>2*S:return LN2[side]+logunit(w,2*S)[side]
        return logunit(w,S)[side]
    return F(end(u,0),S),F(end(v,1),S)
def eneg(x):
    check(0<=x<=2,'exp range')
    a=b=F(1)
    for k in range(1,112):
        a*=-x/k
        b+=a
    return b,b-a*x/112

def vals(seq):return tuple(map(F,seq))
def model(raw):
    m={k:F(raw[k]) for k in ('M','R','lam','rho','T','beta')}
    m['g']=vals(raw['g'])
    m['actions']=[[(vals(d['q']),F(d['r'])) for d in group] for group in raw['actions']]
    m['ref']=raw['reference']
    M,R,l,r,T,b=(m[k] for k in ('M','R','lam','rho','T','beta'))
    check(0<M<=2 and 0<=l<r and 0<=R<=M*(r-l) and T==1 and 0<=b*M<=1,'box')
    check(len(m['g'])==len(m['actions']) and all(-M<=x<=0 for x in m['g']),'terminal')
    for i,g in enumerate(m['actions']):
        for q,c in g:
            check(len(q)==len(m['g']) and q[i]==0 and min(q)>=0 and -R<=c<=0,'action')
    return m

def residual(m,i,action,x,d,v):
    M=m['M']
    q,c=action
    p=[j*d for j in q]
    p[i]=1-sum(p)
    check(len(x)==len(p) and min(p)>=0 and sum(p)==1 and d>0,'law')
    check(all(-M<=t<=0 for t in (*x,v)),'box input')
    mean=sum(t*u for t,u in zip(p,x))
    var=sum(t*(u-mean)**2 for t,u in zip(p,x))
    a=(1+d*m['rho'])*v-mean-d*c
    u,w=lc(v) if m['lam'] else (0,0)
    b,e=root(1+var/d)
    lo=a+d*(m['lam']*u+m['beta']*(b-1))
    hi=a+d*(m['lam']*w+m['beta']*(e-1))
    return up(max(abs(lo),abs(hi)))

def euler(m,d,index,x):
    y=x[index]
    low=[];high=[]
    for q,c in m['actions'][index]:
        dist=[t-y for t in x]
        drift=sum(a*b for a,b in zip(q,dist))
        gamma=sum(a*b*b for a,b in zip(q,dist))
        a,b=root(1+gamma)
        low.append(drift+c-m['beta']*(b-1))
        high.append(drift+c-m['beta']*(a-1))
    l,h=lc(y) if m['lam'] else (0,0)
    return ((1-d*m['rho'])*y+d*(max(low)-m['lam']*h),
            (1-d*m['rho'])*y+d*(max(high)-m['lam']*l))

def reference(m,raw):
    x=m['g']
    end=vals(raw['value'])
    M=m['M'];r=m['rho'];l=m['lam']
    if m['ref']=='euler':
        d=F(1,4096)
        path=raw['path']
        check(len(path)==4097 and vals(path[0])==x and F(raw['h'])==d,'path')
        for group in m['actions']:
            for q,c in group:
                check(d*(sum(q)*(1+m['beta']*M)+r+l)<=1,'cfl')
        total=peak=F(0)
        for row in path[1:]:
            z=vals(row)
            check(len(z)==len(x) and all(-M<=v<=0 for v in z),'path range')
            err=max(abs(t-y) for i,y in enumerate(z) for t in euler(m,d,i,x))
            peak=max(peak,up(err))
            total+=up(err)
            x=z
        check(x==end,'end')
        return total,peak,4096
    check(m['beta']==m['lam']==0,'closed')
    E=eneg(r)
    if m['ref']=='decay':
        check(m['actions']==[[((0,),0)]] and len(end)==1,'decay')
        return up(max(abs(e*x[0]-end[0]) for e in E)),0,0
    check(m['ref']=='two_state_linear' and len(x)==len(end)==2,'two')
    ((a,c),),((b,f),)=m['actions']
    rate=a[1]+b[0]
    check(c==f and rate>0,'uniform')
    avg=(b[0]*x[0]+a[1]*x[1])/rate
    return up(max(abs(e*(avg+t*(v-avg))+c*(1-e)/r-y)
                  for v,y in zip(x,end) for e in E for t in eneg(rate))),0,0
def inspect(reader):
    def take(path):return json.loads(reader(path))
    def lines(path):
        return [json.loads(s)['record'] for s in reader(path+'.jsonl').splitlines()]
    specs={s['name']:model(s) for s in take('MODEL_DECLARATIONS.json')['models']}
    check(len(specs)==8,'models')
    actions=lines('ACTION_BACKUPS.000')+lines('ACTION_BACKUPS.001')
    steps=lines('STEP_RESULTS.000')
    grids=lines('DISCRETE_GRIDS.000')
    cmp=lines('GLOBAL_COMPARISONS.000')
    check((len(actions),len(steps),len(grids),len(cmp))==(3725,1332,48,48),'size')
    tab={};raw={};count=Counter()
    peak=F(0)
    for row in actions:
        tag=row['tag']
        name=tag.split(':')[0]
        i=row['state']
        action=vals(row['action']['q']),F(row['action']['r'])
        if name=='mixture':
            m=dict(M=F(1),rho=F(1),lam=0,beta=1)
            check(i==0 and action in [((0,j),0) for j in (0,1,2)] and F(row['delta'])==F(1,2),'mix')
        else:
            if name.startswith('bias'):name='decay_bias'
            elif name.startswith('policy'):name='two_state_control'
            m=specs[name]
            check(action in m['actions'][i],'declared')
        x=vals(row['values'])
        v=F(row['value'])
        d=F(row['delta'])
        err=residual(m,i,action,x,d,v)
        check(err<=F('1e-70') and tag not in tab,tag)
        peak=max(peak,err)
        tab[tag]=v,err
        raw[tag]=(x,i,action,d)
    src={x['tag']:x for x in steps}
    check(len(src)==len(steps),'duplicate step')
    comparisons={(x['model'],x['N']):x for x in cmp}
    report={};maxerr=maxref=F(0)
    for name,m in specs.items():
        ref=take('REFERENCE_'+name+'.json')
        referr,refpeak,nref=reference(m,ref)
        count['ref_steps']+=nref
        maxref=max(referr,maxref)
        entry=dict(reference_error=units(referr),reference_step_peak=units(refpeak),by_N={})
        for n in (2,4,8,16,32,64):
            row,=[r for r in grids if (r['model'],r['N'])==(name,n)]
            d=F(1,n)
            check(F(row['delta'])==d and len(row['policy'])==n,'grid')
            total=F(0)
            x=m['g']
            for s in range(n):
                tag=f'{name}:N{n}:step{s}'
                step=src[tag]
                check(vals(step['input'])==x and F(step['delta'])==d and step['fixed_policy'] is None,'stage')
                check(step['selected']==row['policy'][s] and len(step['selected'])==len(x),'decision')
                values=[];local=F(0)
                for i,group in enumerate(m['actions']):
                    a=[]
                    for j,action in enumerate(group):
                        key=f'{tag}:s{i}:a{j}'
                        check(raw[key]==(x,i,action,d),'binding')
                        a.append(tab[key])
                        count['grid_actions']+=1
                    best=max(range(len(a)),key=lambda j:a[j][0])
                    check(step['selected'][i]==best,'winner')
                    v=a[best][0]
                    values.append(v)
                    worst=max(e for _,e in a)
                    local=max(local,worst)
                    if len(a)>1:
                        gap=v-max(t for j,(t,_) in enumerate(a) if j!=best)
                        count['contested']+=1
                        if gap>2*(total+worst):count['strict_winners']+=1
                        else:count['uncertified']+=1
                x=tuple(values)
                check(vals(step['output'])==x,'step agreement')
                total+=local
                count['grid_steps']+=1
            comp=comparisons[name,n]
            check(x==vals(comp['value'])==vals(row['value']) and ref['value']==comp['reference_value'],'output')
            maxerr=max(maxerr,total)
            exact_diff=max(abs(z-t) for z,t in zip(x,vals(ref['value']),strict=True))
            inside=exact_diff+total+referr<F(comp['comparison_limit'])-F(comp['numerical_comparison_allowance'])
            check(inside,'comparison')
            count['archived_limits_without_allowance']+=1
            entry['by_N'][str(n)]=units(total)
        report[name]=entry
    return dict(unit='1e-112',actions=len(actions),root_residual_bound=units(peak),
                max_discrete_error=units(maxerr),max_reference_error=units(maxref),
                counts=dict(count),models=report)
def run(info,read):
    def source(name):
        oid,=[d[1] for d in info['ranges'][0]['changes'] if d[0].endswith('/public_review/results/'+name)]
        b=read(oid)
        check(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==oid,'source '+name)
        return b
    return inspect(source)
if __name__=='__main__':
    info=json.loads(Path(__file__).with_name('main_delta_finite.json').read_bytes())
    def read(oid):return subprocess.check_output(['git','cat-file','blob',oid],cwd=sys.argv[1])
    print(json.dumps(run(info,read),sort_keys=True,indent=1))
