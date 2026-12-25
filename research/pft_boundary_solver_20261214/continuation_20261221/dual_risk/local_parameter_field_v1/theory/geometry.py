"""Independent exact support geometry from fixed teacher and protection F32 states."""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import time

import numpy as np

PARENT_SHA = 'cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc'
DEN = 1 << 298
GAMMA = Fraction(130, (1 << 53)-130)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scaled_word(word):
    exponent, mantissa = (word >> 23) & 255, word & ((1 << 23)-1)
    if exponent == 255:
        raise ValueError('finite binary32 required')
    magnitude = mantissa if exponent == 0 else ((1 << 23) | mantissa) << (exponent-1)
    return -magnitude if word >> 31 else magnitude


def scaled_rows(array, shape):
    if array.dtype.kind != 'f' or array.dtype.itemsize != 4 or array.shape != shape:
        raise ValueError('fixed binary32 geometry required')
    a = np.ascontiguousarray(array)
    words = a.view(np.dtype(a.dtype.str.replace('f','u')))
    return [[scaled_word(int(word)) for word in row] for row in words]


def record(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator),
                approximate_F64=float(value))


def distance(left, right):
    return sum((x-y)**2 for x,y in zip(left,right))


def down_float(value):
    result = float(value)
    while Fraction.from_float(result) > value:
        result = math.nextafter(result,-math.inf)
    if not math.isfinite(result) or result <= 0:
        raise ValueError('positive representable radius required')
    assert Fraction.from_float(result) <= value
    return result


def modular_row_rank(rows, prime=65521):
    a = [[value % prime for value in row] for row in rows]
    rank, columns, product, sign = 0, [], 1, 1
    for column in range(len(a[0])):
        pivot = next((i for i in range(rank,len(a)) if a[i][column]), None)
        if pivot is None:
            continue
        if pivot != rank:
            a[rank],a[pivot] = a[pivot],a[rank]
            sign = -sign
        value = a[rank][column]
        product = product*value % prime
        inverse = pow(value,-1,prime)
        for j in range(column,len(a[0])):
            a[rank][j] = a[rank][j]*inverse % prime
        for i in range(rank+1,len(a)):
            factor = a[i][column]
            for j in range(column,len(a[0])):
                a[i][j] = (a[i][j]-factor*a[rank][j]) % prime
        columns.append(column)
        rank += 1
        if rank == len(a):
            break
    return dict(prime=prime, real_rank_lower_bound=rank, full_row_rank_proved=rank==len(a),
        pivot_columns=columns, full_row_minor_determinant_mod_prime=(sign*product)%prime
        if rank==len(a) else None, scale_integer_power=149,
        deficient_modular_rank_is_not_real_rank_upper_bound=True)


def support_report(array, integer_rows, centers, exact_centers, radii):
    rfrac = [Fraction.from_float(float(x)) for x in radii]
    c64 = centers.astype(np.float64)
    h64 = array.astype(np.float64)
    d64 = np.sum((h64[:,None,:]-c64[None,:,:])**2,axis=2,dtype=np.float64)
    summaries, agreement, error_bound = [], True, True
    maximum_relative_error = Fraction(0)
    for i,row in enumerate(integer_rows):
        values = [Fraction(distance(row,c),DEN) for c in exact_centers]
        ratios = [v/r for v,r in zip(values,rfrac)]
        nearest = min(range(len(ratios)),key=ratios.__getitem__)
        active = [j for j,(v,r) in enumerate(zip(values,rfrac)) if v<r]
        assert len(active)<=1
        floating_active = np.flatnonzero(d64[i]<radii).tolist()
        agreement = agreement and active==floating_active
        for j,value in enumerate(values):
            discrepancy = abs(Fraction.from_float(float(d64[i,j]))-value)
            error_bound = error_bound and discrepancy<=GAMMA*value
            if value:
                maximum_relative_error=max(maximum_relative_error,discrepancy/value)
        summaries.append(dict(row=i, active_cells=active, nearest_cell=nearest,
            minimum_distance_to_radius_squared_ratio=record(ratios[nearest]),
            distance_lower_margin_under_F64_gamma130=record(
                min((1-GAMMA)*v-r for v,r in zip(values,rfrac)))))
    return dict(rows=len(array), active_rows=sum(bool(x['active_cells']) for x in summaries),
        exact_and_F64_active_sets_equal=bool(agreement),
        F64_distance_errors_within_gamma130=bool(error_bound),
        maximum_relative_distance_error=record(maximum_relative_error),
        minimum_squared_distance_radius_ratio=min(
            x['minimum_distance_to_radius_squared_ratio']['approximate_F64'] for x in summaries),
        per_row=summaries)


def write_new(path,value):
    with path.open('x') as f:
        json.dump(value,f,indent=2,allow_nan=False)
        f.write('\n')


def main(args):
    args.output.mkdir(parents=True,exist_ok=False)
    start,cpu=time.monotonic(),time.process_time()
    source=Path(__file__).resolve()
    before=dict(source=digest(source),parent=digest(args.parent))
    assert before['parent']==PARENT_SHA
    if args.compare_field is not None:
        before['compared_field']=digest(args.compare_field)
    words=(0,0x80000000,1,0x80000001,0x007fffff,0x00800000,0x3f800000,
           0xbf800000,0x3eaaaaab,0x7f7fffff,0xff7fffff)
    for word in words:
        reference=Fraction.from_float(struct.unpack('<f',struct.pack('<I',word))[0])
        assert Fraction(scaled_word(word),1<<149)==reference
    assert modular_row_rank([[1,0],[0,1]])['full_row_minor_determinant_mod_prime']==1
    assert modular_row_rank([[1,2],[2,4]])['real_rank_lower_bound']==1
    with np.load(args.parent,allow_pickle=False) as archive:
        centers=archive['teacher_hidden'].copy()
        protected=archive['protection_hidden'].copy()
    ec,ep=scaled_rows(centers,(33,128)),scaled_rows(protected,(16,128))
    td=[min(distance(c,x) for j,x in enumerate(ec) if i!=j) for i,c in enumerate(ec)]
    pd=[min(distance(c,x) for x in ep) for c in ec]
    if min(td+pd)<=0:
        raise ValueError('nonseparated construction; no global impossibility claim')
    exact_radius=[min(Fraction(t,9*DEN),Fraction(p,4*DEN)) for t,p in zip(td,pd)]
    radii=np.array([down_float(v) for v in exact_radius],dtype=np.float64)
    c64=centers.astype(np.float64)
    norms=np.sum(c64*c64,axis=1,dtype=np.float64)
    exact_norms=[Fraction(sum(x*x for x in c),DEN) for c in ec]
    if min(exact_norms)<=0:
        raise ValueError('nonzero centers required')
    tdown=np.array([down_float(Fraction(x,DEN)) for x in td])
    pdown=np.array([down_float(Fraction(x,DEN)) for x in pd])
    matching=None
    if args.compare_field is not None:
        spec=importlib.util.spec_from_file_location('fixed_field_geometry',args.compare_field)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        other=module.geometry(centers,protected)
        matching=[left.dtype==right.dtype and left.shape==right.shape and
                  left.tobytes()==right.tobytes() for left,right in
                  zip((norms,radii,tdown,pdown),other)]
        assert len(other)==4 and all(matching)
    with (args.output/'GEOMETRY.npz').open('xb') as stream:
        np.savez_compressed(stream,centers=centers,radii2=radii,norms2=norms,
            teacher_nearest_d2_lower=tdown,protection_nearest_d2_lower=pdown)
    frozen_geometry=digest(args.output/'GEOMETRY.npz')
    cells=[]
    for i,(q,r) in enumerate(zip(exact_norms,exact_radius)):
        stored=Fraction.from_float(float(radii[i]))
        assert 9*stored<=Fraction(td[i],DEN) and 4*stored<=Fraction(pd[i],DEN)
        qerror=Fraction.from_float(float(norms[i]))-q
        cells.append(dict(index=i,nearest_teacher_squared_distance=record(Fraction(td[i],DEN)),
            nearest_protection_squared_distance=record(Fraction(pd[i],DEN)),
            exact_radius_squared_cap=record(r),stored_radius_squared=record(stored),
            radius_rounding_is_downward=True,exact_norm_squared=record(q),
            F64_norm_squared=float(norms[i]),F64_norm_error=record(qerror),
            F64_norm_relative_error=record(qerror/q),
            radius_divided_by_center_norm_approximate=math.sqrt(float(stored/q))))
    panels={'teacher':support_report(centers,ec,centers,ec,radii),
            'protection':support_report(protected,ep,centers,ec,radii)}
    assert [x['active_cells'] for x in panels['teacher']['per_row']]==[[i] for i in range(33)]
    assert panels['protection']['active_rows']==0
    diagnostics_read=[]
    with np.load(args.parent,allow_pickle=False) as archive:
        for prefix,count in (('calibration',64),('transfer',32),('fresh64',64)):
            key=prefix+'_hidden'; array=archive[key]
            diagnostics_read.append(key)
            panels[prefix]=support_report(array,scaled_rows(array,(count,128)),centers,ec,radii)
    assert digest(args.output/'GEOMETRY.npz')==frozen_geometry
    unchanged=digest(source)==before['source'] and digest(args.parent)==before['parent']
    if args.compare_field is not None:
        unchanged=unchanged and digest(args.compare_field)==before['compared_field']
    assert unchanged
    result=dict(schema='pft.local-field.exact-geometry.v1',completed=True,input_source_sha256=before,
        source_inputs_unchanged=True,radius_rule='min(all-other-teacher distance2/9,P16 distance2/4), downward F64',
        radius_fit_members=['teacher_hidden','protection_hidden'],
        geometry_file_written_before_exposed_panel_reads=True,
        geometry_sha256=frozen_geometry,compared_field_geometry_byte_equal=matching,
        decoder_self_checks=len(words),modular_rank_self_checks=2,
        gamma130=record(GAMMA),cells=cells,panels=panels,
        teacher_row_rank=modular_row_rank(ec),exposed_diagnostic_members=diagnostics_read,
        exposed_panels_used_to_select_radius=False,second_exposed64_not_read=True,
        third_panel_reads=0,candidate_fits=0,model_calls=0,
        geometry_exact_but_no_softmax_interval_proof=True,
        wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu)
    write_new(args.output/'RESULTS.json',result)
    print(json.dumps(dict(completed=True,geometry_sha256=frozen_geometry,
        compared_field_geometry_byte_equal=matching,teacher_rank=result['teacher_row_rank'],
        panel_active_rows={k:v['active_rows'] for k,v in panels.items()},
        radii2_min=float(radii.min()),radii2_max=float(radii.max()),
        wall_seconds=result['wall_seconds']),allow_nan=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent',type=Path,required=True)
    parser.add_argument('--compare-field',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    main(parser.parse_args())
