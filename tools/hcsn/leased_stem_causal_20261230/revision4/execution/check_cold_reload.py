"""Execute the actual frozen train tail with manual files; zero task seeds."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

BASE=Path('/home/qian-qi/hepta-cell-audit-fa4e20ba-causal-v4')
ROOT=BASE/'checkout'
OUT=BASE/'mechanical_v4_cold_reload_v1'
OUT.mkdir(exist_ok=False)
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT))
from tools.hcsn.leased_stem_causal_20261230.revision4 import run

started,cpu=time.perf_counter(),time.process_time()
source=Path(run.__file__).read_bytes()
assert hashlib.sha256(source).hexdigest()=='6820b2bebcaf23510f828b26a65ed1b7f4497e00b68c5c84446514d7bb8d1856'
tree=ast.parse(source.decode())
train=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='train')
index=next(i for i,n in enumerate(train.body) if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
    and n.targets[0].id=='selection' and isinstance(n.value,ast.Call)
    and isinstance(n.value.func,ast.Attribute) and n.value.func.attr=='loads')
function=ast.parse('def actual_tail(engine,output,frozen_sources,selection,records):\n    pass\n').body[0]
function.body=copy.deepcopy(train.body[index:])
module=ast.fix_missing_locations(ast.Module(body=[function],type_ignores=[]))
namespace=dict(vars(run));exec(compile(module,'actual_frozen_train_tail','exec'),namespace)
tail=namespace['actual_tail'];engine=run.PhysicalEngine();sources=run.sources()
heads,records={},[]
for replica in range(18):
    record=dict(replica=replica,selected_hidden=list(range(8)),arms={},
        selected_stateless={'bounded_stem':'bounded_stem_zero','bounded_modes':'bounded_modes_zero'})
    for number,arm in enumerate(run.PROTOCOL['arms']):
        weights=np.zeros(71,dtype=np.float32);weights[0]=(replica+1)/1024;weights[-1]=number/16
        parameter=1e-12 if arm.startswith('legacy_') else .5
        heads[f'r{replica}__{arm}']=weights
        record['arms'][arm]=dict(selected=dict(parameter=parameter),
            profile_identity=run.profile_identity(engine,arm,record['selected_hidden'],weights,parameter,sources))
    records.append(record)
results=[]
for case in ('valid','test_flag','replica_order','profile_identity','exact_budget'):
    path=OUT/case;path.mkdir()
    local_heads={k:v.copy() for k,v in heads.items()};local_records=copy.deepcopy(records)
    selection=dict(sources=sources,test_generated=False,records=local_records)
    if case=='test_flag':selection['test_generated']=True
    if case=='replica_order':local_records[0],local_records[1]=local_records[1],local_records[0]
    if case=='profile_identity':local_records[0]['arms']['bounded_modes']['profile_identity']='0'*64
    if case=='exact_budget':
        weights=local_heads['r0__bounded_modes'];weights[0]=2.
        local_records[0]['arms']['bounded_modes']['profile_identity']=run.profile_identity(engine,'bounded_modes',list(range(8)),weights,.5,sources)
    np.savez(path/'FROZEN_HEADS.npz',**local_heads)
    selection['heads_sha256']=run.sha(path/'FROZEN_HEADS.npz')
    run.write_json(path/'FROZEN_SELECTION.json',selection)
    try:
        restored,metadata=tail(engine,path,sources,None,None)
        if case!='valid':raise RuntimeError('invalid synthetic file accepted')
        assert metadata==selection and len(restored)==234
        assert all(not w.flags.writeable and np.array_equal(w,local_heads[k]) for k,w in restored.items())
        results.append(dict(case=case,passed=True,stored_heads=234))
    except AssertionError as error:
        if case=='valid':raise
        results.append(dict(case=case,passed=True,rejection=str(error)))
assert not engine.calls and not engine.completed
report=dict(schema='hepta.leased-physical-readout.cold-reload.v1',passed=True,checks=results,
    executed_runner_sha256=hashlib.sha256(source).hexdigest(),runtime_id=engine.stem.runtime,
    model_forward_calls=0,task_seed_runs=0,svd_calls=0,candidate_fits=0,
    wall_seconds=time.perf_counter()-started,cpu_seconds=time.process_time()-cpu,
    scope='Actual AST-extracted train reload tail with manual files;not full training,provider recovery or production owner validation')
run.write_json(OUT/'RESULT.json',report)
print(json.dumps(report,indent=2))
