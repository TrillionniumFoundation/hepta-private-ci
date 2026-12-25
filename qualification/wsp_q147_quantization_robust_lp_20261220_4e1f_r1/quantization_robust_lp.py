"""Frozen domain-wide RN-even margins and inner box for the same Q147 target.

No optimization runs at import. The numerical LP is only a construction;
the original exact check and original Actor/value gates remain authoritative.
"""
from fractions import Fraction as F
from collections import Counter
from event_io import need,write_json
import fixed_belief_linf_lp as inherited

GUARD=inherited.GUARD
NUMERIC_TOLERANCE=inherited.NUMERIC_TOLERANCE
LP_OPTIONS=inherited.LP_OPTIONS
F32_OVERFLOW_MIDPOINT=F(1<<128)-F(1<<103)

def power_of_two(exponent):
    return F(1<<exponent) if exponent>=0 else F(1,1<<(-exponent))

def floor_log2_positive(value):
    value=F(value);need(value>0,'Strictly positive finite rational magnitude')
    exponent=value.numerator.bit_length()-value.denominator.bit_length()
    if power_of_two(exponent)>value:exponent-=1
    need(power_of_two(exponent)<=value<power_of_two(exponent+1),'Exact binade enclosure')
    return exponent

def rn_domain_bound(maximum):
    maximum=F(maximum)
    need(0<maximum<F32_OVERFLOW_MIDPOINT,'Entire coordinate domain below F32 overflow midpoint')
    exponent=floor_log2_positive(maximum)
    delta=power_of_two(max(exponent-24,-150))
    return delta,exponent

def compile_lp(np,jc,p,theta0,selected,cost):
    from scipy.sparse import csr_matrix,hstack,vstack,eye
    parent=list(map(jc.frac,p['parent']))
    reference=list(map(jc.frac,p['reference']))
    base=list(map(jc.frac,theta0))
    reference_cap2=sum(((a-b)**2 for a,b in zip(reference,parent)),F(0))
    belief2=sum(((a-b)**2 for a,b in zip(base[147:],parent[147:])),F(0))
    need(reference_cap2==F(selected['total_head_cap_squared_exact']) and reference_cap2-belief2==F(selected['Q_radius_squared_exact']),'Same frozen target and original screen identity; reference cap is not reinstated')
    radius2=jc.HEAD_RADIUS_SQUARED-belief2
    need(jc.HEAD_RADIUS_SQUARED==16 and radius2>0,'Original parent head radius4')
    halfside=inherited.sqrt_dyadic_lower(radius2/F(147))
    need(F(147)*halfside*halfside<=radius2,'Inscribed outer box exact norm guarantee')
    delta=[];inner_lower=[];inner_upper=[];domain_rows=[];lower=[];upper=[]
    for j in range(147):
        maximum=abs(parent[j])+halfside
        dj,exponent=rn_domain_bound(maximum)
        lo=parent[j]-halfside+dj;hi=parent[j]+halfside-dj
        need(lo<hi,'Quantization inner box is nonempty')
        low=inherited.upward(lo);high=inherited.downward(hi)
        need(lo<=F(low)<=F(high)<=hi,'Binary64 LP bounds lie inside exact shrunken box')
        need(abs(base[j]-parent[j])<=halfside,'Original R3 lies in inherited outer box')
        delta.append(dj);inner_lower.append(lo);inner_upper.append(hi);lower.append(low);upper.append(high)
        domain_rows.append({'coordinate':j,'parent_exact':str(parent[j]),'maximum_magnitude_exact':str(maximum),
          'binade_exponent':exponent,'rounding_error_bound_exact':str(dj),'inner_lower_exact':str(lo),
          'inner_upper_exact':str(hi),'LP_lower_F64_exact':str(F(low)),'LP_upper_F64_exact':str(F(high))})
    cost['exact_quantization_domain_bounds']=147
    extras=selected['selected']['extra_comparisons'];rows=list(p['rows'])+extras
    need(len(rows)==19959 and len(extras)==16,'Same complete comparisons and path')
    A=np.zeros((len(rows),147),dtype=np.float64)
    rhs=np.empty(len(rows));old_rhs=np.empty(len(rows));cache={}
    db=[a-b for a,b in zip(base[147:],reference[147:])]
    trust_min=F(1);extra_parent={};constant_exact_pass=0;exact_E=[]
    for gi,center in enumerate(p['centers']):
        h=list(map(jc.frac,p['H'][gi]));d=inherited.dot(h,db)
        need(abs(d)<=jc.RHO,'R3 fixed Belief trust')
        trust_min=min(trust_min,jc.RHO-abs(d));iv=jc.decode_interval(center['interval'])
        need(abs(iv['z0'])+jc.RHO<700,'Original clip-free interval')
        errors=[inherited.dot([abs(x) for x in h],delta[j*49:(j+1)*49]) for j in range(3)]
        cache[gi]=(iv['t_mid']+iv['g_mid']*d,iv['eps0']+jc.RHO*iv['eps1']+jc.CURVATURE_REMAINDER*d*d,errors)
    for i,row in enumerate(rows):
        gi,w,u,beta=int(row['group_index']),int(row['witness']),int(row['unsafe']),int(row['beta'])
        h=p['H'][gi];need(beta==jc.BETA[w]-jc.BETA[u],'Original action beta')
        if w in (1,2,3):A[i,49*(w-1):49*w]+=h
        if u in (1,2,3):A[i,49*(u-1):49*u]-=h
        mid,error,head_E=cache[gi]
        Ei=((head_E[w-1] if w in (1,2,3) else F(0))+
            (head_E[u-1] if u in (1,2,3) else F(0))) if w!=u else F(0)
        absolute_bound=F(row['margin'])-(beta*mid-abs(beta)*error)
        if i<len(p['rows']):
            need(np.array_equal(A[i],p['C'][i,:147]),'Original Q coefficients identical')
        else:
            if gi not in extra_parent:
                hf=list(map(jc.frac,h))
                extra_parent[gi]=[inherited.dot(hf,parent[j*49:(j+1)*49]) for j in range(3)]
            qp=extra_parent[gi]
            parent_difference=(qp[w-1] if w in (1,2,3) else F(0))-(qp[u-1] if u in (1,2,3) else F(0))
            need(absolute_bound-parent_difference==F(row['rhs_centered_parent_exact']),'Same selected original RHS after exact coordinate translation')
        old_tightened=absolute_bound+GUARD
        tightened=old_tightened+Ei
        old_rhs[i]=inherited.upward(old_tightened);rhs[i]=inherited.upward(tightened)
        if not np.any(A[i]):
            need(Ei==0 and old_tightened<=0 and tightened<=0 and rhs[i]<=0,'Original exact constant comparison gate')
            constant_exact_pass+=1
        exact_E.append(Ei)
    need(np.isfinite(A).all() and np.isfinite(rhs).all(),'Finite robust linear system')
    active=np.flatnonzero(np.any(A!=0,axis=1));q0=np.asarray(theta0[:147],dtype=np.float64)
    old_initial_slack=A@q0-old_rhs
    robust_initial_slack=A@q0-rhs
    need(float(np.min(old_initial_slack[:len(p['rows'])]))>=0,'Frozen R3 original comparison guard consistency')
    need(constant_exact_pass==11094 and len(active)==8865,'Unchanged constant and active row extent')
    # R3 need not already satisfy the new robust inner approximation. No warm start.
    all_q=csr_matrix(A[active]);zeros=csr_matrix((len(active),1))
    ident=eye(147,format='csr');minus_one=csr_matrix(-np.ones((147,1)))
    aub=vstack([hstack([-all_q,zeros],format='csr'),hstack([ident,minus_one],format='csr'),
                hstack([-ident,minus_one],format='csr')],format='csr')
    bub=np.r_[-rhs[active],q0,-q0];c=np.r_[np.zeros(147),1.0]
    bounds=list(zip(lower,upper))+[(0.0,None)]
    augmented=dict(p);augmented['rows']=rows
    cost['exact_constant_rows_checked']=constant_exact_pass
    cost['LP_compiled_comparison_rows']=len(rows)
    cost['robust_comparison_bound_rows']=len(rows)
    active_E=[exact_E[int(i)] for i in active]
    info={'original_comparisons':len(p['rows']),'extra_comparisons':len(extras),'all_comparisons':len(rows),
      'constant_comparisons_exactly_checked_and_omitted_from_solver':constant_exact_pass,
      'solver_comparison_rows':len(active),'epigraph_rows':294,'solver_rows':aub.shape[0],'solver_columns':148,
      'Q_radius_squared_exact':str(radius2),'parent_head_radius_squared_exact':'16','reference_head_cap_removed':True,
      'outer_box_halfside_exact':str(halfside),'box_guarantee_147_halfside_squared_exact':str(F(147)*halfside*halfside),
      'fixed_Belief_norm_squared_exact':str(belief2),'fixed_Belief_minimum_trust_slack_exact':str(trust_min),
      'RHS_guard_exact':str(GUARD),'rounding_bounds_histogram':dict(Counter(str(x) for x in delta)),
      'minimum_active_rounding_margin_exact':str(min(active_E)),'maximum_rounding_margin_exact':str(max(exact_E)),
      'domain_error_bounds_not_fitted_to_solver_return':True,'absolute_Q_coordinates':True,
      'R3_original_tightened_minimum_float_slack':float(np.min(old_initial_slack[:len(p['rows'])])),
      'R3_robust_tightened_minimum_float_slack_diagnostic_only':float(np.min(robust_initial_slack)),
      'original_acceptance_inequalities_unchanged':True,'constructed_LP_is_stricter_inner_approximation':True,
      'continuous_point_all_robust_slacks_exactly_verified':False,
      'numerical_LP_matrix_and_RHS_are_not_exact_arithmetic_feasibility_proof':True}
    return {'A':A,'rhs':rhs,'active':active,'c':c,'A_ub':aub,'b_ub':bub,'bounds':bounds,
      'q0':q0,'halfside':halfside,'parent_Q_exact':parent[:147],'augmented':augmented,'info':info,
      'delta_exact':delta,'inner_lower_exact':inner_lower,'inner_upper_exact':inner_upper,
      'private_domain_rows':domain_rows,'private_comparison_E_exact':[str(x) for x in exact_E]}

def solve_once(np,problem,private,cost):
    q,raw_report=inherited.solve_once(np,problem,private,cost)
    report=dict(raw_report)
    report['inherited_solver_report_preserved']=True
    report['continuous_point_all_robust_slacks_exactly_verified']=False
    report['original_exact_and_Actor_gates_remain_required']=True
    if q is not None:
        inside=all(problem['inner_lower_exact'][j]<=F(float(q[j]))<=problem['inner_upper_exact'][j] for j in range(147))
        report['all_returned_Q_words_inside_exact_shrunken_box']=inside
        if not inside:
            q=None
            report['status']='LP_RETURN_OUTSIDE_EXACT_QUANTIZATION_INNER_BOX'
            report['numerically_eligible_for_single_candidate_freeze']=False
            report['failed_return_not_a_parameter_candidate']=True
    write_json(private/'QUANTIZATION_LP_REPORT.private.json',report)
    return q,report
