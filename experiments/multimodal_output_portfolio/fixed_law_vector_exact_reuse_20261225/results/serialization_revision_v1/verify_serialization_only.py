"""Evaluate only the patched JSON expression and original pure plain converter."""
import ast
from fractions import Fraction
import hashlib,json,os,struct
from pathlib import Path
from types import SimpleNamespace

B=Path(__file__).resolve().parent
ROOT=B.parent
OUT=B/'serialization_contract_first'
OLD=ROOT/'fixed_law_vector_exact_reuse_20261225/verify_reuse.py'
NEW=B/'source/fixed_law_vector_exact_reuse_20261225/verify_reuse.py'
RECORD=ROOT/'fixed_law_vector_reference_20261225/vector_recording.py'

def expression(path):
    calls=[n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='dumps' and any(k.arg=='allow_nan' for k in n.keywords)]
    assert len(calls)==1
    return compile(ast.Expression(calls[0]),str(path),'eval')

def main():
    OUT.mkdir(exist_ok=False)
    function=next(n for n in ast.parse(RECORD.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='plain')
    scope={'Fraction':Fraction}
    exec(compile(ast.Module([function],type_ignores=[]),str(RECORD),'exec'),scope)
    ref=SimpleNamespace(recording=SimpleNamespace(plain=scope['plain']))
    old,new=expression(OLD),expression(NEW)
    def emit(value):
        with (OUT/'journal.jsonl').open('a') as f:
            f.write(json.dumps(value,sort_keys=True,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
    own=json.loads((ROOT/'fixed_law_exact_reuse_first_execution_v1/science/ownership/OWNERSHIP.json').read_text())
    for name in ('replanned','reassembled','nominal_zero_child'):
        own[name]['bounds']=[Fraction(x) for x in own[name]['bounds']]
    fixtures=[('original_fraction_failure',old,ref,{'ownership':own},TypeError),
              ('patched_saved_ownership',new,ref,{'ownership':own},None),
              ('pre_reference_failure',new,None,{'status':'failed','error':'reference import failed'},None),
              ('nested_signed_words',new,ref,{'nested':(Fraction(1,7),[Fraction(-2,3),-0.0,0.5])},None),
              ('nonfinite_still_refused',new,ref,{'bad':float('nan')},ValueError),
              ('unsupported_still_refused',new,ref,{'bad':object()},TypeError)]
    results=[]
    for name,code,current,value,expected in fixtures:
        emit({'phase':'before_serialization','name':name})
        try: raw=eval(code,{'json':json,'result':value,'ref':current})
        except (TypeError,ValueError) as error:
            row={'name':name,'error_type':type(error).__name__,'error':str(error)};emit(row)
            assert expected is not None and type(error) is expected
        else:
            path=OUT/(name+'.json');path.write_text(raw+'\n')
            row={'name':name,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()};emit(row)
            assert expected is None
            assert json.loads(raw)==json.loads(json.dumps(scope['plain'](value)))
            if name=='nested_signed_words': assert struct.pack('>d',json.loads(raw)['nested'][1][1]).hex()=='8000000000000000'
        results.append(row)
    result={'status':'serialization_contract_passed','cases':results,'original_reference_converter_source_sha256':hashlib.sha256(RECORD.read_bytes()).hexdigest(),'new_verify_source_sha256':hashlib.sha256(NEW.read_bytes()).hexdigest(),'scientific_module_imports':0,'original_main_calls':0,'numerical_kernel_calls':0,'qualification_repeats':0,'original_scientific_exit_code_unchanged':1}
    with (OUT/'RESULT.json').open('x') as f: f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))

if __name__=='__main__': main()
