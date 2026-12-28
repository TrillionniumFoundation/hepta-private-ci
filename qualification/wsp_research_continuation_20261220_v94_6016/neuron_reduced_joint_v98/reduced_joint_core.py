"""One original-method LP on V97 retained original rows; source only.

The fixed-tau exact slice is unchanged. No feasibility or convergence claim is
made before the actual sole stored point has passed the original checks.
"""
from fractions import Fraction as F
import hashlib
import struct
import warnings
import joint_core as original
import reduced_saved_inputs

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def solve_and_validate(np,linprog,bound,pages,rounding,retention,
                       budget,count,emit,write_bytes,record_row,
                       reduced_spec,read_pinned):
    need=original.need
    saved=reduced_saved_inputs.load(reduced_spec,read_pinned,budget,count,emit,bound,pages)
    problem=saved['problem']
    need(problem['method']==original.METHOD and problem['options']==original.OPTIONS,
         'same method, presolve, tolerances, time20 and maxiter1000')
    need(problem['bounds'][155]==[float(original.STRICT_MARGIN)]*2,
         'same fixed tau, never a free objective variable')
    a_raw,b_raw,c_raw=saved['A'],saved['b'],saved['objective']
    need(len(a_raw)==10518*311*8 and len(b_raw)==10518*8 and len(c_raw)==311*8,
         'actual reduced shape')
    A=np.frombuffer(a_raw,dtype='<f8').reshape(10518,311)
    b=np.frombuffer(b_raw,dtype='<f8');c=np.frombuffer(c_raw,dtype='<f8')
    need(A.flags.c_contiguous and b.flags.c_contiguous and c.flags.c_contiguous
         and not A.flags.writeable and not b.flags.writeable and not c.flags.writeable
         and bool(np.isfinite(A).all()) and bool(np.isfinite(b).all())
         and bool(np.isfinite(c).all()),'finite immutable actual inputs')
    input_pins={'A':pin(a_raw),'b':pin(b_raw),'objective':pin(c_raw)}
    emit('SOLE_REDUCED_PROBLEM_INPUT.json',{
        'schema':'v98-original-row-subsequence-one-LP',
        'previous_V95_archive':saved['V95_archive'],
        'actual_V97_archive':saved['V97_archive'],
        'actual_V97_result':saved['V97_result'],
        'actual_V97_byte_closure':saved['V97_byte_closure'],
        'exact_equivalence_scope':'same coordinates, original bounds/objective, tau exactly 2^-20',
        'old_rows':18561,'retained_rows':10518,'columns':311,
        'Q147_and_z8_are_absolute_parameters':True,
        'P196_center_and_fixed_B49_unchanged':True,
        'original_square16_is_still_post_storage_gate':True,
        'method':original.METHOD,'options':dict(original.OPTIONS),
        'array_pins':input_pins,'bounds':problem['bounds'],
        'kept_original_rows':saved['kept'],'new_feature_scaling':False,
        'warm_start':None,'full_original_constraint_validation_required':True,
        'L1_is_not_L2_or_NDU_optimality':True})
    need(count.get('solver_calls_started',0)==0,'one declared solve')
    budget('before_one_reduced_LP',0);count['solver_calls_started']=1;caught=[]
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            result=linprog(c,A_ub=A,b_ub=b,bounds=problem['bounds'],
                           method=original.METHOD,options=dict(original.OPTIONS))
        count['solver_calls_returned']=1
    except BaseException as error:
        emit('SOLVER_EXCEPTION.json',{'type':type(error).__name__,'message':str(error),
            'no_retry':True,'warnings':[str(x.message) for x in caught]})
        raise
    need(input_pins=={'A':pin(A.tobytes()),'b':pin(b.tobytes()),'objective':pin(c.tobytes())},
         'caller arrays stayed the original words')
    emit('SOLVER_RETURN_ORIGINAL.json',{
        'fields':retention.retain_result(np,result,write_bytes,count),
        'warnings':[{'category':type(x.message).__name__,'message':str(x.message),
                     'filename':x.filename,'lineno':x.lineno} for x in caught],
        'old_V95_attempt_not_continued_or_overwritten':True,
        'numerical_status_is_not_exact_infeasibility_or_optimality':True})
    x=result.get('x')
    if not(isinstance(x,np.ndarray) and x.shape==(311,) and x.dtype.str=='<f8'
           and bool(np.isfinite(x).all())):
        return {'status':'NO_FINITE_SOLE_REDUCED_JOINT_ENDPOINT','solver_calls':1,
            'candidate':None,'stored_endpoint':None,'quality_B_eligible':False,
            'full_original_F_round_infeasibility_proved':False,
            'method_or_iteration_cap_not_retuned':True}

    # The unchanged original validator rounds each physical coordinate once.
    # Guard mapping reuses exactly those stored words, with no repaired point.
    z=[None]*8;guarded_failures=[];storage_rows=0;guarded_rows=0
    def retain_and_map(kind,row):
        nonlocal storage_rows,guarded_rows
        record_row(kind,row)
        if kind=='STORAGE':
            j=row['coordinate'];storage_rows+=1
            if j>=147:
                w=int(row['F32_word'],16)
                z[j-147]=original.f64(rounding.lift_f32_word_to_f64(w))
        elif kind=='EXACT_VALIDATION':
            i=row['row'];need(i==guarded_rows and all(v is not None for v in z),
                             'all stored words before each original row')
            # Original V95 A stores NEGATIVE C coefficients.
            words=struct.unpack_from('<8Q',saved['original_C_words'],i*64)
            correction=F(0)
            for k,w in enumerate(words):
                correction+=(-original.f64(w)-bound['rows'][i].c[k])*z[k]
            count['guarded_conversion_correction_products']=count.get(
                'guarded_conversion_correction_products',0)+8
            lhs=F(row['original_lhs_exact'])+correction
            rhs=-original.f64(struct.unpack_from('<Q',saved['original_b_words'],i*8)[0])
            threshold=rhs+int(bound['rows'][i].strict)*original.STRICT_MARGIN
            passed=lhs>=threshold
            if not passed:guarded_failures.append(i)
            record_row('SAVED_GUARDED_MAPPING',{
                'row':i,'same_stored_parameter_point':True,
                'stored_C_coefficient_lhs_exact':str(lhs),
                'original_V95_saved_rhs_with_fixed_tau':str(threshold),
                'guarded_original_row_passed':passed})
            guarded_rows+=1
    outcome=original.one_point_validation(np,x,bound,pages,rounding,write_bytes,
        emit,retain_and_map,budget,count,saved['reference_reserves'])
    need(storage_rows==155 and guarded_rows==18251 and
         count['guarded_conversion_correction_products']==146008,
         'one RN32 point and complete original guarded mapping')
    tau_word=struct.pack('<d',float(x[155]))
    tau_exact=original.f64(struct.unpack('<Q',tau_word)[0])
    mapping={'schema':'v98-sole-stored-point-full-original-mapping',
        'original_comparison_count':18251,'original_Q_box_inequalities':294,
        'physical_coordinates':155,'old_tau_fixed_exact':str(original.STRICT_MARGIN),
        'returned_solver_tau_exact':str(tau_exact),
        'returned_solver_tau_matches_exact_slice':tau_exact==original.STRICT_MARGIN,
        'guarded_failed_rows':guarded_failures,
        'stored_physical_point_passes_full_guarded_exact_slice':
            outcome['actual_storage_passed'] and not guarded_failures,
        'auxiliary_extension':'real t_j=abs(x_j-P_j); original 310 epigraph rows and unchanged L1 objective',
        'auxiliary_extension_is_not_another_physical_candidate':True,
        'original_saved_system_passed':outcome['exact_saved_system_passed'],
        'same_original_P196_square16_gate_passed':outcome['same_16_bound_passed'],
        'quality_B_eligible':outcome['quality_B_eligible'],
        'actual_Actor_or_NDU_qualified':False,
        'raw_and_strengthened_guards_not_conflated':True,
        'solver_optimality_certified':False,'new_solver_calls':1}
    emit('FULL_ORIGINAL_STORED_POINT_MAPPING.json',mapping)
    outcome['full_original_guarded_mapping']=mapping
    outcome['equivalent_reduction_is_not_a_new_target']=True
    return outcome
