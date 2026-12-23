"""Six fixed serialization regressions; no Torch/model/NPZ/proposal/boundary-qualifier execution."""
import ast
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

PLAN={'cases':6,'checks':30,'model_calls':0,'torch_imports':0,'npz_decodes':0,'proposal_calls':0}
ROOT=Path('/home/qian-qi/.cache/hepta-ndu-scalar-c-282018167c22-v2/json_regression_v1')
OLD=Path('/home/qian-qi/.cache/hepta-ndu-scalar-c-282018167c22-v1/frozen_v1/source')
PINS={'law_validation.py':'9db3365b19b1eee1b3845827f1270ba0372e3aa2b5ce7784d07acdf783ba22c9',
      'interval_math.py':'26a4adda24da6f0bc037e0afd17f9409e831d48192e840a6d6da27cb82f1efce',
      'cache_io.py':'297fdc286e83631e1d954d8f6822356dea4605502e7a79dfd4d7a4e9f14a1f81'}
NEW_SHA='3aeac36b3d9bc5d17af374d5482341b9b4437be79fd97c6c45b3225b5855decc'


def sha(data):return hashlib.sha256(data).hexdigest()


def save(path,value):
    with path.open('x') as f:
        json.dump(value,f,sort_keys=True,separators=(',',':'),allow_nan=False)
        f.write('\n');f.flush();os.fsync(f.fileno())


def extract(text,name,scope):
    nodes=[n for n in ast.parse(text).body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==name]
    assert len(nodes)==1
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'<isolated:'+name+'>','exec'),scope)
    return scope[name]


def need(value,name):
    if not bool(value):raise ValueError(name)


class ZeroInterval:
    def lower(self):return F(0)
    def upper(self):return F(0)


def main():
    assert sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize
    request=json.load(sys.stdin);new=request['patched_source'].encode()
    assert sha(new)==NEW_SHA
    before={n:(OLD/n).read_bytes() for n in PINS}
    assert all(sha(before[n])==PINS[n] for n in PINS)
    assert new==before['law_validation.py'].replace(
        b'positive_cast_underflows=sum(p>0 and v==0 for p,v in zip(law,converted))',
        b'positive_cast_underflows=int(sum(p>0 and v==0 for p,v in zip(law,converted)))')
    assert not any(n=='torch' or n.startswith('torch.') for n in sys.modules)
    import numpy as np
    assert np.__version__=='2.3.5'
    ROOT.mkdir(parents=True,exist_ok=False)
    with (ROOT/'patched_law_validation.py').open('xb') as f:f.write(new);f.flush();os.fsync(f.fileno())
    began,cpu=time.perf_counter_ns(),time.process_time_ns();records=[];active=None;failure=None
    def begin(name):
        nonlocal active
        active={'name':name,'checks':{}};records.append(active)
    def check(name,value):
        active['checks'][name]=bool(value)
        if not value:raise AssertionError(name)
    def rejects(kind,action):
        try:action()
        except kind:return True
        return False
    try:
        scope={'F':F,'math':math,'np':np,'need':need,'FLOAT_TOLERANCE':2e-13}
        scope['exact_record']=extract(before['interval_math.py'].decode(),'exact_record',{'F':F})
        scope['layout']=lambda nodes,arm,attr:np.asarray([float(p) for p in nodes],dtype=np.float64)
        original=extract(before['law_validation.py'].decode(),'float_evidence',dict(scope))
        patched=extract(new.decode(),'float_evidence',dict(scope))
        examples=(('no_underflow',(F(1,2),F(1,2)),0),
                  ('one_underflow',(1-F(1,1<<1100),F(1,1<<1100)),1),
                  ('zero_slot',(F(0),F(1,2),F(1,2)),0),
                  ('two_underflows',(1-F(2,1<<1200),F(1,1<<1200),F(1,1<<1200)),2))
        for name,law,expected in examples:
            begin(name);old=original(law,law,'baseline','p_float',ZeroInterval(),[0.0])
            fresh=patched(law,law,'baseline','p_float',ZeroInterval(),[0.0])
            key='positive_cast_underflows'
            check('old_numpy_int64',type(old[key]) is np.int64)
            check('old_strict_json_rejects',rejects(TypeError,lambda:json.dumps(old,allow_nan=False)))
            check('new_builtin_int',type(fresh[key]) is int)
            check('new_exact_count',fresh[key]==expected)
            check('other_fields_identical',{k:v for k,v in old.items() if k!=key}=={k:v for k,v in fresh.items() if k!=key})
            check('new_strict_roundtrip',json.loads(json.dumps(fresh,allow_nan=False))==fresh)
            active.update(exact_law=[str(p) for p in law],expected=expected,old_type=type(old[key]).__name__,record=fresh)
        begin('nonfinite_metric_unchanged');law=(F(1,2),F(1,2))
        check('old_rejects_nan_metric',rejects(ValueError,lambda:original(law,law,'baseline','p_float',ZeroInterval(),[float('nan')])))
        check('new_rejects_nan_metric',rejects(ValueError,lambda:patched(law,law,'baseline','p_float',ZeroInterval(),[float('nan')])))
        begin('original_strict_journal_unchanged')
        Journal=extract(before['cache_io.py'].decode(),'Journal',{'json':json,'os':os})
        path=ROOT/'JOURNAL.jsonl';journal=Journal(path)
        try:
            check('numpy_int_still_rejected',rejects(TypeError,lambda:journal.append({'unexpected':np.int64(7)})))
            check('nan_still_rejected',rejects(ValueError,lambda:journal.append({'unexpected':float('nan')})))
            check('rejected_rows_write_nothing',path.read_bytes()==b'' and journal.rows==0)
            journal.append({'positive_cast_underflows':1})
            check('native_int_exact_row',path.read_bytes()==b'{"positive_cast_underflows":1}\n' and journal.rows==1)
        finally:journal.close()
    except BaseException:failure=traceback.format_exc()
    unchanged=all((OLD/n).read_bytes()==v for n,v in before.items())
    no_torch=not any(n=='torch' or n.startswith('torch.') for n in sys.modules)
    count=sum(len(r['checks']) for r in records)
    passed=failure is None and unchanged and no_torch and len(records)==6 and count==30
    result=dict(schema='hepta.scalar-c.json-boundary-regression.v1',passed=passed,plan=PLAN,cases=len(records),checks=count,
        source_before_after_equal=unchanged,original_pins=PINS,patched_source_sha256=sha(new),numpy_version=np.__version__,
        python_version=sys.version,python_executable=sys.executable,torch_imported=not no_torch,failure=failure,
        before_final_output_wall_ns=time.perf_counter_ns()-began,before_final_output_cpu_ns=time.process_time_ns()-cpu,
        scope='Only AST-extracted serialization boundary and original Journal; layout and interval dependencies are explicit fixtures.')
    save(ROOT/'CASES.json',records);save(ROOT/'RESULT.json',result)
    save(ROOT/'MANIFEST.json',{p.name:dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in ROOT.iterdir() if p.is_file()})
    print(json.dumps(dict(passed=passed,cases=len(records),checks=count)),flush=True)
    return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
