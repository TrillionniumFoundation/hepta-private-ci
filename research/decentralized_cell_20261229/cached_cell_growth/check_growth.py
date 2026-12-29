"""Exact independent oracles plus a fixed, explicitly limited CPU microbenchmark."""
from pathlib import Path
import hashlib
import json
import os
import platform
import statistics
import time
import numpy as np
import scipy
import sympy as sp
from growth import factor_and_fit, extend

ROOT = Path(__file__).resolve().parent


def encoded(matrix):
    return [[str(x) for x in row] for row in matrix.tolist()]


def floating(matrix):
    return np.asarray(matrix.tolist(),dtype=np.float64)


def squared(matrix):
    return sp.trace(matrix.T*matrix)


def exact_case(name,h,f,y,lam,r,q,w0):
    a,b,d = h.T*h+lam*r,h.T*f,f.T*f+lam*q
    c,e = h.T*y+lam*r*w0,f.T*y
    old = a.inv()*c
    correction = a.inv()*b
    s,t = d-b.T*correction,e-b.T*old
    v = s.inv()*t
    w = old-correction*v
    joint = a.row_join(b).col_join(b.T.row_join(d))
    cross = c.col_join(e)
    independent = joint.inv()*cross
    assert w.col_join(v)==independent
    old_objective = squared(h*old-y)+lam*sp.trace((old-w0).T*r*(old-w0))
    objective = (squared(h*w+f*v-y)+lam*sp.trace((w-w0).T*r*(w-w0))
                 +lam*sp.trace(v.T*q*v))
    gain = sp.trace(t.T*s.inv()*t)
    assert sp.simplify(old_objective-objective-gain)==0 and gain>=0
    assert joint*independent==cross and s.is_positive_definite
    fit= factor_and_fit(floating(a),floating(c))
    incremental,diagnostic = extend(fit,floating(b),floating(d),floating(e))
    difference = float(np.max(np.abs(incremental.weight-floating(independent))))
    residual = float(np.linalg.norm(floating(joint)@incremental.weight-floating(cross))
                     /max(1.,np.linalg.norm(floating(cross))))
    assert difference<1e-11 and residual<1e-11
    assert abs(diagnostic['training_objective_gain']-float(gain))<1e-10
    return dict(name=name,passed=True,old_objective=str(old_objective),
        joint_objective=str(objective),exact_gain=str(gain),exact_weight=encoded(independent),
        exact_schur=encoded(s),maximum_coefficient_error=difference,
        relative_normal_equation_residual=residual)


def exact_checks():
    records=[]
    h=sp.Matrix(7,3,lambda i,j:sp.Rational(((i+2)*(j+3)+i*j)%11-5,j+2))
    f=sp.Matrix(7,2,lambda i,j:sp.Rational(((i+1)**2+(j+1)*(i-2))%7-3,3))
    y=sp.Matrix(7,2,lambda i,j:sp.Rational((3*i+2*j)%9-4,3))
    r=sp.Matrix([[2,1,0],[1,2,1],[0,1,2]])
    q=sp.Matrix([[2,1],[1,2]])
    w0=sp.Matrix([[sp.Rational(1,3),0],[0,sp.Rational(-1,5)],[sp.Rational(2,7),1]])
    lam=sp.Rational(2,7)
    records.append(exact_case('nonorthogonal-multioutput-with-prior',h,f,y,lam,r,q,w0))
    records.append(exact_case('duplicate-columns',h,h[:,0].row_join(h[:,0]),y,lam,r,sp.eye(2),w0))
    records.append(exact_case('zero-columns',h,sp.zeros(7,2),y,lam,r,sp.eye(2),w0))
    a,c=h.T*h+lam*r,h.T*y+lam*r*w0
    one,first=extend(factor_and_fit(floating(a),floating(c)),floating(h.T*f[:,0]),
                     floating(f[:,0].T*f[:,0]+lam*sp.eye(1)),floating(f[:,0].T*y))
    hf=h.row_join(f[:,0])
    two,second=extend(one,floating(hf.T*f[:,1]),floating(f[:,1].T*f[:,1]+lam*sp.eye(1)),
                       floating(f[:,1].T*y))
    joint_h=h.row_join(f)
    joint_r=sp.diag(r,sp.eye(2))
    joint_prior=w0.col_join(sp.zeros(2,2))
    aa,cc=joint_h.T*joint_h+lam*joint_r,joint_h.T*y+lam*joint_r*joint_prior
    independent=aa.inv()*cc
    assert np.max(np.abs(two.weight-floating(independent)))<1e-11
    records.append(dict(name='two-sequential-extensions',passed=True,
        maximum_coefficient_error=float(np.max(np.abs(two.weight-floating(independent)))),
        exact_weight=encoded(independent),first_gain=first['training_objective_gain'],
        second_gain=second['training_objective_gain']))
    yy,hh=sp.Matrix([1,0,0]),sp.Matrix([1,1,0])
    ff1,ff2=sp.Matrix([1,1,0]),sp.Matrix([1,0,1])
    local1=sorted(zip(list(ff1),list(yy)));local2=sorted(zip(list(ff2),list(yy)))
    assert local1==local2
    weights=[]
    for ff in (ff1,ff2):
        xx=hh.row_join(ff);weights.append((xx.T*xx+sp.eye(2)).inv()*xx.T*yy)
    assert weights==[sp.Matrix([sp.Rational(1,5)]*2),sp.Matrix([sp.Rational(1,4)]*2)]
    records.append(dict(name='local-statistics-do-not-identify-cross-block',passed=True,
        local_joint_feature_target_rows=[[str(a),str(b)] for a,b in local1],
        first_cross='2',second_cross='1',joint_weights=[encoded(x) for x in weights]))
    duplicates=[]
    hh,yy=sp.Matrix([1,2]),sp.Matrix([1,3])
    old=sp.Rational(7,6)
    for m in (1,2,3,8):
        xx=sp.Matrix.hstack(*[hh]*m)
        weight=(xx.T*xx+sp.eye(m)).inv()*xx.T*yy
        normalized=(xx.T*xx+m*sp.eye(m)).inv()*xx.T*yy
        total=sum(weight);restored=sum(normalized)
        assert total==sp.Rational(7*m,5*m+1) and restored==old
        duplicates.append(dict(copies=m,per_copy=str(weight[0]),total=str(total),
            normalized_total=str(restored),effective_penalty=str(sp.Rational(1,m)),
            heldout_x1_y0_squared_loss=str(total*total)))
    assert sp.Rational(14,11)**2>old**2
    records.append(dict(name='duplication-changes-regularization',passed=True,cases=duplicates))
    rejected=False
    try:
        factor_and_fit([[1e-308]],[[1e308]])
    except FloatingPointError:
        rejected=True
    assert rejected
    records.append(dict(name='reject-base-solve-overflow',passed=True,
                        gram=[[1e-308]],cross=[[1e308]]))
    return records


def benchmarks():
    rng=np.random.default_rng(294905)
    records=[]
    for n,d,r,k in ((512,64,8,16),(1024,256,8,16)):
        start=time.perf_counter()
        h,f,y=rng.normal(size=(n,d)),rng.normal(size=(n,r)),rng.normal(size=(n,k))
        generate_seconds=time.perf_counter()-start
        start=time.perf_counter();a,c=h.T@h+np.eye(d),h.T@y
        base=factor_and_fit(a,c);base_seconds=time.perf_counter()-start
        start=time.perf_counter();b,dd,e=h.T@f,f.T@f+np.eye(r),f.T@y
        joint=np.block([[a,b],[b.T,dd]]);cross=np.vstack((c,e))
        new_statistics_seconds=time.perf_counter()-start
        raw=[]
        for repeat in range(9):
            row=dict(repeat=repeat,order=['incremental','full'] if repeat%2==0 else ['full','incremental'])
            results={}
            for method in row['order']:
                started=time.perf_counter()
                results[method]=(extend(base,b,dd,e)[0] if method=='incremental'
                                 else factor_and_fit(joint,cross))
                row[method+'_seconds']=time.perf_counter()-started
            incremental,full=results['incremental'],results['full']
            row['maximum_coefficient_difference']=float(np.max(np.abs(incremental.weight-full.weight)))
            row['incremental_relative_residual']=float(np.linalg.norm(joint@incremental.weight-cross)/np.linalg.norm(cross))
            row['full_relative_residual']=float(np.linalg.norm(joint@full.weight-cross)/np.linalg.norm(cross))
            row['incremental_factor_relative_residual']=float(np.linalg.norm(incremental.lower@incremental.lower.T-joint)/np.linalg.norm(joint))
            assert max(row[x] for x in ('maximum_coefficient_difference','incremental_relative_residual',
                       'full_relative_residual','incremental_factor_relative_residual'))<1e-11
            raw.append(row)
        records.append(dict(n=n,d=d,r=r,k=k,lambda_value=1.,generated_data_seconds=generate_seconds,
            old_statistics_and_factor_seconds=base_seconds,new_joint_statistics_seconds=new_statistics_seconds,
            joint_condition=float(np.linalg.cond(joint)),raw_timings=raw,
            median_incremental_seconds=statistics.median(x['incremental_seconds'] for x in raw),
            median_full_seconds=statistics.median(x['full_seconds'] for x in raw),
            excluded_costs=['real encoder forward','network','data rights','heldout usefulness','HIA execution']))
    return records


def main():
    started=time.perf_counter()
    result=dict(schema='hepta.cell-block-growth.v1',completed=False,exact=[],benchmarks=[],
        independent_users=0,bp_calls=0,production_adoption=False,
        environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                         sympy=sp.__version__,OPENBLAS_NUM_THREADS=os.getenv('OPENBLAS_NUM_THREADS'),
                         OMP_NUM_THREADS=os.getenv('OMP_NUM_THREADS')))
    try:
        result['exact']=exact_checks()
        result['benchmarks']=benchmarks()
        result['completed']=True
    except Exception as exc:
        result['failure']=dict(type=type(exc).__name__,message=str(exc))
    try:
        from threadpoolctl import threadpool_info
        result['environment']['threadpools']=threadpool_info()
    except ImportError:
        result['environment']['threadpools']='threadpoolctl unavailable; environment limits only'
    result['elapsed_seconds']=time.perf_counter()-started
    result['source_sha256']={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                             for name in ('growth.py','check_growth.py','PROTOCOL_ZH.md','THEORY_ZH.md')}
    with (ROOT/'RESULTS.json').open('x') as handle:
        json.dump(result,handle,indent=2,allow_nan=False);handle.write('\n')
    print(json.dumps(dict(completed=result['completed'],exact_cases=len(result['exact']),
        benchmark_cases=len(result['benchmarks']),elapsed_seconds=result['elapsed_seconds'],failure=result.get('failure'))))
    return 0 if result['completed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
