"""Sufficient neighbourhood bound for arbitrary perturbations inside specified componentwise budgets."""
from rollout import inputs,save,ROOT
import json
from intervals import *
import ridge,frontend,law

def families(x):
    # Positive common-scale coefficients at t^1 and t^2.
    return [upper(v) for v in x]
def uniform_bounds(row,scope,ref,y,rd,rf,Y,F):
    n=ref['n']
    z=ref['X'];X=z[:n]
    w=ref['W'];inv=ref['A'];J=ref['J']
    Zo=ridge.ones_append(arr(row['features']))
    xo=Zo[:n]
    wo=arr(row[scope+'_parameters']).T
    G=arr(row[scope+'_gram'])
    c=arr(row[scope+'_cross'])
    R=np.concatenate([rf,empty(264,1)],axis=1)
    Rt=R[:n]
    a=np.abs
    gram=cap(a(G-xo.T@xo))
    rhs=cap(a(c-xo.T@y[:n]))
    solve=cap(a((G+ref['penalty'])@wo-c))
    evals=[cap(a(arr(row[scope+'_'+k])-Zo@wo)) for k in ('predictions','batch_predictions')]
    prediction=np.array([[I(max(i.hi,j.hi),max(i.hi,j.hi))] for i,j in zip(evals[0].flat,evals[1].flat,strict=True)])
    # For any observations obeying t times R and the four roundoff budgets:
    # dW = A*[v+s-UW-X^T D W-D^T(XW-y)-D^T D W] - A*(dG) dW.
    # dG includes U. Use Q1,Q2 for the part independent of dW, M1,M2 for feedback.
    G1=gram+a(X).T@Rt+Rt.T@a(X)
    G2=Rt.T@Rt
    C1=rhs+Rt.T@a(y[:n])
    M1=a(inv)@G1
    M2=a(inv)@G2
    e=R@a(w)
    B=rhs+solve+gram@a(w)+Rt.T@a(X@w-y[:n])
    Q1=a(inv)@B+ref['L_abs']@e[:n]
    Q2=a(inv)@(Rt.T@e[:n])
    # Predictions use Z A times the same residual plus all-row design and evaluation change.
    P1=prediction+a(J)@B+ref['hat_abs']@e[:n]
    for i in range(n,len(z)):P1[i,0]=P1[i,0]+e[i,0]
    P2=a(J)@(Rt.T@e[:n])
    N1=R+a(J)@G1
    N2=a(J)@G2
    ratios=ridge.ratio_upper
    scaled_first=[max(ratios(rd,Y),ratios(rf,F),ratios(G1,ref['G']),ratios(C1,ref['cross']),
                      ratios(Q1,w),ratios(P1,ref['P'])),
                  max(ratios(G2,ref['G']),ratios(Q2,w),ratios(P2,ref['P']))]
    def relative_rows(M,col):return ratios(M.sum(1).reshape(-1,1),col)
    scaled_feedback=[max(relative_rows(M1,w),relative_rows(N1,ref['P'])),
                     max(relative_rows(M2,w),relative_rows(N2,ref['P']))]
    w_size=[mag(Q1),mag(Q2)]
    rho=[norm_inf(M1).hi,norm_inf(M2).hi]
    return dict(direct=scaled_first,feedback=scaled_feedback,weight=w_size,rho=rho,
                inputs=dict(gram=upper(mag(gram)),cross=upper(mag(rhs)),solve=upper(mag(solve)),
                            prediction=upper(mag(prediction)),density=upper(mag(rd)),features=upper(mag(rf))))
def evaluate(params,t):
    def f(k):return Q(params[k][0],S)*t+Q(params[k][1],S)*t*t
    if f('rho')>=1:return None
    return f('direct')+f('feedback')*f('weight')/(1-f('rho'))
def summarize(params):
    resolution=2**20
    gate=Q(1,10**10)
    def ok(i):
        e=evaluate(params,Q(i,resolution))
        return e is not None and e<=gate
    l,h=0,resolution
    while ok(h):
        l=h;h*=2
        assert h<2**60
    while h-l>1:
        m=(h+l)//2
        if ok(m):l=m
        else:h=m
    f=evaluate(params,Q(1))
    m=evaluate(params,Q(l,resolution))
    return dict(upper_coefficients={k:families(params[k]) for k in ['direct','feedback','weight','rho']},
             input_maxima=params['inputs'],rho_unit=upper(sum(params['rho'])),sufficient_at_unit=ok(resolution),
             unit_bound=None if f is None else upper(val(f).hi),sufficient_scale=l/resolution,
             next_grid_scale=h/resolution,bound_at_scale=upper(val(m).hi))
def main():
    m,z,raw,groups=inputs()
    config=m['configuration']; y=arr(raw[:,3:4])
    gen,_=frontend.front(raw,config,frontend.decode(m),law.initialization(config))
    X,M,Y,F,_=law.build(z['native-one'],config,gen)
    refs={k:ridge.model(F,y,n) for k,n in [('full',264),('held',200)]}
    out={};cache={}
    checked=json.loads((ROOT/'SUMMARY.json').read_bytes())['full_inputs']
    for group in groups:
        name=group[0];a=z[name]
        _,_,rd,rf=law.pathwise(a,X,M,cache)
        report={k:summarize(uniform_bounds(a,k,ref,y,rd,rf,Y,F)) for k,ref in refs.items()}
        worst=max(head['unit_bound'] for head in report.values())
        scale=min(head['sufficient_scale'] for head in report.values())
        assert checked['per_group'][name]['direct'][0]<=worst
        out[name]=dict(layouts=group,heads=report,worst_unit=worst,sufficient_scale=scale)
        print(name,len(group),'%.5g'%worst,'%.6f'%scale,flush=True)
    save('UNIFORM.json',dict(trace_sha256=m['trace_sha256'],bits=BITS,groups=out,
        layouts_sufficient=sum(len(s['layouts']) for s in out.values() if s['sufficient_scale']>=1)))
if __name__=='__main__':main()
