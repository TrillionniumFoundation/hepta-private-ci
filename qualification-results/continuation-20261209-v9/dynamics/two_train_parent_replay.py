"""Cross the two previously selected ordinary-linear TRAIN updates on archived real endpoints."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import tarfile
import time
import traceback

import numpy as np

BASE = Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
OUT = Path(__file__).resolve().parent
PRIOR = BASE / 'native_finite_joint_theta_readout_root_v1'
FD = BASE / 'native_theta_full64_fd_two_scale_v1'
FUN = BASE / 'native_same_cut_conditional_jacobian_v1/source/original/qualification/hcsn_continuation_20261207/clock_sensitivity/native_kinetics_v1/kinetic_readout.py'
AXES = ('J','risk_0_0','risk_0_1','risk_1_0','risk_1_1','mesh')
ALTS = ('state_only','head_only','joint')
TAGS = ((0,'center',0.),(3,'plus_half',5e-5),(4,'minus_half',-5e-5))
t, tc = time.perf_counter_ns(), time.process_time_ns()
reads = []
records = []
rows = []
cache = {}
evidence = {}
hits = 0
ledger = {}
progress = {}
field_cache = {}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def ok(cond, label):
    if not cond:
        raise ValueError(label)

def body(path, signature, size=None):
    value = path.read_bytes()
    actual = digest(value)
    reads.append({'file':str(path.relative_to(BASE)), 'bytes':len(value), 'sha256':actual})
    ok(actual == signature and (size is None or size == len(value)), str(path))
    return value

def put(name, data):
    if not isinstance(data, bytes):
        data=(json.dumps(data,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
    with (OUT/name).open('xb') as f:
        ok(f.write(data)==len(data),name); f.flush(); os.fsync(f.fileno())
    ok((OUT/name).read_bytes()==data,'readback '+name)
    return {'file':name,'bytes':len(data),'sha256':digest(data)}

def same(a,b):
    return a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()

def paired(index, i, p, layout, tag, theta):
    parts=[]
    for m in (0,1):
        stage=f'{4+12*i+2*layout+m:03d}-{p}-{tag}-mesh{m}'
        key='results/'+stage+'/RECORD.json'
        spec=index[key]
        meta=json.loads(body(FD/key,spec['sha256'],spec['bytes']))
        row=meta['record']
        ok(row['label']==tag and row['theta']==theta and row['frames']==[40,104]
           and row['fixed_complete_cut'] and row['input_seed']==int(p[1:7])
           and row['context'].endswith('__'+('0.025','0.0125')[m]),stage)
        arc=meta['archive']; key='results/'+arc['path']; spec=index[key]
        ok(spec['sha256']==arc['sha256'] and spec['bytes']==arc['bytes'],key)
        payload=body(FD/key,spec['sha256'],spec['bytes'])
        entries=[x for x in meta['captures'] if x['name']=='trace_read__full_feature']
        ok(len(entries)==1,stage); d=entries[0]
        with tarfile.open(fileobj=io.BytesIO(payload),mode='r:gz') as tar:
            items=[x for x in tar if x.name==d['member']]
            ok(len(items)==1 and items[0].isfile() and items[0].size==d['bytes'],stage)
            nb=tar.extractfile(items[0]).read()
        ok(digest(nb)==d['sha256'],stage)
        a=np.load(io.BytesIO(nb),allow_pickle=False)
        ok(a.shape==(64,4,226) and a.dtype.str==d['dtype']=='<f8' and np.isfinite(a).all()
           and digest(a.tobytes())==d['raw_sha256'],stage)
        records.append({'stage':stage,'theta':theta,'mesh':m,'raw_sha256':d['raw_sha256'],'npy_sha256':d['sha256']})
        parts.append(a)
    return np.stack(parts)

def bind():
    raw=body(FUN,'0e999ca1c132cadc894ed7b7146df207bac594da82d8c8620f429c5c5ceecdc2')
    terms=[n for n in ast.parse(raw).body if (isinstance(n,ast.FunctionDef) and n.name in ('evaluate','empty_head_cost')) or (isinstance(n,ast.Assign) and any(isinstance(v,ast.Tuple) and [getattr(e,'id',None) for e in v.elts]==['RIDGE','MESH'] for v in n.targets))]
    ok(len(terms)==3,'original evaluator')
    ns={'np':np,'time':time}
    exec(compile(ast.Module(body=terms,type_ignores=[]),str(FUN),'exec'),ns)
    return ns

def gate(x,b):
    v=x-b
    return {'passes':bool(v[0]<0 and np.all(v[1:]<=0)), 'delta_six':v.tolist(),
            'failed_rows':[axis for k,axis in enumerate(AXES) if (v[k]>=0 if k==0 else v[k]>0)]}

def identity(a):
    # The caller keeps every scored ndarray alive until the full result seals.
    if id(a) not in field_cache:
        field_cache[id(a)]=(a,(a.dtype.str,a.shape,digest(a.tobytes())))
    ok(field_cache[id(a)][0] is a,'array identity')
    return field_cache[id(a)][1]

def score(fun,X,Y,W,S,U,Q):
    global hits
    key=tuple(identity(a) for a in (X,Y,W,S,U,Q))
    if key in cache:
        hits+=1
        return cache[key]
    i=len(cache)
    capture={}
    try:
        metric=fun(X,Y,{'weights':W,'scale':S,'units':U},Q,capture,ledger)
    finally:
        evidence.update({f'e{i:02d}__'+k:v for k,v in capture.items()})
    vals=np.asarray([metric['J'],*np.asarray(metric['risk_view_family']).flat,metric['mesh']],dtype='<f8')
    cache[key]=(i,vals)
    return cache[key]

def bundles():
    report=json.loads(body(PRIOR/'RESULT.json','ef3fa30d367388012b49598491e39a3a33a16f9cb1a4362fbb7bbc12402128ab'))
    body(PRIOR/'driver.py','410e7f15e6e36ba5b30c3295279a844b4bfa6c6de5a6a721ec543d9eb310bec6')
    ix=json.loads(body(FD/'ARCHIVE-INDEX.json','ab20a4609c29e84078440a4824371e796548da6eb69cafae62a50a818f44c085'))['members']
    own={}
    for i,r in enumerate(report['rows']):
        p=r['point']
        if not p.endswith('__ordinary_linear'):
            continue
        progress.update(stage='original binding',point=p)
        mat,model=map(int,p[1:].split('__')[0].split('-'))
        ref=r['originals']
        data=body(PRIOR/ref['file'],ref['sha256'],ref['bytes'])
        with np.load(io.BytesIO(data), allow_pickle=False) as z:
            a={k:z[k] for k in ('original_target','original_w','original_s','original_u','original_q','paired_actual_feature','changed_w','applied_gain')}
        a['features']={theta:paired(ix,i,p,l,tag,theta) for l,tag,theta in TAGS}
        dy=r['actual_parameter_delta']
        common,contrast=r['actual_common_contrast']
        delta=common+contrast*np.array([1.,1.,-1.,-1.])
        ok(same(delta,a['applied_gain']) and same(a['changed_w'],a['original_w']*(1+delta)) and same(a['paired_actual_feature'],a['features'][dy]),'own sealed endpoint '+p)
        own[mat,model]=(r,a)
    ok(len(own)==4 and len(records)==24,'four points, three theta and two meshes')
    return own

def main():
    global ledger
    ns=bind(); ledger=ns['empty_head_cost']()
    own=bundles()
    for model in (860201,860203):
        for recipient in (930823,930827):
            rr,ra=own[recipient,model]
            for donor in (930823,930827):
                dr,da=own[donor,model]
                dy=dr['actual_parameter_delta']
                for kind in ('context_local','fixed_donor'):
                    progress.update(stage='four arm replay',model=model,recipient=recipient,donor=donor,kind=kind)
                    head=ra if kind=='context_local' else da
                    W,S,U,Q=[head['original_'+k] for k in ('w','s','u','q')]
                    Wt=W*(1+da['applied_gain']) if kind=='context_local' else da['changed_w']
                    X=ra['features']; Y=ra['original_target']
                    scores={tag:score(ns['evaluate'],X[angle],Y,h,S,U,Q) for tag,angle,h in
                            (('baseline',0.,W),('state_only',dy,W),('head_only',0.,Wt),('joint',dy,Wt))}
                    baseline=scores['baseline'][1]
                    if recipient==donor:
                        for k,old in [('baseline','center_six'),('state_only','state_only_six'),('joint','coupled_six')]:
                            ok(same(scores[k][1],np.asarray(rr[old],dtype='<f8')),'native replay '+rr['point']+' '+k)
                    rows.append({'model':model,'recipient':recipient,'donor':donor,'scope':kind,'theta':dy,
                                 'gain_by_output':da['applied_gain'].tolist(),'source_own_match':recipient==donor,
                                 'six':{k:v[1].tolist() for k,v in scores.items()},'physical_eval_ids':{k:v[0] for k,v in scores.items()},
                                 'arms':{k:gate(scores[k][1],baseline) for k in ALTS}})
    ok(len(rows)==16 and ledger['evaluations']==len(cache) and len(cache)<=48 and len(cache)+hits==64,'cost closure')

def dump_npz():
    stream=io.BytesIO()
    np.savez_compressed(stream,**evidence)
    b=stream.getvalue()
    with np.load(io.BytesIO(b),allow_pickle=False) as z:
        ok(set(z.files)==set(evidence) and all(same(z[k],a) for k,a in evidence.items()),'capture roundtrip')
    return {**put('HEAD-CAPTURES.npz',b),'fields':len(evidence),'raw_bytes':sum(a.nbytes for a in evidence.values())}

try:
    main()
    archive=dump_npz()
    result=put('RESULT.json',{'schema':'hepta.two_train_parent_transformation_transfer.v1','fields':AXES,'rows':rows,
                'stages':records,'reads':reads,'head_cost':ledger,'unique_physical_evaluations':len(cache),'reused_requests':hits,
                'per_evaluation_keys':[[{'dtype':p[0],'shape':list(p[1]),'raw_sha256':p[2]} for p in k] for k in cache],
                'captures':archive,'new_forward':0,'new_fit':0,'new_targets':0,'blind_episodes_read':0,
                'wall_before_result_ns':time.perf_counter_ns()-t,'cpu_before_result_ns':time.process_time_ns()-tc,
                'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    print(json.dumps({'result':result,'archive':archive,'unique':len(cache),'logical':len(cache)+hits,
                      'wall_ns':time.perf_counter_ns()-t,'cpu_ns':time.process_time_ns()-tc}))
except BaseException as exc:
    failure={'error':repr(exc),'traceback':traceback.format_exc(),'progress':progress,'rows':rows,'reads':reads,'records':records,'head_cost':ledger}
    try:
        failure['captures']=dump_npz()
    except BaseException as sec:
        failure['secondary_archive_failure']=repr(sec)
    put('FAILURE.json',failure)
    raise
