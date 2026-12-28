"""Independent exact audit of one saved dual point; no solver or model call."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,os,resource,struct,time

ROOT=Path(__file__).resolve().parent
ACTUAL=Path('/tmp/wsp601614-belief49-protected2271-qp-continuation-local-20261220-v1/wsp601614-belief49-protected2271-qp-20261220-v1/scientific')
OUT=ROOT/'ROOT_EXACT_SAVED_DUAL_REVIEW.json'

def fraction(x):
    if isinstance(x,dict):return F(int(x['numerator']),int(x['denominator']))
    return F(int(x[0]),int(x[1]))

def encode(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximate':float(x)}

def main():
    assert not OUT.exists()
    resource.setrlimit(resource.RLIMIT_CPU,(10,11))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS,0,15)
    cpu=time.process_time();wall=time.monotonic();pins=[]
    def read(path):
        raw=path.read_bytes()
        pins.append({'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
        return raw
    protocol=json.loads(read(ROOT/'inputs16/PROTOCOL_FROZEN.json'))
    def original(role):
        pin=protocol['files'][role];raw=read(ROOT/'inputs16'/pin['name'])
        assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
        return raw
    hraw=original('H2288');rows=[json.loads(x) for x in original('INNER_ROWS').splitlines()]
    report=json.loads(read(ACTUAL/'EXACT_RAW_QP_AND_DUAL_REVIEW.json'))
    qp=json.loads(read(ACTUAL/'QP_RESULT.json'));raw=read(ACTUAL/'SOLVER_MULTIPLIERS.f64le')
    assert len(raw)==37120 and hashlib.sha256(raw).hexdigest()==qp['raw_multipliers']['sha256']
    saved=tuple(F.from_float(x[0]) for x in struct.iter_unpack('<d',raw))
    lam=tuple(max(F(0),x) for x in saved)
    assert len(lam)==4640 and len(rows)==2271
    geom=json.loads(read(ACTUAL/'RESTORED_GEOMETRY.json'))
    retained=protocol['continuation']['objects']['GEOMETRY']
    assert hashlib.sha256((ACTUAL/'RESTORED_GEOMETRY.json').read_bytes()).hexdigest()==retained['sha256']
    d0=tuple(fraction(x) for x in geom['delta_center_difference'])
    at=[F(0) for _ in range(49)];lb=F(0)
    for i,row in enumerate(rows):
        assert time.process_time()-cpu<8 and time.monotonic()-wall<20
        h=tuple(F.from_float(x) for x in struct.unpack_from('<48d',hraw,384*row['s']))+(F(1),)
        lower=F(int(row['L80']),1<<80);upper=F(int(row['U80']),1<<80)
        z0=fraction(row['z0']);reserve=fraction(row['RN32_reserve'])
        lo,hi=lam[2*i:2*i+2];alpha=hi-lo
        for j,value in enumerate(h):at[j]+=alpha*value
        lb+=lo*(z0-lower-reserve)+hi*(upper-reserve-z0)
    for j in range(49):
        plus,minus=lam[4542+2*j:4542+2*j+2]
        at[j]+=plus-minus;lb+=(plus+minus)/2
    dual=-lb-sum((a*d for a,d in zip(at,d0)),F(0))-sum((a*a for a in at),F(0))/2
    assert tuple(at)==tuple(fraction(x) for x in report['exact_A_transpose_lambda'])
    assert lb==fraction(report['exact_lambda_dot_rhs'])
    assert dual==fraction(report['exact_dual_objective_lower_bound'])
    available=fraction(geom['available_B49_radius_squared'])
    assert (2*dual>available)==report['fixed_reserved_inner_continuous_R4_domain_excluded_by_exact_dual']
    result={'schema':'hepta.root.saved4640-dual-independent-review.v1','passed':True,'inputs':pins,
      'constraint_rows':4640,'states':2271,'original_negative_multiplier_count':sum(x<0 for x in saved),
      'same_exact_At_lambda49':True,'same_exact_lambda_dot_b':True,'same_exact_dual':True,
      'dual':encode(dual),'available_B49_radius_squared':encode(available),
      'strict_inner_domain_exclusion_gap':encode(2*dual-available),
      'scope':'original reserved inner domain and MU only; not all ideal/actual-FP B49 candidates',
      'solver_calls':0,'candidate_or_model_calls':0,'new_bound_or_gradient_calls':0,
      'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,
      'own_maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'automatic_retry':False}
    with OUT.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='inputs'},sort_keys=True))

if __name__=='__main__':main()
