"""Independent exact-rational moments and 100-digit Decimal root comparisons."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import time
import traceback

PROFILES = [
    [.5,.4,.15,.3,2.,.55], [.25,.8,.1,.3,2.,1.4],
    [1.,.35,.1,.4,2.,.54], [2.,.15,.05,.25,2.,.22],
    [.5,.4,.15,.5,2.,.55], [.5,.4,.15,.3,.5,.17],
    [1.,.8,.1,.25,4.,2.84], [.1,.5,.2,1000.,1e-4,4.5e-5],
]

def write(path, value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")

def decimal_fraction(value):
    return Decimal(value.numerator)/Decimal(value.denominator)

def cases():
    rng=random.Random(2983); result=[]
    for profile in PROFILES:
        bound=profile[4]
        laws=[([1],[0.]),([1],[-bound]),([1,1],[0.,-bound]),
              ([999999999,1],[0.,-bound]),([0,7,0],[0.,-bound/3,-bound]),
              ([1,2,3],[-bound/2,math.nextafter(-bound/2,0.),math.nextafter(-bound/2,-math.inf)]),
              ([rng.randrange(1,33) for _ in range(17)],[-bound*rng.random() for _ in range(17)]),
              ([rng.randrange(1,4) for _ in range(1024)],[-bound*rng.random() for _ in range(1024)])]
        for law_index,(counts,values) in enumerate(laws):
            reward=-profile[5]*(law_index/7)
            fixed=[0.,-bound,-bound/2,-.001*bound][law_index%4]
            result.append(dict(id=len(result),profile=profile,counts=counts,values=values,
                               reward=reward,fixed_point=fixed,law_index=law_index))
    return result

def references(case):
    counts=case['counts']; total=sum(counts)
    y=list(map(Fraction.from_float,case['values']))
    mean=sum((n*v for n,v in zip(counts,y)),Fraction(0))/total
    variance=sum((n*(v-mean)**2 for n,v in zip(counts,y)),Fraction(0))/total
    delta,rho,lam,beta,bound,_=map(Decimal.from_float,case['profile'])
    reward=Decimal.from_float(case['reward'])
    m,v=map(decimal_fraction,(mean,variance))
    rhs=m+delta*reward-beta*v/((1+v/delta).sqrt()+1)
    def left(point):
        log_cosh=((point.exp()+(-point).exp())/2).ln()
        return (1+delta*rho)*point+delta*lam*log_cosh
    lo,hi=-bound,Decimal(0)
    if left(lo)>rhs or left(hi)<rhs:
        raise ValueError('independent real root bracket failed')
    if rhs==0:
        return mean,variance,rhs,left,Decimal(0),Decimal(0)
    for _ in range(280):
        mid=(lo+hi)/2
        if left(mid)<rhs:lo=mid
        else:hi=mid
    return mean,variance,rhs,left,(lo+hi)/2,hi-lo

def bounded_exact(interval,exact):
    return Fraction.from_float(interval[0])<=exact<=Fraction.from_float(interval[1])

def check(case, fields, exact, mode):
    if len(fields)!=18 or int(fields[0])!=2*case['id']+int(mode=='fixed'):
        raise ValueError('Rust output row identity/shape mismatch')
    value,error,lo,hi,contraction=map(float,fields[1:6]);operations=int(fields[6])
    pairs={name:list(map(float,fields[start:start+2])) for name,start in
           (('mean',7),('variance',9),('rhs',11),('lhs',13),('residual',15))}
    solver_operations=int(fields[17]);mean,variance,rhs,left,root,width=exact
    numbers=[value,error,lo,hi,contraction,*[v for p in pairs.values() for v in p]]
    if not all(map(math.isfinite,numbers)) or not all(p[0]<=p[1] for p in pairs.values()):
        raise ValueError('nonfinite or inverted Rust output')
    dpoint=Decimal.from_float(value);lhs=left(dpoint);residual=lhs-rhs
    pad=Decimal(0) if rhs==0 and dpoint==0 else Decimal('1e-70')
    gates=dict(exact_mean=bounded_exact(pairs['mean'],mean),exact_variance=bounded_exact(pairs['variance'],variance))
    for name,target in (('rhs',rhs),('lhs',lhs),('residual',residual)):
        lower,upper=map(Decimal.from_float,pairs[name])
        gates[name]=lower-pad<=target<=upper+pad
    delta,rho,lam,*_=map(Decimal.from_float,case['profile'])
    gates.update(root_interval=Decimal.from_float(lo)-pad<=root<=Decimal.from_float(hi)+pad,
        complete_error=abs(root-dpoint)<=Decimal.from_float(error)+pad,
        contraction_upper=Decimal.from_float(contraction)>=1/(1+delta*(rho-lam)),
        informative_solved_error=mode!='solve' or error<=1e-9,
        fixed_point_identity=mode!='fixed' or value==case['fixed_point'],
        separate_work_counts=operations>0 and (solver_operations>0 if mode=='solve' else solver_operations==0))
    return dict(case_id=case['id'],mode=mode,passed=all(gates.values()),gates=gates,
        point_f64=value,absolute_error_bound_f64=error,root_interval_f64=[lo,hi],
        intervals_f64=pairs,contraction_upper_f64=contraction,enclosure_operations=operations,
        point_solver_operations=solver_operations,reference_root=str(root),reference_bisection_width=str(width),
        reference_lhs=str(lhs),reference_rhs=str(rhs),observed_root_error_decimal=str(abs(root-dpoint)),
        decimal_comparison_padding=str(pad),decimal_precision=100)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--probe',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();report=dict(schema='hepta.moment-ndu-enclosure-qualification.v1',
        completed=False,all_passed=False,training_steps=0,records=[],expected_cases=64,expected_rows=128)
    try:
        inputs=cases();write(args.output/'INPUTS.json',inputs);lines=[]
        for case in inputs:
            for mode in ('solve','fixed'):
                fields=[str(2*case['id']+int(mode=='fixed')),*map(repr,case['profile']),repr(case['reward']),
                        'solve' if mode=='solve' else repr(case['fixed_point'])]
                for n,value in zip(case['counts'],case['values']):fields.extend((str(n),repr(value)))
                lines.append(' '.join(fields))
        payload='\n'.join(lines)+'\n';(args.output/'RUST_INPUT.txt').write_text(payload)
        report['probe_sha256']=hashlib.sha256(args.probe.read_bytes()).hexdigest()
        report['qualifier_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        try:
            run=subprocess.run([str(args.probe)],input=payload.encode(),capture_output=True,timeout=15)
        except subprocess.TimeoutExpired as error:
            (args.output/'RUST_OUTPUT.tsv').write_bytes(error.stdout or b'')
            (args.output/'RUST_STDERR.txt').write_bytes(error.stderr or b'')
            raise
        (args.output/'RUST_OUTPUT.tsv').write_bytes(run.stdout);(args.output/'RUST_STDERR.txt').write_bytes(run.stderr)
        report['probe_returncode']=run.returncode;rows=run.stdout.decode().splitlines()
        if run.returncode!=0 or len(rows)!=128:raise ValueError('Rust probe failed or incomplete row set')
        with localcontext() as context:
            context.prec=100
            for case in inputs:
                exact=references(case)
                for mode in ('solve','fixed'):
                    index=2*case['id']+int(mode=='fixed')
                    report['records'].append(check(case,rows[index].split(),exact,mode))
                    write(args.output/'PARTIAL.json',report)
        solved=[r for r in report['records'] if r['mode']=='solve']
        report.update(completed=True,all_passed=len(report['records'])==128 and all(r['passed'] for r in report['records']),
            solved_max_error_bound_f64=max(r['absolute_error_bound_f64'] for r in solved),
            exact_rational_moment_checks=256,decimal_roots=64,decimal_precision=100,
            source_scope='New enclosure guards and real-equation bounds only; model/discretization/statistical errors additional')
    except Exception:
        report['failure']=traceback.format_exc()
    finally:
        report['elapsed_seconds']=time.perf_counter()-started
        write(args.output/'QUALIFICATION.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='records'}),flush=True)
    raise SystemExit(0 if report['all_passed'] else 1)

if __name__=='__main__':main()
