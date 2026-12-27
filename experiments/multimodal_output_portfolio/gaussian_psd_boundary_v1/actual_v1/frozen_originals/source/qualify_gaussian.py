"""One fixed eight-case pure qualification; all requests/returns retained."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,os,sys,time,traceback
import cases
from exact_gaussian import Jet

def project(v):
    if type(v) is F:return {'numerator':str(v.numerator),'denominator':str(v.denominator)}
    if type(v) is Jet:return {'exact_polynomial_coefficients':project(v.coefficients)}
    if type(v) is tuple:return {'tuple':[project(x) for x in v]}
    if type(v) is list:return [project(x) for x in v]
    if type(v) is dict:
        if any(type(k) is not str for k in v):return {'dict_items':[[project(k),project(x)] for k,x in v.items()]}
        return {k:project(x) for k,x in v.items()}
    if v is None or type(v) in (str,bool,int,float):return v
    raise TypeError('Undeclared fixture value '+type(v).__name__)

def write(path,value):
    data=(json.dumps(project(value),ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    return {'name':path.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def main():
    if len(sys.argv)!=3:raise ValueError('Output and fixed input manifest required')
    output=Path(sys.argv[1]);inputs=Path(sys.argv[2]);spec=json.loads(inputs.read_bytes())
    if spec['case_ids']!=[f.__name__ for f in cases.CASES] or spec['new_model_calls']!=0:
        raise ValueError('Frozen fixture table')
    output.mkdir(exist_ok=False);completed=[];failure=None;started=time.monotonic();attempted=0
    for case in cases.CASES:
        attempted+=1
        write(output/(case.__name__+'.REQUEST.json'),{'case':case.__name__,'fixed_input_sha256':hashlib.sha256(inputs.read_bytes()).hexdigest()})
        start_index=len(cases.CHECKS)
        try:
            value=case()
            returned=write(output/(case.__name__+'.RETURN.json'),value)
            checks=write(output/(case.__name__+'.CHECKS.json'),cases.CHECKS[start_index:])
            completed.append({'case':case.__name__,'return':returned,'checks':checks,'passed':True})
        except BaseException as exc:
            failure={'case':case.__name__,'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
            write(output/'FAILED_PREFIX.json',{'failure':failure,'checks':cases.CHECKS,'completed':completed})
            break
    checks=write(output/'ALL_CHECKS.original.json',cases.CHECKS)
    result={'schema':'ndu.gaussian-psd.pure-qualification.v1','passed':failure is None,'attempted':attempted,
            'completed':completed,'failed':failure,'predicate_count':len(cases.CHECKS),'checks':checks,
            'case_count_not_predicate_count':8,'elapsed_seconds':time.monotonic()-started,
            'qualifier_runs':1,'prior_qualification_runs':0,
            'model_encoder_new_target_native_cloud_solver_calls':0,
            'random_draws_and_fixed_point_finite_differences':0,
            'scope':'Eight exact algebra/inequality fixtures, not all-function or full-Gaussian numerical integration qualification'}
    write(output/'RESULT.json',result)
    print(json.dumps({'passed':result['passed'],'cases':len(completed),'predicates':len(cases.CHECKS),
                      'elapsed_seconds':result['elapsed_seconds']},sort_keys=True),flush=True)
    return 0 if result['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
