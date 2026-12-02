"""One manufactured contract test; no model, graph, neural execution or solve."""
import time
START_CPU=time.process_time()
START_WALL=time.monotonic()
import argparse
import hashlib
import json
from pathlib import Path
import resource
import signal
import struct
import sys
import types

def pin(path):
    b=Path(path).read_bytes()
    return {'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def read(spec):
    b=Path(spec['path']).read_bytes()
    assert len(b)==spec['bytes'] and hashlib.sha256(b).hexdigest()==spec['sha256']
    return b

def module(name,spec):
    m=types.ModuleType(name);m.__file__=spec['path'];sys.modules[name]=m
    exec(compile(read(spec),m.__file__,'exec'),m.__dict__)
    return m

def save(path,value):
    with Path(path).open('x') as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')

def word(x):
    return struct.unpack('<Q',struct.pack('<d',x))[0]

ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--sha256',required=True)
a=ap.parse_args();raw=Path(a.protocol).read_bytes();assert hashlib.sha256(raw).hexdigest()==a.sha256
p=json.loads(raw);assert pin(__file__)==p['contract_source']
plan=json.loads(read(p['plan']));out=Path(plan['output']);out.mkdir(exist_ok=False)
resource.setrlimit(resource.RLIMIT_CPU,(4,5));signal.alarm(10)
try:
    driver=module('fixed_v2_contract_driver',plan['program'])
    reader=module('fixed_qualified_contract_reader',plan['reader'])
    fixtures=[
        ('STOP_absent_and_would_win',[100.0,-3.0,2.0,1.0,-9.0,0.0],[1,2,3],2),
        ('negative_order',[100.0,-1.0,-2.0,-3.0,-9.0,-10.0],[3,2,1],1),
        ('equal_positive_first_index',[100.0,1.0,1.0,-1.0,-2.0,-3.0],[2,1],1),
        ('negative_zero_first',[100.0,-0.0,-5.0,0.0,-2.0,-3.0],[3,1],1),
        ('positive_zero_first',[100.0,0.0,-5.0,-0.0,-2.0,-3.0],[3,1],1),
        ('singleton_without_STOP',[100.0,9.0,8.0,7.0,6.0,-3.0],[5],5),
        ('STOP_included_equal',[1.0,1.0,1.0,0.0,-1.0,-2.0],[2,0,1],0),
        ('subnormal_order',[100.0,float.fromhex('0x0.0000000000001p-1022'),-float.fromhex('0x0.0000000000001p-1022'),0.0,-1.0,-2.0],[2,3,1],1),
    ]
    positives=[]
    for name,values,safe,expected in fixtures:
        words=[word(x) for x in values]
        actual=driver.safe_first_index_argmax(reader,words,safe)
        assert actual==expected,(name,actual,expected)
        positives.append({'name':name,'score_words':[format(x,'016x') for x in words],'safe':safe,'expected':expected,'actual':actual})
    finite=[word(float(x)) for x in range(6)]
    bad_inf=finite.copy();bad_inf[0]=0x7ff0000000000000
    bad_nan=finite.copy();bad_nan[0]=0x7ff8000000000001
    bad_bool=finite.copy();bad_bool[0]=True
    negatives=[
        ('empty_safe',finite,[]),('duplicate_safe',finite,[1,1]),
        ('bool_action',finite,[True]),('out_of_range_action',finite,[6]),
        ('wrong_score_count',finite[:5],[1]),('bool_score_outside_safe',bad_bool,[1]),
        ('infinity_outside_safe',bad_inf,[1]),('NaN_outside_safe',bad_nan,[1]),
    ]
    refused=[]
    for name,words,safe in negatives:
        try:driver.safe_first_index_argmax(reader,words,safe)
        except ValueError as error:refused.append({'name':name,'type':type(error).__name__,'reason':str(error)})
        else:raise AssertionError('expected rejection: '+name)
    try:reader.first_index_argmax([word(x) for x in fixtures[0][1]],sum(1<<x for x in fixtures[0][2]))
    except ValueError as error:
        assert str(error)=='legal mask requires STOP0'
        legacy_rejection=str(error)
    else:raise AssertionError('original legal-mask precondition must remain unchanged')
    save(out/'RESULT.json',{'status':'PASS_MANUFACTURED_SAFE_SUBSET_CONTRACT','program':plan['program'],'reader':plan['reader'],'contract_source':p['contract_source'],'protocol_sha256':a.sha256,'positive_contracts':positives,'negative_contracts':refused,'unchanged_legacy_api_rejection':legacy_rejection,'neural_executions':0,'RN_forward_executions':0,'new_graphs':0,'DP_solves':0,'QP_solves':0,'scope':'Manufactured scalar comparator contract only; not real-model or branch scientific execution.'})
    print(json.dumps({'status':'PASS_MANUFACTURED_SAFE_SUBSET_CONTRACT','positive':len(positives),'negative':len(refused),'legacy_precondition_preserved':True}),flush=True)
except BaseException as error:
    save(out/'FAILURE.json',{'type':type(error).__name__,'message':str(error),'no_retry':True})
    raise
finally:
    signal.alarm(0)
    save(out/'COMPLETE_COST.json',{'CPU_seconds':time.process_time()-START_CPU,'wall_seconds':time.monotonic()-START_WALL,'scope':'contract process from initial timing through result/exception, before final cost write','no_neural_or_graph_execution':True})
