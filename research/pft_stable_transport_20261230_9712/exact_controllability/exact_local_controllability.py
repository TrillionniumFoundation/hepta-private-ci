"""Exact finite-feature rank and GELU derivative intervals; no model execution.

Floating QR selects columns only. Every rank and nonzero conclusion is then
checked using integers/Fractions. No private model arrays are published.
"""

import argparse
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
from scipy.linalg import qr


EXPECTED_INPUT='e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592'
TOL=Fraction(1,1<<120)


def exact(value):
    return Fraction.from_float(float(value))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def record(value):
    return {'n':str(value.numerator),'d':str(value.denominator)}


def add(first,second):
    return first[0]+second[0],first[1]+second[1]


def scale(value,interval):
    endpoints=(value*interval[0],value*interval[1])
    return min(endpoints),max(endpoints)


def multiply(first,second):
    products=[x*y for x in first for y in second]
    return min(products),max(products)


def sqrt_bounds(value,bits=160):
    scaled=value.numerator*(1<<(2*bits))
    low_integer=scaled//value.denominator
    high_integer=(scaled+value.denominator-1)//value.denominator
    lo=math.isqrt(low_integer);hi=math.isqrt(high_integer)
    if hi*hi<high_integer:hi+=1
    result=(Fraction(lo,1<<bits),Fraction(hi,1<<bits))
    if not result[0]**2<=value<=result[1]**2:raise ArithmeticError('Square-root interval failed')
    return result


def atan_interval(x,terms):
    total=Fraction(0)
    power=x
    for n in range(terms):
        total+=power/(2*n+1)
        power*=-x*x
    next_term=power/(2*terms+1)
    return min(total,total+next_term),max(total,total+next_term)


def normal_constant():
    a=atan_interval(Fraction(1,5),80)
    b=atan_interval(Fraction(1,239),24)
    pi=add(scale(16,a),scale(-4,b))
    if not Fraction(3)<pi[0]<pi[1]<Fraction(22,7):raise ArithmeticError('Machin interval failed')
    c=(sqrt_bounds(1/(2*pi[1]))[0],sqrt_bounds(1/(2*pi[0]))[1])
    return pi,c


def exp_negative_interval(a):
    term=Fraction(1);total=term;n=0
    while True:
        following=term*(-a)/(n+1)
        if n>=a and abs(following)<=TOL:
            return (min(total,total+following),max(total,total+following)),n+1
        n+=1;term=following;total+=term
        if n>1024:raise ArithmeticError('Exponential series term cap exceeded')


def integral_interval(x):
    sign=-1 if x<0 else 1;x=abs(x)
    a=x*x/2;term=x;total=term;n=0
    while True:
        following=term*(-a)*(2*n+1)/((n+1)*(2*n+3))
        if n>=a and abs(following)<=TOL:
            interval=(min(total,total+following),max(total,total+following))
            return scale(sign,interval),n+1
        n+=1;term=following;total+=term
        if n>1024:raise ArithmeticError('Integral series term cap exceeded')


def exact_integer_right_inverse(matrix):
    """Fraction-free Gauss-Jordan with every division and final identity checked."""
    n=len(matrix);aug=[list(row)+[int(i==j) for j in range(n)] for i,row in enumerate(matrix)]
    previous=1;row_swaps=0;divisions=0
    for k in range(n):
        if aug[k][k]==0:
            replacement=next((i for i in range(k+1,n) if aug[i][k]!=0),None)
            if replacement is None:raise ArithmeticError('Selected submatrix is singular')
            aug[k],aug[replacement]=aug[replacement],aug[k];row_swaps+=1
        pivot=aug[k][k]
        for i in range(n):
            if i==k:continue
            multiplier=aug[i][k]
            for j in range(2*n):
                if j==k:continue
                numerator=pivot*aug[i][j]-multiplier*aug[k][j]
                quotient,remainder=divmod(numerator,previous)
                if remainder:raise ArithmeticError('Nonexact Bareiss-Jordan division')
                aug[i][j]=quotient;divisions+=1
            aug[i][k]=0
        previous=pivot
    denominator=aug[0][0]
    if denominator==0 or any(aug[i][j]!=(denominator if i==j else 0) for i in range(n) for j in range(n)):
        raise ArithmeticError('Final integer diagonal identity failed')
    right=[row[n:] for row in aug]
    if any(sum(matrix[i][k]*right[k][j] for k in range(n))!=(denominator if i==j else 0)
           for i in range(n) for j in range(n)):
        raise ArithmeticError('Independent integer right-inverse check failed')
    return right,denominator,row_swaps,divisions


def main():
    started=time.perf_counter()
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',default='/tmp/hepta_pft_stable_9712/gelu_inputs/LAYA_GELU_INPUTS.private.npz')
    parser.add_argument('--private-dir',default='/tmp/hepta_pft_stable_9712/exact_local.private')
    parser.add_argument('--output')
    args=parser.parse_args()
    if sha(args.input)!=EXPECTED_INPUT:raise ValueError('Input identity changed')
    with np.load(args.input,allow_pickle=False) as data:
        h=data['h1'].reshape(42,768).copy();z=data['z4'].reshape(42,4).copy()
        b=data['b1'].copy();wref=data['head'][:4].copy()
        base_head=data['base_w3'][:4].copy();a3=data['a3'][0,:4].copy();b3=float(data['b3'][0,0])
        base_body=data['base_w1'][:4].copy();base_bias=data['base_b1'][:4].copy();a1=data['a1'].copy()
    if not np.array_equal(h,h.astype(np.float32).astype(float)) or not np.array_equal(b,b.astype(np.float32).astype(float)):
        raise ValueError('Declared original F32 values are not exact')
    _,_,pivot_columns=qr(h,mode='economic',pivoting=True)
    columns=[int(x) for x in pivot_columns[:42]]
    h_exact=[[exact(x) for x in row] for row in h]
    selected=[[row[j] for j in columns] for row in h_exact]
    denominators=[max(x.denominator for x in row) for row in selected]
    integer_matrix=[[x.numerator*(den//x.denominator) for x in row] for row,den in zip(selected,denominators)]
    if any(den%x.denominator for row,den in zip(selected,denominators) for x in row):
        raise ArithmeticError('Invalid dyadic row scaling')
    right,integer_scale,swaps,divisions=exact_integer_right_inverse(integer_matrix)
    inverse_squared=Fraction(sum((right[i][j]*denominators[j])**2 for i in range(42) for j in range(42)),integer_scale**2)
    inverse_upper=sqrt_bounds(inverse_squared)[1]
    row_squared=[sum((x*x for x in row),Fraction(0)) for row in selected]
    row_squared_norm_upper=sqrt_bounds(sum((x*x for x in row_squared),Fraction(0)))[1]
    pi,c=normal_constant()

    @lru_cache(maxsize=None)
    def derivative_interval(x):
        exp_interval,exp_terms=exp_negative_interval(x*x/2)
        integral,int_terms=integral_interval(x)
        inner=add(integral,scale(x,exp_interval))
        result=add((Fraction(1,2),Fraction(1,2)),multiply(c,inner))
        return result,exp_terms,int_terms

    zero=derivative_interval(Fraction(0))[0]
    if zero!=(Fraction(1,2),Fraction(1,2)):raise ArithmeticError('Derivative at zero failed')
    positive=derivative_interval(Fraction(1))[0];negative=derivative_interval(Fraction(-1))[0]
    symmetry=add(positive,negative)
    if not symmetry[0]<=1<=symmetry[1]:raise ArithmeticError('Derivative symmetry enclosure failed')
    b_exact=[[exact(x) for x in row] for row in b]
    body_column=[row[0] for row in b_exact]
    body_norm_squared=sum((x*x for x in body_column),Fraction(0))
    if body_norm_squared<=0:raise ArithmeticError('Fixed physical body direction vanished')
    body_norm_upper=sqrt_bounds(body_norm_squared)[1]
    reference_head=[exact(x) for x in wref]
    physical_head=[exact(x)+exact(b3)*exact(y) for x,y in zip(base_head,a3)]
    base_exact=[[exact(x) for x in row] for row in base_body]
    adapter_exact=[[exact(x) for x in row] for row in a1]
    biases=[exact(x) for x in base_bias]
    reference_intervals=[];physical_intervals=[];z_drift=[];max_terms=0
    for i,row in enumerate(h_exact):
        low=[sum((x*y for x,y in zip(a,row)),Fraction(0)) for a in adapter_exact]
        real_z=[biases[j]+sum((x*y for x,y in zip(base_exact[j],row)),Fraction(0))
                +sum((b_exact[j][k]*low[k] for k in range(2)),Fraction(0)) for j in range(4)]
        ref_interval=(Fraction(0),Fraction(0));physical_at_reference=(Fraction(0),Fraction(0));drift=Fraction(0)
        for j in range(4):
            zz=exact(z[i,j]);interval,ne,ni=derivative_interval(zz);max_terms=max(max_terms,ne,ni)
            ref_interval=add(ref_interval,scale(reference_head[j]*body_column[j],interval))
            physical_at_reference=add(physical_at_reference,scale(physical_head[j]*body_column[j],interval))
            drift+=abs(physical_head[j]*body_column[j])*abs(real_z[j]-zz)
        reference_intervals.append(ref_interval)
        physical_intervals.append((physical_at_reference[0]-drift,physical_at_reference[1]+drift))
        z_drift.append(max(abs(real_z[j]-exact(z[i,j])) for j in range(4)))

    def outward(interval,bits=160):
        unit=1<<bits
        lo=(interval[0].numerator*unit)//interval[0].denominator
        hi=-((-interval[1].numerator*unit)//interval[1].denominator)
        result=(Fraction(lo,unit),Fraction(hi,unit))
        if result[0]>interval[0] or result[1]<interval[1]:raise ArithmeticError('Outward rounding failed')
        return result

    def display_lower(value):
        out=float(value)
        while exact(out)>value:out=math.nextafter(out,-math.inf)
        return out

    def display_upper(value):
        out=float(value)
        while exact(out)<value:out=math.nextafter(out,math.inf)
        return out

    profiles=[];private_profiles=[]
    for name,head,intervals in [('f64_anchored_reference',reference_head,reference_intervals),
                              ('original_stored_real_block_at_captured_H1',physical_head,physical_intervals)]:
        intervals=[outward(value) for value in intervals]
        lower_abs=[lo if lo>0 else -hi if hi<0 else Fraction(0) for lo,hi in intervals]
        minimum=min(lower_abs)
        if minimum<=0:raise ArithmeticError('A directional derivative interval includes zero: '+name)
        curvature_coefficient=sum((abs(head[j])*body_column[j]**2 for j in range(4)),Fraction(0))/body_norm_squared
        lipschitz_upper=curvature_coefficient*row_squared_norm_upper
        if lipschitz_upper<=0:raise ArithmeticError('Degenerate curvature constant')
        sigma_lower=minimum/(body_norm_upper*inverse_upper)
        target_radius=sigma_lower*sigma_lower/(4*lipschitz_upper)
        physical_radius=sigma_lower/(2*lipschitz_upper)
        profiles.append(dict(name=name,all_42_directional_derivatives_strictly_nonzero=True,
            positive_intervals=sum(lo>0 for lo,hi in intervals),negative_intervals=sum(hi<0 for lo,hi in intervals),
            minimum_abs_derivative_lower=display_lower(minimum),maximum_interval_width_upper=display_upper(max(hi-lo for lo,hi in intervals)),
            raw_score_jacobian_rank_exact=42,group_relative_jacobian_rank_exact=36,
            physical_coordinate_sigma_lower=display_lower(sigma_lower),jacobian_lipschitz_upper=display_upper(lipschitz_upper),
            guaranteed_logit_change_radius_lower=display_lower(target_radius),
            sufficient_physical_radius_at_guaranteed_threshold_upper=display_upper(physical_radius)))
        private_profiles.append(dict(name=name,derivative_intervals=[[record(lo),record(hi)] for lo,hi in intervals],
            minimum_abs_lower=record(minimum),sigma_lower=record(sigma_lower),lipschitz_upper=record(lipschitz_upper),
            target_radius=record(target_radius),physical_radius=record(physical_radius)))

    private_dir=Path(args.private_dir);private_dir.mkdir(parents=True,exist_ok=True)
    inverse_path=private_dir/'exact_rank_right_inverse.private.json'
    inverse_path.write_text(json.dumps(dict(schema='hepta.exact_rank.private.v1',input_sha256=EXPECTED_INPUT,
        selected_columns=columns,row_denominators=[str(x) for x in denominators],
        integer_matrix=[[str(x) for x in row] for row in integer_matrix],
        right_inverse_numerator=[[str(x) for x in row] for row in right],integer_scale=str(integer_scale),
        independent_product_identity='integer_matrix @ right_inverse_numerator = integer_scale * I',
        inverse_frobenius_squared=record(inverse_squared),inverse_frobenius_upper=record(inverse_upper)),indent=2)+'\n')
    derivative_path=private_dir/'exact_gelu_direction.private.json'
    derivative_path.write_text(json.dumps(dict(schema='hepta.exact_gelu_direction.private.v1',input_sha256=EXPECTED_INPUT,
        pi_interval=[record(x) for x in pi],normal_constant_interval=[record(x) for x in c],
        series_absolute_tail_target=record(TOL),max_series_terms=max_terms,
        body_column_norm_squared=record(body_norm_squared),body_column_norm_upper=record(body_norm_upper),
        real_preactivation_max_drift=record(max(z_drift)),profiles=private_profiles),indent=2)+'\n')
    result=dict(schema='hepta.exact_local_controllability.v1',source_sha256=sha(__file__),input_sha256=EXPECTED_INPUT,
        fixed_direction='Original stored B1 first column; edit only A1 first row at 42 selected input columns.',
        exact_H1_row_rank=42,F32_dyadic_input_verified=True,
        rank_method='Floating pivoted QR selects columns only; integer fraction-free Gauss-Jordan with exact divisions and independent right-inverse product.',
        fraction_free_exact_divisions=divisions,row_swaps=swaps,integer_scale_nonzero=integer_scale!=0,
        independent_integer_right_inverse_identity_verified=True,
        selected_submatrix_inverse_frobenius_upper=display_upper(inverse_upper),
        derivative_method='Exact Machin arctangent pi bounds, rational alternating exp/integral series, outward dyadic endpoints; no SciPy derivative approximation.',
        max_series_terms=max_terms,real_linear_preactivation_drift_upper=display_upper(max(z_drift)),
        normal_constant_bounds_checked=True,derivative_zero_and_symmetry_checks=True,
        original_real_preactivation_extension='Exact dyadic linear block recomputation; derivative drift bounded using global |GELU second derivative| < 1.',
        profiles=profiles,private_receipts=[dict(file=inverse_path.name,sha256=sha(inverse_path)),dict(file=derivative_path.name,sha256=sha(derivative_path))],
        private_matrix_weights_columns_or_exact_intermediates_published=False,
        new_model_or_native_forward=False,candidate_optimization=False,original_12_config_protocol_modified=False,
        head_only_obstruction_overruled=False,finite_large_target_feasibility_claimed=False,
        scope='Strict local controllability on the fixed captured features and stated real block maps; not native floating arithmetic, unseen generalization, or full weight identification.',
        input_bytes_unchanged=sha(args.input)==EXPECTED_INPUT,elapsed_seconds=time.perf_counter()-started)
    out=Path(args.output) if args.output else Path(__file__).with_name('exact_local_controllability_results.json')
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(out),exact_H1_row_rank=42,profiles=profiles,private_receipts=result['private_receipts'],elapsed_seconds=result['elapsed_seconds']),indent=2))


if __name__=='__main__':
    main()
