"""P473. Closed-interval checks for a fixed finite set of scalar Bellman queries."""
from collections import Counter
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from hashlib import sha256
from math import isqrt,factorial
from pathlib import Path
import base64,json,zlib

P=Path(__file__).resolve().parent
PIN='9e6369f4e21d425d8979562d737c2a69b8450dea9aafcf133b399d43976904cf'
S=10**65
N=40
K=150

def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return sha256(raw).hexdigest()
def unroll(s):return json.loads(zlib.decompress(base64.b64decode(s,validate=True)))
def ceil(a,b):return -(-a//b)
def up(x,places=32):
    # An outward decimal bound (for nonnegative errors).
    need(x>=0,'nonnegative bound')
    u=ceil(x.numerator*10**places,x.denominator)
    with localcontext()as ctx:
        ctx.prec=max(88,len(str(u))+1)
        return str(D(u).scaleb(-places).normalize())
def sqrt_bounds(x):
    z=isqrt((x.numerator*S*S)//x.denominator)
    return F(z,S),F(z+int(z*z*x.denominator!=x.numerator*S*S),S)

def tail_proofs():
    # |x|<=2. For cosh, successive omitted term ratios are <1/2.
    n=2*N+2
    need(2*S*2**n<factorial(n) and 8<(n+1)*(n+2),'cosh tail')
    # log(cosh(x)) = 2 atanh(z); z <= 3/5 is checked separately at each input.
    z=F(3,5)
    need(2*S*z**(2*K+1)<(2*K+1)*(1-z*z),'log tail')

def transcendental(x):
    """Outward bounds for log(cosh(x)) and tanh(x) on [-2,0]."""
    need(-2<=x<=0,'certified range')
    if not x:return (F(),F()),(F(),F())
    q=x*x
    m=q.numerator*S; den=q.denominator
    a,b=m//den,ceil(m,den)
    lower=upper=la=ua=S
    for j in range(1,N+1):
        scale=S*(2*j)*(2*j-1)
        la=la*a//scale
        ua=ceil(ua*b,scale)
        lower+=la
        upper+=ua
    upper+=1
    z0=(lower-S)*S//(lower+S)
    z1=ceil((upper-S)*S,upper+S)
    need(0<=z0<=z1 and 5*z1<=3*S,'log series argument')
    p0,p1=z0,z1
    z20=z0*z0//S
    z21=ceil(z1*z1,S)
    lo=0
    hi=0
    for j in range(K):
        lo+=p0//(2*j+1)
        hi+=ceil(p1,2*j+1)
        p0=p0*z20//S
        p1=ceil(p1*z21,S)
    # tanh(x) <= 0. Use 1-sech^2 for its square.
    tl=-sqrt_bounds(1-F(S,upper)**2)[1]
    th=-sqrt_bounds(1-F(S,lower)**2)[0]
    return (F(2*lo,S),F(2*hi+1,S)),(tl,th)

def dec(x):return D(x.numerator)/D(x.denominator)
def candidate(a,b,m,v,dt,beta,r):
    """Newton proposes a rational centre. The acceptance proof uses no Decimal approximations."""
    with localcontext()as ctx:
        ctx.prec=84
        a,b,m,v,dt,beta,r=map(dec,(a,b,m,v,dt,beta,r))
        rhs=m+dt*(r-beta*((1+v/dt).sqrt()-1))
        x=rhs/a
        if b:
            for i in range(12):
                ep=x.exp(); en=(-x).exp()
                dx=(a*x+b*((ep+en)/2).ln()-rhs)/(a+b*(ep-en)/(ep+en))
                x-=dx
                if abs(dx)<D('1e-78'):break
        return F(x)

def solve(query):
    d,rho,lam,beta,cap,reward_cap=map(F,query['parameters'])
    reward=F(query['reward'])
    counts=query['counts']
    y=list(map(F,query['values']))
    need(0<d and 0<=lam<rho and 0<=beta and 0<cap<=2 and beta*cap<=1,'profile')
    need((rho-lam)*cap>reward_cap+beta*cap**2/(8*d),'range')
    need(-reward_cap<=reward<=0 and all(-cap<=v<=0 for v in y),'support')
    n=sum(counts)
    need(0<n<=10**9 and min(counts)>=0 and 0<len(y)==len(counts)<=1024,'counts')
    m=sum(c*v for c,v in zip(counts,y))/n
    # Use integer-weighted raw moments, exact binary64 inputs and exact normalization.
    v=sum(c*t*t for c,t in zip(counts,y))/n-m*m
    need(0<=v<=cap*cap/4,'variance domain')
    a,b=1+d*rho,d*lam
    C=1/(a-b)
    sl,sh=sqrt_bounds(1+v/d)
    low=m+d*reward-beta*d*(sh-1)
    high=m+d*reward-beta*d*(sl-1)
    def residual(x):
        (ll,lh),tan=transcendental(x)
        return (a*x+b*ll-high,a*x+b*lh-low),tan
    x=candidate(a,b,m,v,d,beta,reward)
    (rl,rh),(tl,th)=residual(x)
    rad=C*max(abs(rl),abs(rh))
    need(rad<F(1,10**56),'root enclosure')
    # |tanh(x) - tanh(root)| <= |x-root|.
    L=a+b*max(-1,tl-rad)
    U=a+b*min(0,th+rad)
    need(a-b<=L<=U<=a,'slope interval')
    grad=[]
    for c,t in zip(counts,y):
        z=beta*(t-m)
        l=1-max(z/sl,z/sh)
        h=1-min(z/sl,z/sh)
        need(0<=l<=h,'monotonicity')
        grad.append((c*l/n/U,c*h/n/L))
    need(sum(ls for ls,_ in grad)<=1/U<=1/L<=sum(hs for _,hs in grad) and 1/L<=C<1,'joint norm')
    return dict(x=x,rad=rad,C=C,mean=m,var=v,gradient=grad,residual=residual)

def data():
    raw=(P/'projection473.json').read_bytes()
    need(sha(raw)==PIN,'numeric projection')
    body=json.loads(raw)
    laws,observations,scipy=(unroll(body[k])for k in ('laws_b64','observations_b64','scipy_b64'))
    need([len(laws),len(observations),len(scipy)]==[256,832,256],'row counts')
    bases=[]
    for i,(counts,values,reward) in enumerate(laws):
        bases.append(dict(profile_id=i//32,law_id=i%32,parameters=body['profiles'][i//32],
                          counts=counts,values=values,reward=reward))
    queries=list(bases)
    checks=[]
    for i,base in enumerate(bases):
        if i%32<8:continue
        m=base['parameters'][4]
        u=m*.001; e=m*1e-5
        ys=base['values']
        need(base['counts'][0]>0,'selected atom')
        indices=list(range(len(queries),len(queries)+3))
        checks.append(dict(base_id=i,query_ids=indices,atom=0,uplift=u,epsilon=e))
        for row in ([v+u for v in ys],[ys[0]-e]+ys[1:],[ys[0]+e]+ys[1:]):
            queries.append(dict(base,values=row))
    need(len(queries)==832 and len(checks)==192,'full grid')
    payload=(json.dumps(dict(cases=bases,queries=queries,checks=checks),indent=2)+'\n').encode()
    def fp(x):
        m,e=format(x,'.17e').split('e')
        return m+'e'+str(int(e))
    tsv=''.join('\t'.join([str(i)]+[fp(x)for x in row[:5]]+[str(x)for x in row[5:]])+'\n'
                for i,row in enumerate(observations)).encode()
    for key,records in [('INPUTS.json',payload),('RUST_OUTPUT.tsv',tsv)]:
        digest,=[v for k,v in body['files'].items() if k.endswith('/results/'+key)]
        need(sha(records)==digest,'record identity '+key)
    return body,queries,checks,observations,scipy

def distance(x,lo,hi):
    return max(F(),lo-x,x-hi),max(abs(x-lo),abs(x-hi))

def verify():
    tail_proofs()
    source,queries,checks,rows,scipy=data()
    extrema={}
    cnt=Counter()
    sols=[]
    observed=Counter()
    def peak(key,v,i):
        if key not in extrema or v>extrema[key][0]:
            extrema[key]=(v,i)
    for i,(q,output)in enumerate(zip(queries,rows)):
        root,mu,v,res,est,steps,ops=output
        r=solve(q)
        sols.append(r)
        atoms=len(q['counts'])
        cnt['atoms']+=atoms
        cnt['positive_masses']+=sum(x>0 for x in q['counts'])
        cnt['steps']+=steps
        cnt['work']+=ops
        cnt['reached_128']+=int(steps==128)
        cnt['linear_rows']+=int(q['parameters'][2]==0.)
        need(0<=steps<=128 and ops==2*atoms+steps+1+int(steps<128),'work tick count')
        d,rho,lam=q['parameters'][:3]
        need(res>=0 and est==res*(1/(1+d*(rho-lam))),'reported residual diagnostic')
        need(-q['parameters'][4]<=root<=0,'Rust output range')
        x,radius=r['x'],r['rad']
        lo,hi=distance(F(root),x-radius,x+radius)
        (rl,rh),_=r['residual'](F(root))
        resid_max=max(abs(rl),abs(rh))
        need(lo<=hi<=F(2,10**12) and resid_max<=F(2,10**12),'finite-set numerical tolerance')
        errors=dict(centre_radius=radius,rust_root=hi,rust_mean=abs(r['mean']-F(mu)),
                    rust_variance=abs(r['var']-F(v)),rust_real_residual=resid_max,
                    rust_reported_residual=F(res),rust_reported_diagnostic=F(est))
        for k,a in errors.items():
            peak(k,a,i)
            if i<256:peak('base_'+k,a,i)
        cnt['zero_reported_residual']+=int(res==0)
        cnt['zero_reported_but_strict_real_error']+=int(res==0 and lo>0)
        cnt['strict_error_above_reported_estimate']+=int(lo>F(est))
        cnt['estimate_vs_error_indeterminate']+=int(lo<=F(est)<hi)
        cnt['strict_error_above_estimate_by_gt_1e_18']+=int(lo>F(est)+F(1,10**18))
        if i<256:
            ref,mean,var,deriv=scipy[i]
            peak('scipy_root',abs(F(ref)-x)+radius,i)
            peak('scipy_derivative0',distance(F(deriv),*r['gradient'][0])[1],i)
            for k,a in dict(root_error=abs(root-ref),mean_error=abs(mu-mean),variance_error=abs(v-var),implicit_residual=res).items():
                observed[k]=max(a,observed[k])
    for c in checks:
        i=c['base_id']
        j,l,h=c['query_ids']
        q=queries[i]
        s=sols[i]
        dt,rho,lam=q['parameters'][:3]
        C=1/(1+dt*(rho-lam))
        diff=rows[j][0]-rows[i][0]
        margin=C*c['uplift']-diff
        fd=(rows[h][0]-rows[l][0])/(2*c['epsilon'])
        obs_fd_error=abs(fd-scipy[i][3])
        for k,a in dict(monotonicity_violation=-diff,contraction_violation=-margin,derivative_error=obs_fd_error).items():
            observed[k]=max(a,observed[k])
        cnt['negative_nominal_contraction_slacks_f64']+=int(margin<0)
        cnt['zero_nominal_contraction_slacks_f64']+=int(margin==0)
        cnt['positive_monotone_changes_f64']+=int(diff>0)
        # Use the actual uploaded binary64 coordinates, not the nominal common uplift.
        delta=[F(y)-F(x)for x,y in zip(q['values'],queries[j]['values'])]
        need(min(delta)>0,'strict lift')
        bound=s['C']*max(delta)
        rust_jump=F(rows[j][0])-F(rows[i][0])
        violation=max(F(),rust_jump-bound)
        cnt['nominal_and_effective_displacement_differ']+=int(max(delta)!=F(c['uplift']))
        cnt['positive_rust_gap_actual_displacement']+=int(violation>0)
        cnt['positive_rust_gap_nonlinear']+=int(violation>0 and lam!=0)
        cnt['nominal_and_effective_excess_sign_disagree']+=int((margin<0)!=(violation>0))
        peak('rust_excess_using_actual_displacement',violation,i)
        ref_jump=sols[j]['x']-s['x']
        ref_gap=sols[j]['rad']+s['rad']
        need(ref_jump-ref_gap>0 and ref_jump-ref_gap<=bound,'monotone and feasible')
        if lam==0 and min(delta)==max(delta):
            need(abs(ref_jump-bound)<=ref_gap,'linear-profile equality')
        else:
            need(ref_jump+ref_gap<bound,'strict contraction slack')
        cnt['strict_positive_analytic_slack']+=int(ref_jump+ref_gap<bound)
        cnt['strict_equal_from_linear_uniform_shift']+=int(lam==0 and min(delta)==max(delta))
        cnt['positive_monotone_changes_analytic']+=int(ref_jump-ref_gap>0)
        need(violation<=abs(F(rows[j][0])-sols[j]['x'])+abs(F(rows[i][0])-s['x'])+ref_gap,
             'finite error envelope')
        deriv=s['gradient'][c['atom']]
        need(deriv[0]>0,'positive-mass interior derivative')
        peak('rust_fd_vs_exact_derivative',distance(F(fd),*deriv)[1],i)
        exact_fd=(F(rows[h][0])-F(rows[l][0]))/(2*F(c['epsilon']))
        peak('exact_nominal_ratio_vs_derivative',distance(exact_fd,*deriv)[1],i)
        # Compare the secant at the two physical rounded endpoints as well.
        width=F(queries[h]['values'][0])-F(queries[l]['values'][0])
        peak('displacement_epsilon_error',abs(width-2*F(c['epsilon'])),i)
        raw_slope=(F(rows[h][0])-F(rows[l][0]))/width
        peak('rust_secant_actual_width',distance(raw_slope,*deriv)[1],i)
        sec=(sols[h]['x']-sols[l]['x'])/width
        rad=(sols[h]['rad']+sols[l]['rad'])/width
        peak('real_secant_actual_width',distance(sec,*deriv)[1]+rad,i)
    need(dict(observed)==source['upstream_maxima'],'seven reported maxima')
    need(all(x<=(2e-7 if k=='derivative_error'else 2e-12)for k,x in observed.items()),'prior tolerances')
    need(extrema['rust_fd_vs_exact_derivative'][0]<=F(2,10**7),'derivative confirmation')
    need(cnt['work']<=2_000_000 and cnt['positive_monotone_changes_analytic']==192,'all active checks')
    def show(v,k):
        digits=82 if k.endswith('centre_radius')else 32
        return dict(upper=up(v[0],digits),query_index=v[1])
    return dict(schema='P473-finite-check-v1',source_head=source['head'],source_base=source['base'],
                projection_sha256=PIN,linked_blobs=len(source['git_blobs']),identity_files=['INPUTS.json','RUST_OUTPUT.tsv'],
                base_rows=256,extension_rows=576,derivative_comparisons=192,actual_cases=len(rows),
                profile_count=len(source['profiles']),real_model_verified_at_test_points=True,
                all_roundoff_error_bound=None,original_reported_maxima=dict(observed),
                counters=dict(cnt),absolute_upper_bounds={k:show(v,k)for k,v in extrema.items()},
                steps_min=min(r[5]for r in rows),steps_max=max(r[5]for r in rows),
                local_run_is_live_rust=False,uses_decimal_centre=True,integer_scale_decimal_places=65,
                stationary_solver_qualified=False)
if __name__=='__main__':
    print(json.dumps(verify(),indent=2,sort_keys=True,allow_nan=False))
