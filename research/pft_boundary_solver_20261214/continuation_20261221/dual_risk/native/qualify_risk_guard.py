"""Build the bounded HIA risk kernel and independently qualify actual execution."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import random
import sys
import time

from risk_guard import (BOUND, BUDGET_BOUND, ACCEPT, INVALID, NativeGuard,
                        conservative_packet, exact_predicate)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def qualify(hepta, output):
    started = time.monotonic()
    source_root = Path(__file__).resolve().parent
    hepta = Path(hepta).resolve(strict=True)
    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(hepta))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import emit_program_machine, compile_program_machine
    source = (source_root/'risk_guard.hepta').read_bytes()
    checked = assemble_program(source)
    image = emit_program_machine(checked)
    receipt = compile_program_machine(image, program=checked,
                output=output/'risk_guard.so', linker='ld', timeout_seconds=30)
    (output/'build_receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
    guard = NativeGuard(output/'risk_guard.so', receipt['artifact_sha256'])
    counts = Counter()
    digester = hashlib.sha256()

    def check(args, label):
        expected = exact_predicate(*args)
        actual = guard(*args)
        row = json.dumps([label,list(args),expected,actual], separators=(',',':')).encode()+b'\n'
        digester.update(row)
        counts[label] += 1
        counts['result_'+str(expected)] += 1
        assert actual == expected, (args, expected, actual)
        return actual

    # Small-domain enumeration includes positive definite, rank-deficient,
    # zero and indefinite matrices; every valid risk threshold is bracketed.
    for c00,c01,c11,u0,u1 in itertools.product(range(4),range(-3,4),range(4),range(-3,4),range(-3,4)):
        q = c00*u0*u0 + 2*c01*u0*u1 + c11*u1*u1
        for budget in sorted({0, max(0,q-1), max(0,q), max(0,q+1)}):
            check((u0,u1,c00,c01,c11,budget),'small_exhaustive')
    edges = (-(1<<63),-BOUND-1,-BOUND,-1,0,1,BOUND,BOUND+1,(1<<63)-1)
    for index in range(6):
        for value in edges:
            args=[1,-1,2,1,2,3];args[index]=value
            check(tuple(args),'invalid_and_boundaries')
    for sign0,sign1,off in itertools.product((-1,1),repeat=3):
        for budget in (0,1,BUDGET_BOUND-1,BUDGET_BOUND,BUDGET_BOUND+1):
            check((sign0*BOUND,sign1*BOUND,BOUND,off*BOUND,BOUND,budget),'maximum_intermediates')
    rng=random.Random(951221)
    for _ in range(10000):
        c00,c11=rng.randrange(BOUND+1),rng.randrange(BOUND+1)
        c01=rng.randint(-BOUND,BOUND)
        u0,u1=rng.randint(-BOUND,BOUND),rng.randint(-BOUND,BOUND)
        q=c00*u0*u0+2*c01*u0*u1+c11*u1*u1
        budget=rng.choice((0,max(0,q-1),max(0,q),max(0,q+1),BUDGET_BOUND))
        check((u0,u1,c00,c01,c11,budget),'random_integer')

    examples=[]
    for name,u,c,beta,bits in (
        ('independent_risk_metric',(0.375,-0.25),((2.0,0.625),(0.625,1.0)),0.23,16),
        ('zero_budget_null_direction',(1.0,-1.0),((1.0,1.0),(1.0,1.0)),0.0,16),
        ('rounding_false_accept_control',(1.0,0.0),((0.5000001,0.0),(0.0,0.5)),0.5,1),
        ('zero_metric',(1.25,-0.75),((0.0,0.0),(0.0,0.0)),0.0,16),
    ):
        packet=conservative_packet(u,c,beta,coefficient_bits=bits)
        code=check(packet['arguments'],'conservative_examples')
        if code==ACCEPT:
            assert Fraction(packet['actual_risk_fraction']) <= Fraction(packet['budget_fraction'])
        if name=='rounding_false_accept_control':
            assert code==0
            assert exact_predicate(1,0,1,0,1,1)==1
            assert Fraction(c[0][0])>Fraction(beta)
        examples.append(dict(name=name,**packet,code=code))
    rejected=0
    for u,c,b in (
        ((0.0,0.0),((1.0,2.0),(2.0,1.0)),1),
        ((0.0,0.0),((1.0,0.0),(0.1,1.0)),1),
        ((float('nan'),0.0),((1,0),(0,1)),1),
        ((True,0.0),((1,0),(0,1)),1),
        ((0,0),((1,0),(0,1)),-1),
    ):
        try: conservative_packet(u,c,b)
        except ValueError: rejected+=1
        else: raise AssertionError('invalid quantization accepted')
    wrapper_invalid=[(True,0,1,0,1,0),(1.0,0,1,0,1,0),(1<<64,0,1,0,1,0)]
    assert all(guard(*args)==INVALID for args in wrapper_invalid)
    loaded={}
    for name,module in tuple(sys.modules.items()):
        path=getattr(module,'__file__',None)
        if path and (name=='hepta' or name.startswith('hepta.')):
            p=Path(path).resolve(strict=True)
            loaded[str(p.relative_to(hepta))]=sha(p.read_bytes())
    result={'schema':'hepta.pft.two-dimensional-risk-native.v1','ok':True,
        'source_sha256':sha(source),'core_sha256':checked.sha256,
        'artifact_sha256':receipt['artifact_sha256'],'counts':dict(counts),
        'case_stream_sha256':digester.hexdigest(),'conservative_examples':examples,
        'invalid_quantization_rejected':rejected,'wrapper_invalid_rejected':len(wrapper_invalid),
        'compiler_loaded_source_sha256':loaded,'elapsed_seconds':time.monotonic()-started,
        'claims':{'actual_native_execution':True,'compiler_self_hosted':False,
            'floating_point_hia_solver':False,'full_model_quality_measured':False,
            'two_dimensional_declared_quadratic_model_only':True,
            'only_returned_quantized_coordinates_admitted':True,
            'conservative_coefficient_rounding':True,'training_speedup_measured':False}}
    (output/'qualification.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'ok':result['ok'],'counts':result['counts'],'elapsed_seconds':result['elapsed_seconds']}))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--hepta',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    qualify(args.hepta,args.output)
