"""Fixed-target iterative geometric feasibility; not a closed-form solve."""
import math,time
from fractions import Fraction as F
from event_io import need,BudgetExpired,write_json,save_npz
GUARD=F(1,1<<36)
BALL_SHRINK=F(1)-F(1,1<<30)
STOP_TOLERANCE=2.0**-42
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def float_up(q):
    v=float(q);need(math.isfinite(v),'Nonfinite halfspace bound')
    if F(v)<q:v=math.nextafter(v,math.inf)
    need(F(v)>=q,'RHS upward conversion failed');return v
def sqrt_down(q):
    v=math.sqrt(float(q))
    for _ in range(4):
        if F(v)*F(v)<=q:return v
        v=math.nextafter(v,-math.inf)
    raise ValueError('F64 inward square-root enclosure failed')
def compile_fixed(np,jc,p,theta0,selected):
    parent=list(map(jc.frac,p['parent']));reference=list(map(jc.frac,p['reference']));base=list(map(jc.frac,theta0))
    reference_cap2=sum(((a-b)**2 for a,b in zip(reference,parent)),F(0));bnorm2=sum(((a-b)**2 for a,b in zip(base[147:],parent[147:])),F(0));reference_r2=reference_cap2-bnorm2
    cap2=jc.HEAD_RADIUS_SQUARED;r2=cap2-bnorm2
    need(reference_cap2==F(selected['total_head_cap_squared_exact']) and reference_r2==F(selected['Q_radius_squared_exact']),'Original screen/target norm identity changed')
    need(cap2==F(16) and r2>0,'Original parent radius4 Q ball')
    extra=selected['selected']['extra_comparisons'];specs=list(p['rows'])+extra;A=np.zeros((len(specs),147),dtype=np.float64);rhs=np.empty(len(specs));cache={};trust_min=F(1)
    db=[a-b for a,b in zip(base[147:],reference[147:])]
    for gi,center in enumerate(p['centers']):
        h=list(map(jc.frac,p['H'][gi]));d=dot(h,db);need(abs(d)<=jc.RHO,'Frozen R3 Belief trust failed');trust_min=min(trust_min,jc.RHO-abs(d))
        iv=jc.decode_interval(center['interval']);err=iv['eps0']+jc.RHO*iv['eps1']+jc.CURVATURE_REMAINDER*d*d;mid=iv['t_mid']+iv['g_mid']*d
        cache[gi]=(mid,err,[dot(h,parent[49*j:49*(j+1)]) for j in range(3)])
    for i,row in enumerate(specs):
        gi,w,u,beta=int(row['group_index']),int(row['witness']),int(row['unsafe']),int(row['beta']);h=p['H'][gi]
        if w in (1,2,3):A[i,49*(w-1):49*w]+=h
        if u in (1,2,3):A[i,49*(u-1):49*u]-=h
        mid,err,qp=cache[gi];pd=(qp[w-1] if w in (1,2,3) else F(0))-(qp[u-1] if u in (1,2,3) else F(0))
        bound=F(row['margin'])-(beta*mid-abs(beta)*err)-pd
        if i>=len(p['rows']):need(bound==F(row['rhs_centered_parent_exact']),'Selected comparison changed')
        else:need(np.array_equal(A[i],p['C'][i,:147]),'Original Q147 coefficient mismatch')
        rhs[i]=float_up(bound+GUARD)
    norm2=np.einsum('ij,ij->i',A,A);need(np.isfinite(A).all() and np.isfinite(rhs).all(),'Nonfinite fixed-Belief system')
    zero=norm2==0;need(np.all(rhs[zero]<=0),'Constant halfspace fails')
    radius=sqrt_down(r2*BALL_SHRINK*BALL_SHRINK);x0=np.asarray(theta0[:147]-p['parent'][:147],dtype=np.float64)
    start_slack=A@x0-rhs;need(float(np.min(start_slack[:len(p['rows'])]))>=0,'Frozen R3 old-constraint linearization inconsistent')
    need(float(np.linalg.norm(x0))<radius,'Inward ball excludes verified R3 start')
    augmented=dict(p);augmented['rows']=specs
    info={'original_comparisons':len(p['rows']),'extra_comparisons':len(extra),'all_comparisons':len(specs),'zero_coefficient_rows':int(np.sum(zero)),'Q_radius_squared_exact':str(r2),'numeric_inward_radius':radius,'head_cap_squared_exact':str(cap2),'reference_head_cap_squared_exact':str(reference_cap2),'additional_reference_head_cap_retained':False,'fixed_Belief_norm_squared_exact':str(bnorm2),'fixed_Belief_minimum_trust_slack_exact':str(trust_min),'R3_original_tightened_minimum_float_slack':float(np.min(start_slack[:len(p['rows'])])),'R3_extra_tightened_minimum_float_slack':float(np.min(start_slack[len(p['rows']):])),'rhs_upward_guard_exact':str(GUARD),'ball_shrink_exact':str(BALL_SHRINK)}
    return A,rhs,norm2,radius,x0,augmented,info
def project_once(np,A,rhs,norm2,radius,x0,private,cost):
    cost['geometric_projection_solver_calls']+=1
    active=np.flatnonzero(norm2>0);x=x0.copy();dual=np.zeros(len(rhs));ball_correction=np.zeros(147);trace=[];status='SWEEP_LIMIT_WITHOUT_NUMERICAL_FEASIBILITY';sweep=0;start=time.perf_counter()
    def metrics(k):
        slack=A@x-rhs;n=float(np.linalg.norm(x));low=float(np.min(slack))
        return {'completed_sweeps':k,'minimum_tightened_float_slack':low,'negative_tightened_rows':int(np.sum(slack<0)),'Q_norm_from_parent':n,'wall_seconds':time.perf_counter()-start,'numerical_feasible':bool(low>=-STOP_TOLERANCE and n<=radius*(1+2.0**-48))}
    try:
        first=metrics(0);trace.append(first)
        if first['numerical_feasible']:status='FIRST_NUMERICALLY_FEASIBLE_ITERATE'
        else:
            for sweep in range(1,201):
                for i in active:
                    old=dual[i];new=max(0.0,old+(rhs[i]-float(np.dot(A[i],x)))/norm2[i]);change=new-old
                    if change!=0.0:x+=change*A[i];cost['nonzero_halfspace_corrections']+=1
                    dual[i]=new;cost['halfspace_projection_visits']+=1
                y=x+ball_correction;length=float(np.linalg.norm(y));z=y*(radius/length) if length>radius else y
                ball_correction=y-z;x=z;cost['ball_projections']+=1
                need(np.isfinite(x).all() and np.isfinite(dual).all(),'Nonfinite projection state')
                row=metrics(sweep);trace.append(row);cost['completed_projection_sweeps']=sweep
                if sweep%10==0 or row['numerical_feasible']:
                    print(__import__('json').dumps({'stage':'geometric_projection',**row}),flush=True)
                if row['numerical_feasible']:status='FIRST_NUMERICALLY_FEASIBLE_ITERATE';break
    except BudgetExpired:
        status='WALL_LIMIT_WITHOUT_NUMERICAL_FEASIBILITY'
    last=save_npz(np,private/'LAST_PROJECTION_ITERATE.private.npz',x=x,halfspace_dual=dual,ball_correction=ball_correction)
    report={'status':status,'accepted_as_parameter_candidate':status=='FIRST_NUMERICALLY_FEASIBLE_ITERATE','maximum_sweeps':200,'sweep_in_progress_or_completed':sweep,'trace':trace,'last_iterate':last,'wall_seconds':time.perf_counter()-start,'scope':'single fixed target; iterative geometric feasibility, no neural backprop; failed projection is not infeasibility proof'}
    write_json(private/'PROJECTION_REPORT.private.json',report)
    return x,report
