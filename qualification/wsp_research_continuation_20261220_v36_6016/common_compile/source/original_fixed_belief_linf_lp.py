"""One fixed-target HiGHS dual-simplex LP; original exact gate remains separate."""
import math,time,warnings
from fractions import Fraction as F
from event_io import need,BudgetExpired,write_json,save_npz

GUARD=F(1,1<<36)
NUMERIC_TOLERANCE=2.0**-42
LP_OPTIONS={'time_limit':60.0,'maxiter':5000,'presolve':True,'disp':False,
            'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10,
            'simplex_dual_edge_weight_strategy':'devex','threads':1,'parallel':'off',
            'random_seed':0,'small_matrix_value':1e-12}

def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def upward(q):
    x=float(q);need(math.isfinite(x),'Finite upper conversion')
    if F(x)<q:x=math.nextafter(x,math.inf)
    need(F(x)>=q,'Upper conversion enclosure');return x
def downward(q):
    x=float(q);need(math.isfinite(x),'Finite lower conversion')
    if F(x)>q:x=math.nextafter(x,-math.inf)
    need(F(x)<=q,'Lower conversion enclosure');return x
def sqrt_dyadic_lower(q):
    q=F(q);need(q>=0,'Nonnegative squared box radius');scale=1<<128
    k=math.isqrt((q.numerator<<256)//q.denominator);b=F(k,scale)
    need(b*b<=q<(b+F(1,scale))**2,'Exact 128-bit inward square root');return b

def compile_lp(np,jc,p,theta0,selected,cost):
    from scipy.sparse import csr_matrix,hstack,vstack,eye
    parent=list(map(jc.frac,p['parent']));reference=list(map(jc.frac,p['reference']));base=list(map(jc.frac,theta0))
    reference_cap2=sum(((a-b)**2 for a,b in zip(reference,parent)),F(0));belief2=sum(((a-b)**2 for a,b in zip(base[147:],parent[147:])),F(0))
    need(reference_cap2==F(selected['total_head_cap_squared_exact']) and reference_cap2-belief2==F(selected['Q_radius_squared_exact']),'Same frozen target/screen identity')
    radius2=jc.HEAD_RADIUS_SQUARED-belief2;need(jc.HEAD_RADIUS_SQUARED==16 and radius2>0,'Original parent head radius4')
    halfside=sqrt_dyadic_lower(radius2/F(147));need(F(147)*halfside*halfside<=radius2,'Inscribed box exact norm guarantee')
    lower=[upward(parent[i]-halfside) for i in range(147)];upper=[downward(parent[i]+halfside) for i in range(147)]
    for i in range(147):need(parent[i]-halfside<=F(lower[i])<=base[i]<=F(upper[i])<=parent[i]+halfside,'R3 inside exact inward coordinate box')
    extras=selected['selected']['extra_comparisons'];rows=list(p['rows'])+extras;need(len(rows)==19959 and len(extras)==16,'Same complete comparisons')
    A=np.zeros((len(rows),147),dtype=np.float64);rhs=np.empty(len(rows));cache={};db=[a-b for a,b in zip(base[147:],reference[147:])];trust_min=F(1);extra_parent={};constant_exact_pass=0
    for gi,c in enumerate(p['centers']):
        h=list(map(jc.frac,p['H'][gi]));d=dot(h,db);need(abs(d)<=jc.RHO,'R3 fixed Belief trust');trust_min=min(trust_min,jc.RHO-abs(d));iv=jc.decode_interval(c['interval'])
        need(abs(iv['z0'])+jc.RHO<700,'Original clip-free interval')
        cache[gi]=(iv['t_mid']+iv['g_mid']*d,iv['eps0']+jc.RHO*iv['eps1']+jc.CURVATURE_REMAINDER*d*d)
    for i,row in enumerate(rows):
        gi,w,u,beta=int(row['group_index']),int(row['witness']),int(row['unsafe']),int(row['beta']);h=p['H'][gi]
        need(beta==jc.BETA[w]-jc.BETA[u],'Original action beta')
        if w in (1,2,3):A[i,49*(w-1):49*w]+=h
        if u in (1,2,3):A[i,49*(u-1):49*u]-=h
        mid,error=cache[gi];absolute_bound=F(row['margin'])-(beta*mid-abs(beta)*error)
        if i<len(p['rows']):need(np.array_equal(A[i],p['C'][i,:147]),'Original Q coefficients identical')
        else:
            if gi not in extra_parent:
                hf=list(map(jc.frac,h));extra_parent[gi]=[dot(hf,parent[j*49:(j+1)*49]) for j in range(3)]
            qp=extra_parent[gi];parent_difference=(qp[w-1] if w in (1,2,3) else F(0))-(qp[u-1] if u in (1,2,3) else F(0))
            need(absolute_bound-parent_difference==F(row['rhs_centered_parent_exact']),'Same selected original RHS after exact coordinate translation')
        tightened=absolute_bound+GUARD;rhs[i]=upward(tightened)
        if not np.any(A[i]):need(tightened<=0 and rhs[i]<=0,'Exact constant comparison fails');constant_exact_pass+=1
    need(np.isfinite(A).all() and np.isfinite(rhs).all(),'Finite original linear system');active=np.flatnonzero(np.any(A!=0,axis=1));q0=np.asarray(theta0[:147],dtype=np.float64)
    initial_slack=A@q0-rhs;need(float(np.min(initial_slack[:len(p['rows'])]))>=0,'Frozen R3 old comparison guard consistency')
    all_q=csr_matrix(A[active]);zeros=csr_matrix((len(active),1));ident=eye(147,format='csr');minus_one=csr_matrix(-np.ones((147,1)))
    aub=vstack([hstack([-all_q,zeros],format='csr'),hstack([ident,minus_one],format='csr'),hstack([-ident,minus_one],format='csr')],format='csr')
    bub=np.r_[-rhs[active],q0,-q0];c=np.r_[np.zeros(147),1.0];bounds=list(zip(lower,upper))+[(0.0,None)]
    augmented=dict(p);augmented['rows']=rows;cost['exact_constant_rows_checked']=constant_exact_pass;cost['LP_compiled_comparison_rows']=len(rows)
    info={'original_comparisons':len(p['rows']),'extra_comparisons':len(extras),'all_comparisons':len(rows),'constant_comparisons_exactly_checked_and_omitted_from_solver':constant_exact_pass,'solver_comparison_rows':len(active),'epigraph_rows':294,'solver_rows':aub.shape[0],'solver_columns':148,'Q_radius_squared_exact':str(radius2),'parent_head_radius_squared_exact':'16','reference_head_cap_removed':True,'box_halfside_exact':str(halfside),'box_guarantee_147_halfside_squared_exact':str(F(147)*halfside*halfside),'fixed_Belief_norm_squared_exact':str(belief2),'fixed_Belief_minimum_trust_slack_exact':str(trust_min),'RHS_guard_exact':str(GUARD),'absolute_Q_coordinates':True,'no_parent_plus_step_parameter_rounding':True,'R3_original_tightened_minimum_float_slack':float(np.min(initial_slack[:len(p['rows'])])),'R3_target_path_tightened_minimum_float_slack':float(np.min(initial_slack[len(p['rows']):])),'source_inequalities_unchanged_under_exact_coordinate_translation':True,'box_is_conservative_subset_of_original_parent_radius4':True}
    return {'A':A,'rhs':rhs,'active':active,'c':c,'A_ub':aub,'b_ub':bub,'bounds':bounds,'q0':q0,'halfside':halfside,'parent_Q_exact':parent[:147],'augmented':augmented,'info':info}

def pack_result(value,np):
    if isinstance(value,np.ndarray):return pack_result(value.tolist(),np)
    if isinstance(value,(list,tuple)):return [pack_result(x,np) for x in value]
    if isinstance(value,dict):return {str(k):pack_result(v,np) for k,v in value.items()}
    if isinstance(value,np.generic):return pack_result(value.item(),np)
    if isinstance(value,float) and not math.isfinite(value):return {'nonfinite_float':str(value)}
    if value is None or isinstance(value,(str,int,float,bool)):return value
    return str(value)

def solve_once(np,problem,private,cost):
    from scipy.optimize import linprog
    start=time.perf_counter();result=None;status='LP_NO_RESULT';eligible=False;q=None;metrics={};captured=[];caught=[];error_detail=None;cost['HiGHS_LP_calls']+=1;need(cost['HiGHS_LP_calls']==1,'Single LP invocation cap')
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            result=linprog(problem['c'],A_ub=problem['A_ub'],b_ub=problem['b_ub'],bounds=problem['bounds'],method='highs-ds',options=dict(LP_OPTIONS),x0=None,integrality=None)
        captured=[{'category':type(w.message).__name__,'message':str(w.message)} for w in caught]
        status='LP_STATUS_NOT_ACCEPTED'
        if result.status==0 and bool(result.success):
            y=np.asarray(result.x,dtype=np.float64);need(y.shape==(148,) and np.isfinite(y).all(),'Finite complete LP return')
            q=y[:147].copy();t=float(y[147]);slack=problem['A']@q-problem['rhs'];epigraph=t-np.abs(q-problem['q0'])
            exact_box=all(abs(F(float(q[i]))-problem['parent_Q_exact'][i])<=problem['halfside'] for i in range(147))
            metrics={'minimum_tightened_comparison_float_slack':float(np.min(slack)),'negative_tightened_comparison_rows':int(np.sum(slack<0)),'minimum_epigraph_float_slack':float(np.min(epigraph)),'reported_t':t,'actual_float_Linf_change':float(np.max(np.abs(q-problem['q0']))),'all_returned_Q_words_inside_exact_parent_box':exact_box,'returned_iteration_count':int(result.nit),'numerical_tolerance':NUMERIC_TOLERANCE}
            eligible=bool(float(np.min(slack))>=-NUMERIC_TOLERANCE and float(np.min(epigraph))>=-NUMERIC_TOLERANCE and t>=0 and exact_box and int(result.nit)<=5000)
            status='FIRST_LP_RETURN_NUMERICALLY_ELIGIBLE' if eligible else 'LP_RETURN_FAILED_NUMERICAL_GATE'
    except BudgetExpired:
        status='LP_STAGE_WALL_LIMIT';eligible=False
    except Exception as error:
        status='LP_CALL_OR_NUMERICAL_GATE_EXCEPTION';eligible=False;error_detail={'type':type(error).__name__,'message':str(error)}
    captured=[{'category':type(w.message).__name__,'message':str(w.message)} for w in caught]
    raw_id=write_json(private/'LP_RETURN.private.json',{'status':status,'optimizer_return':pack_result(dict(result),np) if result is not None else None,'warnings':captured,'metrics':metrics,'options':LP_OPTIONS,'error':error_detail,'whole_model_candidate':False})
    if result is not None and getattr(result,'x',None) is not None:save_npz(np,private/'LP_RETURN_VECTOR.private.npz',x=np.asarray(result.x,dtype=np.float64))
    report={'status':status,'numerically_eligible_for_single_candidate_freeze':eligible,'optimizer_reported_status':int(result.status) if result is not None else None,'optimizer_reported_success':bool(result.success) if result is not None else None,'optimizer_reported_message':str(result.message) if result is not None else None,'reported_iterations':int(result.nit) if result is not None and getattr(result,'nit',None) is not None else None,'metrics':metrics,'warning_count':len(captured),'error':error_detail,'raw_return_identity':raw_id,'wall_seconds':time.perf_counter()-start,'optimizer_status_is_not_exact_feasibility_or_optimal_NDU_proof':True,'failed_return_not_a_parameter_candidate':not eligible,'no_warm_start_no_retry':True}
    write_json(private/'LP_REPORT.private.json',report)
    return q if eligible else None,report
