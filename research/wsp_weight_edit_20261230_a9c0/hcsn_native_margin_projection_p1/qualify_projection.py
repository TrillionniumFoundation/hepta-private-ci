"""Finite native projection qualification; no fitting, selection, or test pool."""
import argparse
import ctypes
from fractions import Fraction
import hashlib
import importlib.util
import itertools
import json
import math
import os
from pathlib import Path
import signal
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent
Q, LIMIT, GAP, MAX_ROWS = 2**28, 2**40, 1179625963, 819
ENTRY = 'margin_project10_q28'
PARAMS = ['readbuf', 'readbuf', 'mutbuf', 'usize']
R1 = Path(os.environ['HEPTA_PROJECTION_R1_REFERENCE'])
R2 = Path(os.environ['HEPTA_PROJECTION_R2_REFERENCE'])

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, value):
    raw = value if type(value) is bytes else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())

def pin(path):
    raw = Path(path).read_bytes()
    return {'path': str(Path(path).resolve()), 'bytes': len(raw), 'sha256': sha(raw)}

def checked(record):
    raw = Path(record['path']).read_bytes()
    if len(raw) != record['bytes'] or sha(raw) != record['sha256']:
        raise ValueError('frozen input identity differs')
    return raw

def module(name, record):
    checked(record)
    spec = importlib.util.spec_from_file_location(name, record['path'])
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def frozen_inputs():
    paths = {'driver': ROOT/'qualify_projection.py', 'method': ROOT/'METHOD_ZH.md',
             'kernel': ROOT/(ENTRY+'.hepta'), 'build': ROOT/'build_p2/BUILD_RESULT.private.json',
             'elf': ROOT/'build_p2'/(ENTRY+'.so'), 'r1_protocol': R1/'FIT_PROTOCOL.private.json',
             'r2_protocol': R2/'PROTOCOL.private.json', 'r2_result': R2/'fit_r2/RESULT.private.json',
             'r1_design': R1/'fit_r1/TRAIN_design.private.f64le',
             'layout_diagnosis': ROOT/'prepare_failed_p1/LAYOUT_DIAGNOSIS.private.json'}
    p = json.loads(paths['r1_protocol'].read_bytes())
    for key in ['parent','development','core','pen','driver','runtime_guard','runtime_manifest']:
        checked(p['inputs'][key]); paths['original_'+key] = Path(p['inputs'][key]['path'])
    for i in range(4):
        paths['r2_theta_'+str(i)] = R2/'fit_r2'/('lambda_'+str(i)+'.theta.private.f64le')
    return {k: pin(v) for k,v in paths.items()}

def prepare():
    import numpy as np
    inputs = frozen_inputs(); old = json.loads(checked(inputs['r1_protocol']))
    alt = json.loads(checked(inputs['r2_protocol'])); alt_result = json.loads(checked(inputs['r2_result']))
    if alt['split_prefix'] != old['split_prefix'] or alt['support'] != [161,10]:
        raise ValueError('original protocols disagree')
    for key in ['parent','development','core','pen']:
        if alt['inputs'][key] != old['inputs'][key]:
            raise ValueError('R1 and R2 inputs disagree')
    core = module('p1_weight_core', inputs['original_core']); pen = module('p1_pen', inputs['original_pen'])
    raw = checked(inputs['original_development'])
    if struct.unpack('>8sIII',raw[:20]) != (b'HCSNI01\0',1495,8,10) or len(raw)!=240715:
        raise ValueError('development layout differs')
    xy = np.frombuffer(raw,dtype='<f4',offset=20,count=1495*40).reshape(1495,8,5)[:,:,:2].astype(np.float64)
    labels = np.frombuffer(raw,dtype=np.uint8,offset=20+1495*160).astype(np.int64)
    order = sorted(range(1495),key=lambda i:sha((old['split_prefix']+str(i)).encode()))
    train = np.asarray(order[:1000]); y = labels[train]
    with np.load(inputs['original_parent']['path'],allow_pickle=False) as z:
        parent = {k:z[k].copy() for k in z.files}
    features = pen.features(xy)['mixed']; baseline = pen.logits(parent,'mixed',features)
    x,mean,scale = core.design(features[train])
    if x.astype('<f8').tobytes() != checked(inputs['r1_design']):
        raise ValueError('frozen R1 design differs')
    out = ROOT/'inputs_p1'; out.mkdir(exist_ok=False); cases=[]
    def add(name,scores,ys,kind):
        f = np.asarray(scores,dtype=np.float64)
        if f.shape != (len(ys),10) or not np.isfinite(f).all() or np.max(np.abs(f),initial=0)>4096:
            raise ValueError('declared binary64 input domain exceeded')
        q = np.rint(f*Q).astype('<i8'); lab=np.asarray(ys,dtype='<u8')
        a=out/(name+'.scores.private.f64le'); b=out/(name+'.scores.private.i64le'); c=out/(name+'.labels.private.u64le')
        save(a,f.astype('<f8').tobytes());save(b,q.tobytes());save(c,lab.tobytes())
        cases.append({'name':name,'kind':kind,'rows':len(lab),'scores_f64':pin(a),'scores':pin(b),'labels':pin(c)})
    add('R1_parent_TRAIN',baseline[train],y,'frozen_real_input')
    candidate_parity=[]
    for i in range(4):
        theta=np.frombuffer(checked(inputs['r2_theta_'+str(i)]),dtype='<f8').reshape(161,10).copy(order='F')
        record=alt_result['rows'][i]['candidate'];checked(record)
        with np.load(record['path'],allow_pickle=False) as z:
            candidate={k:z[k].copy() for k in z.files}
        planned=core.absorb(parent,theta,mean,scale)
        if core.bank_identity(candidate)!=core.bank_identity(planned):
            raise ValueError('archived theta does not reproduce frozen R2 candidate')
        inputs['r2_candidate_'+str(i)]=record
        candidate_parity.append({'lambda_index':i,'all_13_tensors_match_absorption':True})
        add('R2_lambda_'+str(i)+'_theta128_TRAIN',baseline[train]+x@theta,y,'frozen_real_input')
    boundary=[]; by=[]
    def row(values,label): boundary.append(values);by.append(label)
    for label in range(10):
        row([0]*10,label)
        r=[0]*10;r[label]=2*GAP;row(r,label)
    for k in range(10):
        r=[-3*GAP]*10;r[0]=0
        for j in range(1,k+1):r[j]=GAP
        row(r,0)
    for label in [0,9]:
        for sign in [-1,1]:
            r=[-sign*LIMIT]*10;r[label]=sign*LIMIT;row(r,label)
    for sy,point in [(0,1),(0,3),(-1,0),(-3,0)]:
        r=[-3*GAP]*10;r[0]=sy;r[1]=point-GAP;row(r,0)
    for offset in [-1,0,1]:
        r=[-GAP]*10;r[0]=GAP;r[1]=offset;row(r,0)
    add('boundary',np.asarray(boundary,dtype=np.float64)/Q,by,'synthetic_boundary')
    rng=np.random.default_rng(20261230)
    random=rng.integers(-LIMIT,LIMIT+1,size=(256,10),dtype=np.int64)
    add('random256',random.astype(np.float64)/Q,np.arange(256)%10,'synthetic_fixed_seed')
    exhaustive=[];ey=[]
    for label in range(3):
        wrong=[j for j in range(3) if j!=label]
        for sy,p1,p2 in itertools.product(range(-2,3),repeat=3):
            r=[-3*GAP]*10;r[label]=sy;r[wrong[0]]=p1-GAP;r[wrong[1]]=p2-GAP
            exhaustive.append(r);ey.append(label)
    add('local_exhaustive375',np.asarray(exhaustive,dtype=np.float64)/Q,ey,'synthetic_exhaustive_subset')
    max_scores=np.resize(random,(819,10))
    add('maximum819',max_scores.astype(np.float64)/Q,np.arange(819)%10,'synthetic_maximum_batch')
    protocol={'schema':'hepta.wsp.native-margin-projection.p1','status':'FROZEN_BEFORE_NATIVE',
              'inputs':inputs,'cases':cases,'Q':Q,'score_abs_limit':LIMIT,'gap_integer':GAP,
              'float_max_abs_error_gate':6/Q+1e-11,'integer_stationarity_limit':5,
              'compiler_root':old['compiler_root'],'real_rows':5000,'real_native_calls':10,
              'synthetic_success_calls':5,'negative_native_calls':10,'total_native_calls':25,
              'negative_cases':['late_label_10','late_label_uint64max','late_score_positive','late_score_negative',
                                'short_scores','short_labels','short_destination','rows820','ABI_extent','ABI_alias'],
              'preparation_feature_passes':1,'preparation_full_model_forward_batches':1,
              'r2_candidate_bindings':candidate_parity,'r2_context':'four frozen theta128 diagnostic projection inputs; not trajectory replay',
              'theta_memory_layout':'Fortran order matching original triangular solve; all 13 absorbed tensors bit-identical',
              'fits':0,'test_reads':0,'model_publications':0,'new_selection':False,'all_input_machine_proof':False}
    save(ROOT/'PROTOCOL.private.json',protocol)
    print(json.dumps({'status':protocol['status'],'protocol':pin(ROOT/'PROTOCOL.private.json'),
                      'real_rows':5000,'synthetic_rows':sum(c['rows'] for c in cases if c['kind']!='frozen_real_input')}))

def exact_reference(scores,labels):
    result=[];maximum=0;active_hist=[0]*10
    for row,label in zip(scores,labels):
        s=[int(v) for v in row];label=int(label);wrong=[j for j in range(10) if j!=label]
        points=sorted([s[j]+GAP for j in wrong],reverse=True)
        for k in range(10):
            level=Fraction(s[label]+sum(points[:k]),k+1)
            if (k==0 or points[k-1]>level) and (k==9 or points[k]<=level):break
        else:raise AssertionError('no rational active set')
        active_hist[k]+=1; rounded=round(level)
        target=[rounded if j==label else min(s[j],rounded-GAP) for j in range(10)]
        dual=[s[j]-target[j] for j in wrong]
        slack=[target[label]-target[j]-GAP for j in wrong]
        defect=target[label]-s[label]-sum(dual)
        if min(slack)<0 or min(dual)<0 or any(a*b for a,b in zip(dual,slack)) or abs(defect)>5:
            raise AssertionError('integer KKT gate')
        maximum=max(maximum,abs(defect));result.append(target)
    return result,maximum,active_hist

def run(expected):
    import numpy as np
    raw=(ROOT/'PROTOCOL.private.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('protocol hash differs')
    p=json.loads(raw)
    for value in p['inputs'].values():checked(value)
    guard=module('p1_runtime_guard',p['inputs']['original_runtime_guard'])
    runner,runtime=guard.load_qualified_runtime(p['compiler_root'])
    original=module('p1_float_projection',p['inputs']['original_driver'])
    out=ROOT/'run_p1';out.mkdir(exist_ok=False)
    result={'schema':'hepta.wsp.native-margin-projection-result.p1','status':'FAILED_OR_PARTIAL',
            'protocol_sha256':expected,'runtime_identity':runtime,'cases':[],'native_calls':0,
            'successful_native_calls':0,'refused_native_calls':0,'real_rows':0,'synthetic_rows':0,
            'fits':0,'test_reads':0,'new_selection':False,'checkpoint_writes':0,'production_changes':0}
    log=(out/'OPERATIONS.private.jsonl').open('x'); started,cpu=time.monotonic(),time.process_time()
    def invoke(fn,name,s,l,d,n,expected_status=1,alias=False):
        cid=result['native_calls'];raws=[s,l,d];before=[b'\xa7'*32+x+b'\x5e'*32 for x in raws]
        owners=[(ctypes.c_ubyte*len(v)).from_buffer_copy(v) for v in before]
        args=[]
        for owner,raw_value in zip(owners,raws):args += [ctypes.addressof(owner)+32,len(raw_value)]
        if alias:args[4]=args[0]
        stem=out/('call_%03d'%cid);stem.mkdir(exist_ok=False)
        for i,b in enumerate(before):save(stem/('owner_%d.before.bin'%i),b)
        event={'call':cid,'name':name,'rows':n,'view_bytes':list(map(len,raws)),'expected_return':expected_status,'alias_test':alias}
        log.write(json.dumps(dict(event,phase='dispatch'))+'\n');log.flush();os.fsync(log.fileno())
        t,c=time.monotonic(),time.process_time();returned=int(fn(*args,n));elapsed=time.monotonic()-t;cpu_call=time.process_time()-c
        after=[bytes(owner) for owner in owners];result['native_calls']+=1
        for i,b in enumerate(after):save(stem/('owner_%d.after.bin'%i),b)
        good=after[:2]==before[:2] and after[2][:32]==before[2][:32] and after[2][-32:]==before[2][-32:]
        if returned!=1:good=good and after==before
        receipt=dict(event,returned=returned,abi_status=returned>>32,core_status=returned&0xffffffff,
                     full_owner_checks_passed=good,wall_seconds=elapsed,cpu_seconds=cpu_call,
                     output_sha256=sha(after[2][32:32+len(d)]),native_call=True)
        save(stem/'RECEIPT.private.json',receipt);log.write(json.dumps(dict(receipt,phase='returned'))+'\n');log.flush();os.fsync(log.fileno())
        if returned!=expected_status or not good:raise AssertionError('native return or complete owner gate failed: '+name)
        result['successful_native_calls' if returned==1 else 'refused_native_calls']+=1
        return after[2][32:32+len(d)],receipt
    try:
        elf=checked(p['inputs']['elf']);sig={ENTRY:{'abi':runner.BUFFER_PROFILE,'params':PARAMS,'returns':['u32']}}
        with runner._sealed_native_functions(elf,sig) as native:
            fn=native[ENTRY]
            for case in p['cases']:
                scores=np.frombuffer(checked(case['scores']),dtype='<i8').reshape(-1,10)
                labels=np.frombuffer(checked(case['labels']),dtype='<u8')
                f64=np.frombuffer(checked(case['scores_f64']),dtype='<f8').reshape(-1,10)
                chunks=[];receipts=[]
                for start in range(0,len(scores),MAX_ROWS):
                    stop=min(start+MAX_ROWS,len(scores));s=scores[start:stop].tobytes();l=labels[start:stop].tobytes()
                    value,receipt=invoke(fn,case['name']+'_'+str(start),s,l,b'\xd3'*len(s),stop-start)
                    chunks.append(value);receipts.append(receipt)
                actual_raw=b''.join(chunks);actual=np.frombuffer(actual_raw,dtype='<i8').reshape(-1,10)
                save(out/(case['name']+'.actual.private.i64le'),actual_raw)
                expected_rows,kkt,hist=exact_reference(scores,labels)
                expect=np.asarray(expected_rows,dtype='<i8')
                save(out/(case['name']+'.reference.private.i64le'),expect.tobytes())
                if not np.array_equal(actual,expect):raise AssertionError('independent rational reference differs')
                if case['kind']=='frozen_real_input':
                    delta,float_kkt=original.project_targets(f64,labels.astype(np.int64),np)
                    target=f64+delta;err=float(np.max(np.abs(actual.astype(np.float64)/Q-target)))
                    if err>p['float_max_abs_error_gate']:raise AssertionError('FP64 projection alignment gate failed')
                    save(out/(case['name']+'.FP64.reference.private.f64le'),target.astype('<f8').tobytes())
                    result['real_rows']+=len(scores)
                else:err=None;float_kkt=None;result['synthetic_rows']+=len(scores)
                result['cases'].append({'name':case['name'],'kind':case['kind'],'rows':len(scores),
                    'native_calls':len(receipts),'exact_output_words_match':True,'max_integer_KKT_stationarity':kkt,
                    'active_count_histogram':hist,'FP64_max_abs_error':err,'FP64_KKT':float_kkt,
                    'input_abs_max_real':float(np.max(np.abs(f64))),'output_sha256':sha(actual_raw)})
            invoke(fn,'empty',b'',b'',b'',0)
            base=np.zeros((819,10),dtype='<i8');labs=np.arange(819,dtype='<u8')%10
            for name,value in [('late_label_10',10),('late_label_uint64max',2**64-1)]:
                bad=labs.copy();bad[-1]=value
                invoke(fn,name,base.tobytes(),bad.tobytes(),b'\xd3'*base.nbytes,819,3)
            for name,value in [('late_score_positive',LIMIT+1),('late_score_negative',-LIMIT-1)]:
                bad=base.copy();bad[-1,-1]=value
                invoke(fn,name,bad.tobytes(),labs.tobytes(),b'\xd3'*base.nbytes,819,4)
            s,l,d=b'\0'*80,b'\0'*8,b'\xd3'*80
            invoke(fn,'short_scores',s[:-1],l,d,1,2);invoke(fn,'short_labels',s,l[:-1],d,1,2)
            invoke(fn,'short_destination',s,l,d[:-1],1,2);invoke(fn,'rows820',b'',b'',b'',820,2)
            invoke(fn,'ABI_extent',b'\0'*65537,b'',b'',0,1<<32)
            invoke(fn,'ABI_alias',s,l,d,1,4<<32,alias=True)
        if result['native_calls']!=p['total_native_calls'] or result['real_rows']!=p['real_rows']:
            raise AssertionError('frozen counts differ')
        for value in p['inputs'].values():checked(value)
        result.update(status='PASS',frozen_inputs_unchanged=True,
                      complete_loop_native=False,all_input_machine_proof=False,
                      max_real_FP64_abs_error=max(c['FP64_max_abs_error'] or 0 for c in result['cases']))
    except BaseException as e:
        result['error']=repr(e);raise
    finally:
        result.update(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu)
        save(out/'RESULT.private.json',result);log.close()
    print(json.dumps({k:result[k] for k in ['status','native_calls','successful_native_calls','refused_native_calls','real_rows','synthetic_rows','max_real_FP64_abs_error','wall_seconds','cpu_seconds']}))

if __name__=='__main__':
    if not all(os.environ.get(k)=='1' for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']):
        raise ValueError('single-thread environment required')
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','run']);parser.add_argument('--protocol-sha256')
    args=parser.parse_args();signal.alarm(120)
    prepare() if args.stage=='prepare' else run(args.protocol_sha256)
