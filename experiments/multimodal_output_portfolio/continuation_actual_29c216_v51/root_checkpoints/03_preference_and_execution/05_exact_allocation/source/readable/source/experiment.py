"""Six equation-defined solves and two deliberate verification rejections."""
from fractions import Fraction as F
import contract as R
from cases import CASES, NEGATIVE_CONTROLS
from rational import Arithmetic, require
import solver
import baselines
import verification


def run(keep, guard):
    require(len(CASES)==R.CASE_COUNT and len(NEGATIVE_CONTROLS)==R.NEGATIVE_COUNT
            and len({c['id'] for c in CASES})==R.CASE_COUNT, 'Exactly the fixed finite cases')
    results=[]; witnesses={}; problems={}; count=0; records=0
    for number, case in enumerate(CASES):
        guard(); prefix='%02d.%s'%(number,case['id']); progress={}; completed=[]; counters=[]
        request=keep(prefix+'.REQUEST',case); records+=1
        try:
            op=Arithmetic(R.SOLVER_OPS,guard); counters.append(op)
            optimum=solver.solve(case['problem'],op,guard,progress)
            original=keep(prefix+'.SOLVER_RETURN',optimum); records+=1; completed.append(original)
            op=Arithmetic(R.OTHER_OPS,guard); counters.append(op)
            comparisons=baselines.evaluate(case['problem'],op)
            baseline_ack=keep(prefix+'.BASELINES_RETURN',comparisons); records+=1; completed.append(baseline_ack)
            witness={k:optimum[k] for k in ('allocation','lambda','mu','nu','value')}
            op=Arithmetic(R.OTHER_OPS,guard); counters.append(op)
            checked=verification.solution(case['problem'],witness,op)
            checked_ack=keep(prefix+'.KKT_VERIFICATION_RETURN',checked); records+=1; completed.append(checked_ack)
            op=Arithmetic(R.OTHER_OPS,guard); counters.append(op)
            gaps=verification.comparisons(case['problem'],comparisons,optimum['value'],case['expected'],op)
            gap_ack=keep(prefix+'.COMPARISON_VERIFICATION_RETURN',gaps); records+=1; completed.append(gap_ack)
            require(checked['passed'] is True and len(checked['checks'])==8
                    and gaps['passed'] is True and len(gaps['checks'])==12
                    and optimum['face_attempts']==R.FACES_PER_CASE, 'All exact case verification conditions')
            count+=sum(x.count for x in counters); require(count<=R.TOTAL_OPS,'Aggregate rational operation cap')
            witnesses[case['id']]=witness; problems[case['id']]=case['problem']
            results.append({'case':case['id'],'equation':case['equation'], 'allocation':optimum['allocation'],
                'joint_value':optimum['value'],'single_value':gaps['greedy_value'],
                'uniform_value':gaps['uniform_value'],'gaps':gaps['gaps'],
                'budget_slack':checked['budget_slack'],'lambda':optimum['lambda'],
                'mu':optimum['mu'],'nu':optimum['nu'], 'face_attempts':optimum['face_attempts'],
                'operations':sum(x.count for x in counters),'request':request,'solver':original,
                'baselines':baseline_ack,'verification':checked_ack,'comparison_verification':gap_ack})
        except BaseException as exc:
            try:
                keep(prefix+'.FAILURE_PREFIX',{'case':case,'solver_progress':progress,
                    'complete_returns':tuple(completed),'arithmetic_counts':tuple(x.count for x in counters),
                    'error_type':type(exc).__name__,'error_message':str(exc),
                    'completed_case_ids':tuple(x['case'] for x in results)})
            except BaseException as preservation:
                raise exc from preservation
            raise
    negatives=[]
    for number, item in enumerate(NEGATIVE_CONTROLS):
        guard(); op=Arithmetic(R.OTHER_OPS,guard); witness=dict(witnesses[item['case']])
        if item['change']=='lambda_to_zero':
            witness['lambda']=F(); failed_condition='stationarity'
        elif item['change']=='value_plus_one':
            witness['value']=op.add(witness['value'],F(1)); failed_condition='objective_recomputed_independently'
        else:raise ValueError('Unknown fixed negative control')
        request=keep('N%02d.%s.REQUEST'%(number,item['id']),
            {'definition':item,'problem':problems[item['case']],'witness':witness}); records+=1
        answer=verification.solution(problems[item['case']],witness,op)
        returned=keep('N%02d.%s.RETURN'%(number,item['id']),answer); records+=1
        require(answer['passed'] is False and len(answer['checks'])==8
                and answer['checks'][failed_condition] is False
                and all(v is True for k,v in answer['checks'].items() if k!=failed_condition),
                'Precisely the predeclared corrupted relation must be rejected')
        count+=op.count; require(count<=R.TOTAL_OPS,'Aggregate rational operation cap')
        negatives.append({'id':item['id'],'expected_failed_condition':failed_condition,
            'rejection_observed':True,'request':request,'return':returned,'operations':op.count})
    require(records==R.COMPLETE_RECORDS and len(results)==R.CASE_COUNT
            and sum(x['face_attempts'] for x in results)==R.TOTAL_FACES,
            'Complete six-case/two-negative finite record count')
    return {'schema':R.PROFILE,'passed':True,'cases':tuple(results),'negative_controls':tuple(negatives),
            'counts':{'case_solves':6,'face_attempts':972,'KKT_verifications':8,
                'comparison_verifications':6,'single_line_returns':24,'uniform_returns':6,
                'complete_records':34,'positive_boolean_conditions':120,'expected_rejection_gates':2,
                'counted_arithmetic_operations':count},
            'equations_are_synthetic_not_model_quality':True,'full_real_model_or_dynamic_optimality_claimed':False,
            'model_target_native_codec_interval_calls':0}
