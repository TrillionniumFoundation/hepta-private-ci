"""Metadata-only inward-projection error audit; no weight/gradient evaluation."""
from pathlib import Path
from fractions import Fraction
from datetime import datetime,timezone
import hashlib,json,math,sys,time

def q(x):return Fraction(int(x['numerator']),int(x['denominator']))
def f(x):return Fraction.from_float(float(x))
def portable(x):
    if isinstance(x,Fraction):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:portable(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [portable(v) for v in x]
    return x

def main():
    start=time.process_time();wall=time.perf_counter();own=Path(__file__).resolve().parent
    pgd,quant=map(Path,sys.argv[1:]);proto=json.loads((own/'PROTOCOL.json').read_text())
    freeze=json.loads((own/'EXECUTION_FREEZE.json').read_text())
    for row in freeze['files']:assert hashlib.sha256((own/row['path']).read_bytes()).hexdigest()==row['sha256']
    assert hashlib.sha256((quant/'RESULT.json').read_bytes()).hexdigest()==proto['quantized_result_SHA256']
    assert hashlib.sha256((quant/'bounds.py').read_bytes()).hexdigest()==proto['bounds_source_SHA256']
    sys.path.insert(0,str(quant));from bounds import sqrt_interval
    report=json.loads((quant/'RESULT.json').read_text());records=[]
    assert len(report['records'])==6
    for record in report['records']:
        case,domain=record['case'],record['domain'];name=domain+'_NumPy_PGD'
        path=pgd/case/(name+'.json')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==proto['metadata_SHA256'][case][domain]
        meta=json.loads(path.read_text());audit=meta['fit'];R=f(proto['radius'][case]);m=len(meta['rows'])*32
        minimum=q(audit['min_norm2_exact']);maximum=q(audit['max_norm2_exact'])
        assert maximum<=R*R and minimum>=(R*(1-Fraction(1,1<<34)))**2
        assert audit['projection_outside_count']==audit['actual_updates']==1024
        low,_=sqrt_interval(minimum)
        ceil_sqrt=math.isqrt(m)
        if ceil_sqrt*ceil_sqrt<m:ceil_sqrt+=1
        multiply_error=R/Fraction(1<<53)+Fraction(ceil_sqrt,1<<1074)
        declared=R/Fraction(1<<34)+2*multiply_error
        observed=R-low+2*multiply_error
        assert 0<=observed<=declared
        contraction=q(record['distance']['q_upper'])
        assert 0<contraction<1
        records.append({'case':case,'domain':domain,'outside_updates':1024,
            'declared_projection_error_upper':declared,'record_based_projection_error_upper':observed,
            'projection_only_accumulated_component_upper':observed/(1-contraction),
            'projection_only_accumulated_component_approx':float(observed/(1-contraction)),
            'posterior_distance2_upper':q(record['distance']['distance2_upper']),
            'proposal_kernel_errors_included':False})
    result={'schema':'hepta.wsp.inward_projection_error_readonly.v1','at_utc':datetime.now(timezone.utc).isoformat(),
        'records':records,'new_optimizer_updates':0,'new_model_calls':0,'new_vendor_primitive_calls':0,
        'new_weight_array_reads':0,'new_gradient_evaluations':0,'total_F64_trajectory_error_bound_claimed':False,
        'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}
    output=own/'RESULT.json';assert not output.exists();output.write_text(json.dumps(portable(result),indent=2)+'\n')
    print(json.dumps({'records':len(records),'projection_only_accumulated_components':[r['projection_only_accumulated_component_approx'] for r in records],'CPU_seconds':result['CPU_seconds'],'total_error_claimed':False}))

if __name__=='__main__':main()
