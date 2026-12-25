"""First qualification of the exact local QP, using a distinct face oracle."""
from dataclasses import asdict
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
import argparse,json,os,time
from direction import Problem,solve,strictify,ArithmeticLimit

def vector(values):return tuple(Q(str(x)) for x in values)
def problem(g,a,l,u,w,s):return Problem(vector(g),vector(a),vector(l),vector(u),vector(w),Q(str(s)))
def scalar(value):return str(value)
def objective(p,d):return sum(g*x-w*x*x/2 for g,w,x in zip(p.gradient,p.metric,d))

def oracle(p,emit):
    """Enumerate all box faces and possible active affine boundary, n<=3."""
    candidates=set();n=len(p.gradient)
    for pattern in product((-1,0,1),repeat=n):
        free=[i for i,k in enumerate(pattern) if k==0]
        fixed={i:p.lower[i] if k==-1 else p.upper[i] for i,k in enumerate(pattern) if k}
        for active in (False,True):
            emit('before_oracle_face',pattern=pattern,active=active)
            multiplier=Q(0)
            if active:
                den=sum((p.constraint_gradient[i]**2/p.metric[i] for i in free),Q(0))
                rhs=-p.slack-sum((p.constraint_gradient[i]*v for i,v in fixed.items()),Q(0))
                rhs-=sum((p.constraint_gradient[i]*p.gradient[i]/p.metric[i] for i in free),Q(0))
                if den:multiplier=rhs/den
                elif rhs:
                    emit('oracle_empty_affine_face',pattern=pattern,rhs=rhs)
                    continue
            d=tuple(fixed[i] if i in fixed else (p.gradient[i]+multiplier*p.constraint_gradient[i])/p.metric[i] for i in range(n))
            in_box=not any(x<l or x>u for x,l,u in zip(d,p.lower,p.upper))
            slack=p.slack+sum(a*x for a,x in zip(p.constraint_gradient,d))
            emit('oracle_face_returned',direction=d,multiplier=multiplier,in_box=in_box,slack=slack,objective=objective(p,d))
            if not in_box or slack<0:continue
            candidates.add(d)
    emit('oracle_candidates_before_assertion',candidates=tuple(sorted(candidates)))
    assert candidates
    return max(candidates,key=lambda d:objective(p,d)),len(candidates)

CASES=(
 ('interior_box',([2,-3],[1,1],[-1,-1],[1,1],[1,2],1)),
 ('curved_boundary',([1,0],[0,1],[-1,-1],[1,1],[1,1],0)),
 ('costly_strictifier',([1,-2],[0,1],[-1,-1],[1,1],[1,1],0)),
 ('no_strict_slack',([1,-2],[0,1],[-1,-1],[1,0],[1,1],0)),
 ('stationary_constraint',([1,0],[-1,0],[-1,-1],[1,1],[1,1],0)),
 ('root_plateau',([-1],[1],[-1],[0],[1],0)),
 ('positive_slack_active',([-2],[1],[-1],[1],[1],'1/3')),
 ('unequal_metric',([3,-1,2],[1,2,-1],[-1,-2,-1],[2,1,3],[2,3,'1/2'],'1/5')),
 ('zero_constraint_gradient',([1,-1],[0,0],[-1,-1],[1,1],[1,1],0)),
 ('fixed_coordinate',([4,2],[3,-1],[0,-1],[0,1],[1,2],0)),
 ('zero_gradient',([0,0],[1,-1],[-1,-1],[1,1],[1,1],0)),
 ('dyadic_snapshot',(['1/1048576','-1/4096'],['1/128','1/64'],[-1,-1],[1,1],[1,1],0)),
)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    journal=(out/'journal.jsonl').open('x',encoding='utf8')
    def encode(value):
        if type(value) is Q:return {'fraction':str(value)}
        raise TypeError(type(value).__name__)
    def emit(phase,**fields):
        journal.write(json.dumps({'phase':phase,**fields},default=encode,sort_keys=True,allow_nan=False)+'\n')
        journal.flush();os.fsync(journal.fileno())
    start=time.perf_counter();rows=[];logical_solves=0
    for name,fields in CASES:
        emit('before_case',case=name,declared_inputs=fields)
        p=problem(*fields);emit('before_solve',case=name,inputs=asdict(p))
        s=solve(p);logical_solves+=1;emit('solve_returned',case=name,result=asdict(s))
        emit('before_independent_oracle',case=name)
        expected,count=oracle(p,emit);emit('oracle_returned_before_assertion',case=name,direction=expected,face_candidates=count)
        assert s.direction==expected
        assert objective(p,s.direction)>=0
        emit('before_strictify',case=name,recomputes_exact_solver_once=True)
        f=strictify(p,s);logical_solves+=1 # strictify explicitly recomputes exact solve for binding
        emit('strictify_returned_before_assertion',case=name,result=asdict(f))
        if name in ('stationary_constraint','root_plateau','fixed_coordinate','zero_gradient'):
            assert f.status=='linearized_stationary' and f.direction is None
        if name in ('no_strict_slack','zero_constraint_gradient'):
            assert f.status=='no_strict_first_order_slack' and f.direction is None
        # Check KKT independently from returned direction and multiplier.
        for g,a,w,d,l,u in zip(p.gradient,p.constraint_gradient,p.metric,s.direction,p.lower,p.upper):
            normal=g+s.multiplier*a-w*d
            emit('kkt_before_assertion',case=name,normal=normal,direction_coordinate=d,lower=l,upper=u)
            assert l==u or (normal<=0 if d==l else normal>=0 if d==u else normal==0)
        row={'case':name,'direction':[scalar(x) for x in s.direction],'multiplier':scalar(s.multiplier),
             'objective':scalar(objective(p,s.direction)),'face_candidates':count,'status':f.status,
             'strict_direction':None if f.direction is None else [scalar(x) for x in f.direction],
             'mixing_fraction':scalar(f.mixing_fraction),'evaluated_multipliers':[scalar(x) for x in s.evaluated_multipliers]}
        if name in ('curved_boundary','costly_strictifier'):
            assert s.direction==(Q(1),Q(0))
            assert f.status=='strict_mixed_direction'
            trials=[]
            for k in range(12):
                step=Q(1,2**k);emit('before_polynomial_trial',case=name,trial=k,step=step,direction=f.direction)
                x,y=(step*z for z in f.direction);margin=y-x*x
                gain=p.gradient[0]*x+p.gradient[1]*y
                accepted=margin>=0 and gain>=Q(1,10000)*step*f.gradient_gain
                trials.append({'step':scalar(step),'actual_polynomial_margin':scalar(margin),'actual_linear_gain':scalar(gain),'accepted':accepted})
                emit('polynomial_trial_returned',case=name,trial=k,result=trials[-1])
                if accepted:break
            assert trials[-1]['accepted'];row['fixed_polynomial_backtracking']=trials
            row['unmodified_tangent_rejects_every_positive_step_proved_by']='C(alpha,0)=-alpha^2'
        rows.append(row)
        emit('case_completed',case=name,result=row)
    p=problem([1],[1],[-1],[1],[1],0)
    invalid=[Problem((True,),p.constraint_gradient,p.lower,p.upper,p.metric,p.slack),
             Problem((1.0,),p.constraint_gradient,p.lower,p.upper,p.metric,p.slack),
             Problem(p.gradient,p.constraint_gradient,p.lower,p.upper,(Q(0),),p.slack),
             Problem(p.gradient,p.constraint_gradient,(Q(1),),p.upper,p.metric,p.slack),
             Problem(p.gradient,p.constraint_gradient,p.lower,p.upper,p.metric,Q(-1)),
             Problem(p.gradient,(),p.lower,p.upper,p.metric,p.slack),
             Problem((Q(1<<2049),),p.constraint_gradient,p.lower,p.upper,p.metric,p.slack)]
    errors=[]
    for index,wrong in enumerate(invalid):
        emit('before_invalid_solve',index=index,inputs=asdict(wrong))
        try:solve(wrong)
        except (ValueError,ArithmeticLimit) as error:
            errors.append(type(error).__name__);emit('invalid_refused',index=index,error_type=type(error).__name__,message=str(error))
        else:
            emit('invalid_accepted_before_assertion',index=index)
            raise AssertionError('Invalid problem was accepted')
    result={'schema':'hepta.exact-feasible-direction.first-qualification.v1','status':'passed','cases':rows,
            'valid_case_count':len(rows),'invalid_precomputation_count':len(errors),'invalid_errors':errors,
            'exact_solver_invocations_for_valid_cases':logical_solves,'source_model_calls':0,
            'total_solver_invocations_including_invalid':logical_solves+len(invalid),
            'exact_multiplier_evaluations':2*sum(len(row['evaluated_multipliers']) for row in rows),
            'wall_seconds':time.perf_counter()-start,'scope':'Exact finite rational directions and fixed polynomial counterexample only; no F64 model updates or training.'}
    (out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    emit('qualification_completed',valid_cases=len(rows),invalid_cases=len(errors),model_calls=0)
    journal.close()
    print(json.dumps({'status':'passed','cases':len(rows),'invalid':len(errors),'model_calls':0,'wall_seconds':result['wall_seconds']}))
if __name__=='__main__':main()
