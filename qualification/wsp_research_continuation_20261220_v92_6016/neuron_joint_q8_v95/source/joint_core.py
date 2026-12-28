"""SOURCE ONLY: one joint L1 proposal and exact validation of one F32 point.
L1 proposes a point; it is not a Euclidean-ball or NDU optimizer. The actual
original-center square16 remains a mandatory exact post-storage gate.
"""
from fractions import Fraction as F
import math
import struct
import warnings
from fkeep_core import need,f64,ceil64,EDITABLE,H,R32,U64,TINY64

METHOD='highs-ds'
OPTIONS={'presolve':True,'time_limit':20.0,'maxiter':1000,
         'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9,
         'threads':1,'random_seed':0}
TAU=155
ABS_FIRST=156
DIM=311
ORIGINAL_ROWS=18251
TOTAL_ROWS=18561
STRICT_MARGIN=F(1,1<<20)
PAGE_ROWS=128

def original_domain(raw):
    need(type(raw) is bytes and len(raw)==5488,'same686 original word roles')
    words=struct.unpack('<686Q',raw)
    lower=tuple(f64(w) for w in words[147:294]);upper=tuple(f64(w) for w in words[294:441])
    b49=tuple(f64(w) for w in words[441:490]);p196=tuple(f64(w) for w in words[490:686])
    need(all(a<=b for a,b in zip(lower,upper)),'original directed box')
    return lower,upper,b49,p196

def one_point_validation(np,endpoint,bound,pages,rounding,write_bytes,
                         emit,record_row,budget,count,ref_reserves):
    need(endpoint.shape==(DIM,) and endpoint.dtype.str=='<f8' and bool(np.isfinite(endpoint).all()),
         'the sole actual finite endpoint')
    raw=endpoint.tobytes(order='C');write_bytes('SOLE_ENDPOINT_311.f64le',raw)
    qwords=[];zwords=[0]*10
    for j in range(155):
        budget('unique_F32_storage',j)
        w=struct.unpack_from('<Q',raw,8*j)[0]
        z=rounding.round_f64_word_to_f32(w);rounding.verify_nearest_even(w,z)
        if j<147:qwords.append(z)
        else:zwords[EDITABLE[j-147]]=z
        count['unique_parameter_RN32_calls']=count.get('unique_parameter_RN32_calls',0)+1
        record_row('STORAGE',{'coordinate':j,'F64_word':format(w,'016x'),
            'F32_word':format(z,'08x'),'actual_nearest_even_verified':True})
    write_bytes('SOLE_Q147.f32le',struct.pack('<147I',*qwords))
    write_bytes('SOLE_SIDECAR_10.f32le',struct.pack('<10I',*zwords))
    q=tuple(f64(rounding.lift_f32_word_to_f64(w)) for w in qwords)
    z=tuple(f64(rounding.lift_f32_word_to_f64(zwords[k])) for k in EDITABLE)
    lo,hi,b49,p=original_domain(bound['parameters_raw'])
    qbox=all(a<=v<=b for a,v,b in zip(lo,q,hi));zbox=all(abs(v)<=1 for v in z)
    fixed=sum(((a-b)*(a-b) for a,b in zip(b49,p[147:])),F(0))
    qcost=sum(((a-b)*(a-b) for a,b in zip(q,p[:147])),F(0))
    zcost=sum((v*v for v in z),F(0));total=fixed+qcost+zcost
    count['actual_candidate_global_square_terms']=204
    storage=qbox and zbox and zwords[7]==zwords[8]==0;global_ok=total<=16
    failed=[];failed_ref=[];failed_tau=[];qdot_values=[None]*18251;next_row=0
    for first,last,raw_A,raw_b in pages():
        need(first==next_row and len(raw_A)==(last-first)*1184,'same original exact comparison pages')
        for i in range(first,last):
            budget('stored_full_original_comparison',i)
            row=bound['rows'][i];words=struct.unpack_from('<148Q',raw_A,(i-first)*1184)
            value=F(0);terms=0
            for j,w in enumerate(words[:147]):
                active=row.family=='new_root' and (j//49+1) in (row.target,row.opponent)
                if w&((1<<63)-1) or active:
                    a=-f64(w);need(abs(a)<=1,'same bounded tanh/bias coefficient')
                    value+=a*q[j];terms+=1
            need(terms==bound['joint_metadata'][i]['terms'] and f64(words[147])==int(row.strict),
                 'same original coefficient work and strict role')
            count['stored_Q_exact_products']=count.get('stored_Q_exact_products',0)+terms
            qdot_values[i]=value
            delta=sum((a*v for a,v in zip(row.c,z)),F(0))
            count['stored_sidecar_exact_products']=count.get('stored_sidecar_exact_products',0)+8
            lhs=value+delta
            ok=lhs>row.rhs if row.strict else lhs>=row.rhs
            ref_ok=lhs>row.rhs+ref_reserves[i] if row.strict else lhs>=row.rhs+ref_reserves[i]
            tau_ok=lhs>=row.rhs+ref_reserves[i]+int(row.strict)*STRICT_MARGIN
            if not ok:failed.append(i)
            if not ref_ok:failed_ref.append(i)
            if not tau_ok:failed_tau.append(i)
            record_row('EXACT_VALIDATION',{'row':i,'original_lhs_exact':str(lhs),
                'original_rhs_exact':str(row.rhs),'strict':row.strict,'original_pass':ok,
                'reference_round_pass':ref_ok,'fixed_positive_margin_pass':tau_ok})
        next_row=last
    need(next_row==18251 and count['stored_Q_exact_products']==915173
         and count['stored_sidecar_exact_products']==146008,'full original exact validation count')
    eligible=storage and global_ok and not failed
    result={'status':'SOLE_JOINT_F32_ENDPOINT_CHECKED','solver_calls':1,
        'actual_storage_passed':storage,'actual_Q_box_passed':qbox,'actual_z_box_passed':zbox,
        'fixed_B49_cost_squared':str(fixed),'Q_P196_cost_squared':str(qcost),
        'sidecar_cost_squared':str(zcost),'zero_extended_total_square_cost':str(total),
        'same_16_bound_passed':global_ok,'original_failed_rows':failed,
        'reference_round_failed_rows':failed_ref,'fixed_margin_failed_rows':failed_tau,
        'reference_bound_applicable_to_stored_point':storage,
        'exact_saved_system_passed':eligible,'quality_B_eligible':eligible,
        'original_total_constraints':18545,'original_comparisons':18251,'original_Q_box_inequalities':294,
        'native_owner_or_actual_policy_or_NDU_qualified':False,'no_repair_clipping_or_second_point':True,
        'L1_optimum_is_not_minimum_L2_or_NDU_optimum':True}
    emit('SOLE_JOINT_EXACT_RESULT.json',result)
    return dict(result,candidate=(tuple(qwords),tuple(zwords)) if eligible else None,
                stored_endpoint=(tuple(qwords),tuple(zwords)),candidate_Q_row_dots=tuple(qdot_values),rows=bound['rows'])

def solve_and_validate(np,linprog,bound,pages,rounding,retention,
                       budget,count,emit,write_bytes,record_row):
    rows=bound['rows'];need(len(rows)==ORIGINAL_ROWS,'all original comparisons')
    lower,upper,b49,p=original_domain(bound['parameters_raw'])
    A=np.zeros((TOTAL_ROWS,DIM),dtype='<f8');b=np.empty(TOTAL_ROWS,dtype='<f8')
    c=np.zeros(DIM,dtype='<f8');c[ABS_FIRST:]=1.0
    maxq={a:sum((max(abs(lower[j]),abs(upper[j])) for j in range((a-1)*49,a*49)),F(0))
          for a in (1,2,3)}
    # A conditional reference bound for a saved-hidden binary64 48-term affine
    # head with at most98 elementary roundings, plus the exact residual wrapper.
    # Actual parent hidden/constant identity and returned bits are checked in B.
    gamma98=98*U64/(1-98*U64);eta98=98*TINY64/(1-98*U64)
    ref=[None]*ORIGINAL_ROWS;next_row=0
    for first,last,raw_A,raw_b in pages():
        need(first==next_row and len(raw_A)==(last-first)*1184 and len(raw_b)==(last-first)*8,
             'whole original matrix page')
        original=np.frombuffer(raw_A,dtype='<f8').reshape(last-first,148)
        A[first:last,:147]=original[:,:147]
        for i in range(first,last):
            budget('joint_full_proposal_assembly',i)
            row=rows[i];offset=(i-first)*148*8
            strict_word=struct.unpack_from('<Q',raw_A,offset+147*8)[0]
            need(f64(strict_word)==int(row.strict),'same original tau sign')
            old_upper=-f64(struct.unpack_from('<Q',raw_b,(i-first)*8)[0])
            need(old_upper==row.original_upper_RHS and row.original_Q_RN32_reserve>=0
                 and bound['old_previous_RHS'][i]<row.rhs+row.original_Q_RN32_reserve<=old_upper,
                 'original Q RN32 reserve and least outward RHS')
            conversion=F(0)
            for j,a in enumerate(row.c):
                converted=float(a);need(math.isfinite(converted),'finite fixed non-dyadic C conversion')
                A[i,147+j]=-converted
                conversion+=abs(F.from_float(converted)-a)*H
            count['new_C_F64_conversions']=count.get('new_C_F64_conversions',0)+8
            A[i,TAU]=int(row.strict)
            reserve_z32=R32*sum((abs(x) for x in row.c),F(0))
            taps=row.taps
            maxz={1:sum((abs(x)*H for x in taps),F(0)),
                  2:(abs(taps[0])+abs(taps[1])+abs(taps[4]))*H,3:F(0)}
            error=F(0)
            for action in (row.target,row.opponent):
                if action not in (1,2,3):continue
                head=gamma98*maxq[action]+eta98
                wrap=(U64*(maxq[action]+head+maxz[action])+TINY64) if action in (1,2) else F(0)
                error+=head+wrap
            ref[i]=error
            rhs=row.rhs+row.original_Q_RN32_reserve+reserve_z32+conversion+error
            upper_rhs=ceil64(rhs);b[i]=-upper_rhs
            record_row('ASSEMBLY',{'row':i,'source_identity':list(row.identity),'strict':row.strict,
                'original_rhs_exact':str(row.rhs),'C_exact':list(map(str,row.c)),
                'Q_RN32_reserve_exact':str(row.original_Q_RN32_reserve),
                'sidecar_RN32_reserve_exact':str(reserve_z32),
                'C_F64_conversion_reserve_exact':str(conversion),
                'conditional_saved_hidden_RN64_reserve_exact':str(error),
                'actual_Actor_bridge_inferred':False,'proposal_rhs_exact':str(rhs),
                'outward_RHS_F64_LE':struct.pack('<d',upper_rhs).hex()})
        next_row=last
    need(next_row==ORIGINAL_ROWS and count['new_C_F64_conversions']==146008,'whole joint original assembly')
    centers=tuple(p[:147])+(F(0),)*8
    for j,center in enumerate(centers):
        r=ORIGINAL_ROWS+2*j;value=float(center)
        need(F.from_float(value)==center,'lossless original LP center')
        A[r,j]=1.0;A[r,ABS_FIRST+j]=-1.0;b[r]=value
        A[r+1,j]=-1.0;A[r+1,ABS_FIRST+j]=-1.0;b[r+1]=-value
    count['absolute_value_epigraph_rows']=310
    qbounds=tuple((float(a),float(z)) for a,z in zip(lower,upper))
    need(all(F.from_float(a)==lo and F.from_float(z)==hi for (a,z),lo,hi in zip(qbounds,lower,upper)),
         'same exact original directed bound words')
    bounds=qbounds+((-1.0,1.0),)*8+((float(STRICT_MARGIN),float(STRICT_MARGIN)),)+((0.0,None),)*155
    need(len(bounds)==DIM and bool(np.isfinite(A).all()) and bool(np.isfinite(b).all()),'complete finite proposal')
    count['numeric_proposal_array_bytes']=A.nbytes+b.nbytes+c.nbytes
    kept=[]
    for first in range(0,TOTAL_ROWS,PAGE_ROWS):
        budget('retain_complete_actual_joint_LP',first);last=min(first+PAGE_ROWS,TOTAL_ROWS)
        kept.append({'first':first,'last':last,
            'A':retention.record_array(np,'JOINT_A_%05d'%first,A[first:last],write_bytes,count),
            'b':retention.record_array(np,'JOINT_b_%05d'%first,b[first:last],write_bytes,count)})
    emit('JOINT_ACTUAL_PROBLEM.json',{'parameters':155,'Q_parameters':147,'sidecar_parameters':8,
        'tau_column':TAU,'absolute_value_auxiliaries':155,'columns':DIM,'rows':TOTAL_ROWS,
        'original_comparison_rows':18251,'original_box_inequalities_bound_only':294,
        'additional_epigraph_rows':310,'strict_margin_exact':str(STRICT_MARGIN),
        'objective_kind':'min sum absolute deviations from original P_Q and zero sidecar',
        'objective':retention.record_array(np,'JOINT_OBJECTIVE',c,write_bytes,count),
        'bounds':bounds,'matrix_pages':kept,'method':METHOD,'options':OPTIONS,
        'original_square16_checked_only_after_actual_storage':True,
        'numerical_infeasibility_is_not_original_F_round_infeasibility':True,
        'original_Q_fixed':False,'original_B49_and_body_fixed':True,'feature_rescaling':False})
    need(count.get('solver_calls_started',0)==0,'exactly one declared LP call')
    budget('before_unique_joint_LP',0);count['solver_calls_started']=1;caught=[]
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            result=linprog(c,A_ub=A,b_ub=b,bounds=bounds,method=METHOD,options=dict(OPTIONS))
        count['solver_calls_returned']=1
    except BaseException as error:
        emit('SOLVER_EXCEPTION.json',{'type':type(error).__name__,'message':str(error),
            'no_retry':True,'warnings':[str(x.message) for x in caught]})
        raise
    emit('SOLVER_RETURN_ORIGINAL.json',{'fields':retention.retain_result(np,result,write_bytes,count),
        'warnings':[{'category':type(x.message).__name__,'message':str(x.message),
            'filename':x.filename,'lineno':x.lineno} for x in caught],
        'no_numerical_status_or_tolerance_is_exact_original_proof':True})
    x=result.get('x')
    if not(isinstance(x,np.ndarray) and x.shape==(DIM,) and x.dtype.str=='<f8' and bool(np.isfinite(x).all())):
        return {'status':'NO_FINITE_SOLE_JOINT_ENDPOINT','solver_calls':1,'candidate':None,
                'stored_endpoint':None,'full_original_F_round_infeasibility_proved':False,'quality_B_eligible':False}
    return one_point_validation(np,x,bound,pages,rounding,write_bytes,emit,record_row,budget,count,ref)
