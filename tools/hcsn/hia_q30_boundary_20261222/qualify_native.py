"""Qualify the exact retained HIA image in a bounded task-owned process."""
import argparse
import csv
import ctypes
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
from prepare import S, HALF, exact_step, alpha_enclosure

U = 2.0**-53

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def decode_fraction(record):
    return Fraction(int(record['numerator']), int(record['denominator']))

def half_up(value):
    value = value*S+Fraction(1,2)
    return value.numerator//value.denominator

def up(value):
    return 0. if value == 0 else math.nextafter(value, math.inf)

def fraction_up(value):
    return 0. if value == 0 else math.nextafter(float(value), math.inf)

def add_up(a,b):
    return up(a+b)

def mul_up(a,b):
    return up(a*b)

def target_and_alpha(name, index, coefficients, float_alphas):
    if name == 'constant_mid_target':
        return Fraction(1,3), coefficients[4]['A'], float_alphas[4], 'exp_table_4'
    if name == 'alternating_box_targets':
        return Fraction(index % 2), coefficients[4]['A'], float_alphas[4], 'exp_table_4'
    if name == 'piecewise_target':
        return Fraction((index//257)%7,6), coefficients[4]['A'], float_alphas[4], 'exp_table_4'
    if name == 'zero_alpha':
        return Fraction(index%31,30), 0, 0., 'structural_zero'
    if name == 'full_alpha':
        return Fraction(index%31,30), S, 1., 'structural_complete'
    if name == 'unit_quantum_alpha':
        return Fraction(2,3), 1, 1/S, 'structural_quantum'
    if name == 'varying_frozen_alpha':
        j = index%5
        return Fraction((index*17)%101,100), coefficients[j]['A'], float_alphas[j], f'exp_table_{j}'
    raise ValueError('unknown frozen sequence name')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--binding', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024*1024,16*1024*1024))
    if sys.platform != 'linux' or platform.machine() not in ('x86_64','AMD64'):
        raise RuntimeError('frozen Linux x86-64 scalar image required')
    root=args.directory.resolve(strict=True)
    binding=json.loads(args.binding.read_text())
    for rel, expected in binding['files'].items():
        path=root/rel
        if path.is_symlink() or not path.is_file() or digest(path) != expected:
            raise ValueError('frozen byte identity mismatch: '+rel)
    if binding['source_sha256'] != digest(Path(__file__)):
        raise ValueError('qualifier source differs from binding')
    protocol=json.loads((root/'frozen/PROTOCOL.json').read_text())
    coefficient_document=json.loads((root/'frozen/COEFFICIENTS.json').read_text())
    core=json.loads((root/'canonical_program.json').read_text())
    if core['exports'] != ['relax_q30'] or len(core['functions']) != 1:
        raise ValueError('one exact scalar export required')
    function=core['functions'][0]
    if (function['name'] != 'relax_q30'
            or [x['type'] for x in function['params']] != ['u64']*3
            or function['returns'] != ['u64']):
        raise ValueError('frozen native ABI differs')
    coefficients=coefficient_document['coefficients']
    if [alpha_enclosure(Fraction(i,20)) for i in range(5)] != coefficients:
        raise ValueError('external exact exp enclosure reconstruction differs')
    float_alphas, coefficient_observations=[],[]
    for i,coefficient in enumerate(coefficients):
        x=Fraction(i,20)
        xf=float(x)
        af=-math.expm1(-xf)
        lo,hi=decode_fraction(coefficient['alpha_lower']),decode_fraction(coefficient['alpha_upper'])
        fp=Fraction.from_float(af)
        error_bound=max(abs(fp-lo),abs(fp-hi))
        float_alphas.append(af)
        coefficient_observations.append(dict(index=i,x_float=xf,x_float_hex=xf.hex(),
            alpha_float=af,alpha_float_hex=af.hex(),A=coefficient['A'],
            error_to_exact_exp_at_rational_clock_bound=dict(
                numerator=str(error_bound.numerator),denominator=str(error_bound.denominator)),
            bound_decimal=float(error_bound),
            input_clock_error=float(abs(Fraction.from_float(xf)-x)),
            scope='observed libm coefficient; bound includes binary64 clock and exp evaluation'))
    args.out.mkdir()
    image=root/'native/program.so'
    report=dict(schema='hepta.hcsn.q30.native-supplemental-qualification.v1',
        status='running',native_code_executed=False,complete=False,
        image_sha256=binding['files']['native/program.so'],
        core_sha256=binding['files']['canonical_program.json'],
        source_sha256=digest(Path(__file__)),binding_sha256=digest(args.binding),
        protocol_sha256=digest(root/'frozen/PROTOCOL.json'),
        coefficients_sha256=digest(root/'frozen/COEFFICIENTS.json'),
        environment=dict(python=sys.version,executable=sys.executable,
            implementation=platform.python_implementation(),platform=platform.platform(),
            machine=platform.machine(),byteorder=sys.byteorder),
        limits=dict(wall_seconds_from_supervisor=60,cpu_seconds=30,address_space_bytes=256*1024*1024),
        source_data='synthetic guarded integers only',training=False,adoption=False,
        C1_training_operator=False,full_HCSN_native=False,native_refinement_proved=False,
        coefficient_observations=coefficient_observations,sequences=[],native_calls=0,
        integer_mismatches=0,box_failures=0,float_bound_failures=0,
        float_arithmetic_allowance_per_step=8*U,no_performance_comparison=True)
    start, cpu=time.perf_counter(),time.process_time()
    failure=None
    maximum_intermediate=0
    try:
        fd=os.open(image,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as opened:
            if hashlib.sha256(opened.read()).hexdigest() != report['image_sha256']:
                raise ValueError('actual opened native bytes differ')
            library=ctypes.CDLL('/proc/self/fd/'+str(opened.fileno()),
                mode=os.RTLD_LOCAL|os.RTLD_NOW)
            native=getattr(library,'relax_q30')
            native.argtypes=[ctypes.c_uint64]*3
            native.restype=ctypes.c_uint64
            trace_path=args.out/'TRACE.csv.gz'
            with trace_path.open('wb') as raw:
                with gzip.GzipFile(fileobj=raw,mode='wb',mtime=0) as compressed:
                    with io.TextIOWrapper(compressed,encoding='utf-8',newline='') as text:
                        writer=csv.writer(text)
                        writer.writerow(['sequence','step','B_before','T','A','B_native_after',
                            'B_integer_after','float_after','float_error','float_error_bound',
                            'rounding_error','target_float','alpha_float','coefficient_source'])
                        spec=protocol['supplemental_long_sequences']
                        for name in spec['names']:
                            initial=Fraction(1,7)
                            b_native=b_integer=half_up(initial)
                            b_float=float(initial)
                            bound=fraction_up(abs(Fraction(b_native,S)-Fraction.from_float(b_float)))
                            max_error,max_bound,max_ratio=0.,bound,0.
                            endpoint_rounding_checks=0
                            for index in range(spec['length']):
                                target,a,a_float,coefficient_source=target_and_alpha(
                                    name,index,coefficients,float_alphas)
                                t=half_up(target)
                                t_float=float(target)
                                before=b_native
                                observed=int(native(before,t,a))
                                report['native_code_executed']=True
                                report['native_calls']+=1
                                expected=exact_step(b_integer,t,a)
                                if observed != expected:
                                    report['integer_mismatches']+=1
                                    raise AssertionError('native integer disagreement')
                                if not 0 <= observed <= S:
                                    report['box_failures']+=1
                                    raise AssertionError('native output outside box')
                                weighted=(S-a)*before+a*t
                                maximum_intermediate=max(maximum_intermediate,weighted+HALF)
                                rounding=Fraction(observed,S)-Fraction(weighted,S*S)
                                if abs(rounding)>Fraction(1,2*S):
                                    raise AssertionError('exact rounding residual exceeds half quantum')
                                if a in (0,S) or before==t:
                                    endpoint_rounding_checks+=1
                                    if rounding != 0:
                                        raise AssertionError('structural exact case unexpectedly rounds')
                                target_error=fraction_up(abs(Fraction(t,S)-Fraction.from_float(t_float)))
                                coefficient_error=fraction_up(abs(Fraction(a,S)-Fraction.from_float(a_float)))
                                distance=fraction_up(abs(Fraction.from_float(t_float)-Fraction.from_float(b_float)))
                                integer_rounding_allowance=0. if a in (0,S) or before==t else .5/S
                                bound=add_up(add_up(add_up(mul_up((S-a)/S,bound),
                                    mul_up(a/S,target_error)),mul_up(coefficient_error,distance)),
                                    integer_rounding_allowance+8*U)
                                new_float=b_float+a_float*(t_float-b_float)
                                if not math.isfinite(new_float) or not 0 <= new_float <= 1:
                                    raise AssertionError('floating comparison left its stated box')
                                exact_error=abs(Fraction(observed,S)-Fraction.from_float(new_float))
                                if exact_error > Fraction.from_float(bound):
                                    report['float_bound_failures']+=1
                                    raise AssertionError('binary64 comparison violates stated error envelope')
                                error=float(exact_error)
                                max_error,max_bound=max(max_error,error),max(max_bound,bound)
                                max_ratio=max(max_ratio,error/bound if bound else 0.)
                                writer.writerow([name,index+1,before,t,a,observed,expected,
                                    repr(new_float),repr(error),repr(bound),repr(float(rounding)),
                                    repr(t_float),repr(a_float),coefficient_source])
                                b_native,b_integer,b_float=observed,expected,new_float
                            report['sequences'].append(dict(name=name,steps=spec['length'],
                                initial_B=half_up(initial),final_B=b_native,final_integer=b_integer,
                                final_float=b_float,max_float_error=max_error,
                                final_float_error_bound=bound,max_float_error_bound=max_bound,
                                max_error_to_bound_ratio=max_ratio,
                                structural_exact_rounding_checks=endpoint_rounding_checks,
                                native_feedback_used=True,all_integer_outputs_identical=True))
            report['trace']={'file':trace_path.name,'bytes':trace_path.stat().st_size,
                             'sha256':digest(trace_path)}
        report['status']='passed'
        report['complete']=True
    except BaseException as exc:
        failure=exc
        report['status']='failed'
        report['failure']={'type':type(exc).__name__,'message':str(exc)[:2000]}
    finally:
        report['wall_seconds']=time.perf_counter()-start
        report['cpu_seconds']=time.process_time()-cpu
        report['maximum_observed_intermediate']=str(maximum_intermediate)
        report['mathematical_intermediate_upper_bound']=str(S*S+HALF)
        report['all_frozen_files_unchanged']=all(digest(root/p)==v for p,v in binding['files'].items())
        if not report['all_frozen_files_unchanged']:
            report['status']='failed'
            report['complete']=False
        report_path=args.out/'QUALIFICATION.json'
        report_path.write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n')
        print(json.dumps({'status':report['status'],'complete':report['complete'],
            'native_calls':report['native_calls'],'report_sha256':digest(report_path),
            'wall_seconds':report['wall_seconds'],'cpu_seconds':report['cpu_seconds']}))
    if failure is not None:
        raise failure
    if report['status']!='passed':
        raise RuntimeError('qualification did not pass')

if __name__ == '__main__':
    main()
