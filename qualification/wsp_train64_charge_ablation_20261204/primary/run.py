"""Three frozen, full-network charge-path edits on original TRAIN only."""
from collections import defaultdict
from fractions import Fraction as F
import copy
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
FEATURES = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
READER_ROOT = Path('/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1')
BINARY = READER_ROOT/'target/release/fit53-fixed-reference-native-reader'
BINARY_SHA = '136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf'
IMPLEMENTATION = '67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b'
MODEL_SHA = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
REFERENCE_SHA = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
PROFILE = 'hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1'
VARIANTS = ['zero_charge','mean_anchor_zero','mean_anchor_half']


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encoded(v):
    return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def pin(p):
    b=p.read_bytes()
    return {'path':str(p),'bytes':len(b),'sha256':sha(b)}


def save(p,v):
    b=(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with p.open('xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    return pin(p)


def floats(s):
    b=bytes.fromhex(s)
    return list(struct.unpack('<'+'d'*(len(b)//8),b))


def flat(model):
    n=model['network']
    return [x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']


def words(model):
    return [struct.pack('<d',x).hex() for x in flat(model)]


def child_cpu():
    c=resource.getrusage(resource.RUSAGE_CHILDREN)
    return c.ru_utime+c.ru_stime


def frozen_inputs():
    entries=[]
    for p in [FEATURES/'artifacts/TRAINED_MODEL.json',FEATURES/'artifacts/ENVIRONMENT_REFERENCE.json',
              FEATURES/'extraction/RESULT.json',FEATURES/'extraction/EXECUTION_FREEZE.json',
              READER_ROOT/'COMPILED_SOURCE_MANIFEST_V1.json',BINARY]:
        entries.append(pin(p))
    build=json.loads((READER_ROOT/'COMPILED_SOURCE_MANIFEST_V1.json').read_text())
    for e in build['files']:
        p=READER_ROOT/e['path'];x=pin(p);assert x['sha256']==e['sha256'];entries.append(x)
    extraction=json.loads((FEATURES/'extraction/RESULT.json').read_text())
    assert extraction['status']=='PASS' and extraction['rows']==29215
    for call in extraction['calls']:
        e=call['response'];assert pin(Path(e['path']))==e;entries.append(e)
    for i in range(64):entries.append(pin(FEATURES/f'artifacts/TRAIN64_PUBLIC/train_fit53_{i:04d}_PUBLIC.json'))
    assert pin(BINARY)['sha256']==BINARY_SHA
    assert pin(FEATURES/'artifacts/TRAINED_MODEL.json')['sha256']==MODEL_SHA
    assert pin(FEATURES/'artifacts/ENVIRONMENT_REFERENCE.json')['sha256']==REFERENCE_SHA
    return entries


def prepare():
    start=time.perf_counter()
    inputs=frozen_inputs()
    source=[pin(ROOT/name) for name in ['run.py','PLAN.md']]
    model=json.loads((FEATURES/'artifacts/TRAINED_MODEL.json').read_text())
    charge_sum=F(0);states=0
    for i in range(0,64,2):
        with gzip.open(FEATURES/f'extraction/{i:02d}.response.json.gz','rt') as f:r=json.load(f)
        for world in r['worlds']:
            for row in world['rows']:
                c=floats(row['feature_public_f64_le_hex'])[3]
                assert struct.pack('<d',c)==struct.pack('<d',row['state']['charges'])
                charge_sum+=F.from_float(c);states+=1
    assert states==29215
    mean=charge_sum/states;anchor=float(mean)
    out=ROOT/'candidates';out.mkdir(mode=0o700)
    entries=[]
    before=flat(model);before_words=words(model)
    for label in VARIANTS:
        candidate=copy.deepcopy(model)
        for j in range(48):
            w=model['network']['w1'][j][3];b=model['network']['b1'][j]
            if label=='zero_charge':new_w=0.;new_b=b
            elif label=='mean_anchor_zero':new_w=0.;new_b=b+w*anchor
            else:new_w=w/2.;new_b=b+(w/2.)*anchor
            candidate['network']['w1'][j][3]=new_w
            candidate['network']['b1'][j]=new_b
        check=copy.deepcopy(candidate);check['network']=model['network'];assert check==model
        after=flat(candidate);after_words=words(candidate)
        changed=[i for i,(x,y) in enumerate(zip(before_words,after_words)) if x!=y]
        allowed={85*j+3 for j in range(48)}|set(range(4080,4128))
        assert set(changed)<=allowed and len(after)==4324
        assert all(math.isfinite(x) and abs(x)<=1e6 for x in after)
        raw=encoded(candidate);p=out/(label+'.json')
        with p.open('xb') as f:f.write(raw)
        diff=[abs(F.from_float(a)-F.from_float(b)) for a,b in zip(after,before)]
        entries.append({'label':label,'candidate':pin(p),'changed_indices':changed,'changed_words':len(changed),
                        'l1_exact':str(sum(diff)),'linf_exact':str(max(diff)),'l1_display':float(sum(diff)),
                        'linf_display':float(max(diff))})
    plan={'schema':'hepta.train64.charge-path-freeze.v1','inputs':inputs,'sources':source,'candidates':entries,
          'anchor_exact_mean':str(mean),'anchor_f64':anchor,'anchor_f64_le_hex':struct.pack('<d',anchor).hex(),
          'states':states,'variants':VARIANTS,'model_calls':96,'new_draws':0,'optimizer_calls':0,
          'owner_calls':0,'fresh64_accessed':False,'limits':{'cpu_seconds':120,'wall_seconds':180,'memory_bytes':1073741824,'threads':1},
          'prepare_wall_seconds':time.perf_counter()-start}
    print(json.dumps({'status':'FROZEN','plan':save(ROOT/'EXECUTION_FREEZE.json',plan),'variants':entries,'anchor_f64':anchor}))


def group_diagnostics(rows):
    groups=defaultdict(list)
    for row in rows:
        state=dict(row['state']);state.pop('charges')
        groups[json.dumps(state,sort_keys=True,separators=(',',':'))].append(row)
    result={'variant_groups':0,'before_action_inconsistent':0,'after_action_inconsistent':0,
            'before_terminal_inconsistent':0,'after_terminal_inconsistent':0,'after_scores_nonidentical':0}
    details=[]
    for members in groups.values():
        if len(members)<=1:continue
        result['variant_groups']+=1
        before={x['baseline_action'] for x in members};after={x['candidate_action'] for x in members}
        tb=[];ta=[]
        for row in members:
            old=floats(row['baseline_scores_f64_le_hex']);new=floats(row['candidate_scores_f64_le_hex'])
            legal=[a for a in (0,4,5) if row['legal'][a]]
            tb.append(max(legal,key=lambda a:(old[a],-a)));ta.append(max(legal,key=lambda a:(new[a],-a)))
        result['before_action_inconsistent']+=int(len(before)>1)
        result['after_action_inconsistent']+=int(len(after)>1)
        result['before_terminal_inconsistent']+=int(len(set(tb))>1)
        result['after_terminal_inconsistent']+=int(len(set(ta))>1)
        n=len({r['candidate_scores_f64_le_hex'] for r in members})
        result['after_scores_nonidentical']+=int(n>1)
        if len(before)>1 or len(after)>1 or len(set(tb))>1 or len(set(ta))>1:
            details.append({'states':[x['native_state_index'] for x in members],'before_actions':sorted(before),
                            'after_actions':sorted(after),'before_terminals':sorted(set(tb)),
                            'after_terminals':sorted(set(ta)),'distinct_after_score_words':n})
    return result,details


def run():
    raw=(ROOT/'EXECUTION_FREEZE.json').read_bytes();plan=json.loads(raw)
    for p in plan['inputs']+plan['sources']+[x['candidate'] for x in plan['candidates']]:assert pin(Path(p['path']))==p
    original=(FEATURES/'artifacts/TRAINED_MODEL.json').read_text()
    reference=(FEATURES/'artifacts/ENVIRONMENT_REFERENCE.json').read_text()
    worlds=[]
    for i in range(64):
        p=FEATURES/f'artifacts/TRAIN64_PUBLIC/train_fit53_{i:04d}_PUBLIC.json'
        worlds.append({'public_json':p.read_text(),'expected_public_sha256':sha(p.read_bytes())})
    out=ROOT/'output';out.mkdir(mode=0o700)
    start,cpu,child=time.perf_counter(),time.process_time(),child_cpu()
    result={'schema':'hepta.train64.charge-path-ablation.v1','status':'RUNNING','freeze_sha256':sha(raw),
            'model_calls':0,'new_draws':0,'optimizer_calls':0,'owner_calls':0,'fresh64_accessed':False,'models':{}}
    try:
        for entry in plan['candidates']:
            label=entry['label'];candidate=Path(entry['candidate']['path']).read_text()
            directory=out/label;directory.mkdir()
            rows_out=[];calls=[];diag_total=defaultdict(int);details=[]
            for i in range(0,64,2):
                assert time.perf_counter()-start<180 and time.process_time()-cpu+child_cpu()-child<120
                request={'profile':PROFILE,'expected_implementation_sha256':IMPLEMENTATION,
                    'original_json':original,'expected_original_sha256':MODEL_SHA,'candidate_json':candidate,
                    'expected_candidate_sha256':entry['candidate']['sha256'],
                    'environment_reference_json':reference,'expected_environment_reference_sha256':REFERENCE_SHA,
                    'worlds':worlds[i:i+2]}
                request_raw=encoded(request);req=directory/f'{i:02d}.request.json.gz'
                with req.open('xb') as f:f.write(gzip.compress(request_raw,compresslevel=4,mtime=0))
                then=time.perf_counter()
                proc=subprocess.run([str(BINARY)],input=request_raw,capture_output=True,timeout=35)
                result['model_calls']+=1
                stderr=directory/f'{i:02d}.stderr';stderr.write_bytes(proc.stderr)
                res=directory/f'{i:02d}.response.json.gz'
                with res.open('xb') as f:f.write(gzip.compress(proc.stdout,compresslevel=4,mtime=0))
                assert proc.returncode==0,(label,i,proc.returncode,proc.stderr[:1000])
                response=json.loads(proc.stdout)
                assert response['request_sha256']==sha(request_raw)
                assert response['original_sha256']==MODEL_SHA and response['candidate_sha256']==entry['candidate']['sha256']
                assert response['environment_reference_sha256']==REFERENCE_SHA
                assert response['source_identity']['implementation_sha256']==IMPLEMENTATION
                assert response['quality']['complete_requested_cohort_evaluated']
                with gzip.open(FEATURES/f'extraction/{i:02d}.response.json.gz','rt') as f:old=json.load(f)
                for k,(world,previous,quality) in enumerate(zip(response['worlds'],old['worlds'],response['quality']['worlds'])):
                    assert world['public_sha256']==worlds[i+k]['expected_public_sha256']
                    assert world['environment_graph_sha256']==previous['environment_graph_sha256']==quality['environment_graph_sha256']
                    assert len(world['rows'])==len(previous['rows'])==quality['states_enumerated']
                    for a,b in zip(world['rows'],previous['rows']):
                        for field in ['native_state_index','state','legal','baseline_action','baseline_scores_f64_le_hex',
                                      'reference_endpoint_f64_le_hex','branches']:assert a[field]==b[field],field
                    diagnostics,detail=group_diagnostics(world['rows'])
                    if label!='mean_anchor_half':assert diagnostics['after_action_inconsistent']==0 and diagnostics['after_terminal_inconsistent']==0
                    for key,v in diagnostics.items():diag_total[key]+=v
                    details.append({'ordinal':i+k,'diagnostics':diagnostics,'groups':detail})
                    rows_out.append({'ordinal':i+k,'quality':quality,'diagnostics':diagnostics})
                calls.append({'ordinals':[i,i+1],'request':pin(req),'response':pin(res),'stderr':pin(stderr),
                              'raw_request_sha256':sha(request_raw),'raw_response_sha256':sha(proc.stdout),
                              'wall_seconds':time.perf_counter()-then,'native_wall_seconds':response['wall_seconds']})
            assert len(rows_out)==64
            lo=sum(F.from_float(x['quality']['root_gross_gain']['lo']) for x in rows_out)/64
            hi=sum(F.from_float(x['quality']['root_gross_gain']['hi']) for x in rows_out)/64
            summary={'mean_root_gain':{'lo':str(lo),'hi':str(hi),'display':[float(lo),float(hi)]},
                'negative_roots':sum(x['quality']['root_gross_gain']['hi']<0 for x in rows_out),
                'nonnegative_roots':sum(x['quality']['root_gross_gain']['lo']>=0 for x in rows_out),
                'states':sum(x['quality']['states_checked'] for x in rows_out),
                'negative_states':sum(x['quality']['certified_negative_states'] for x in rows_out),
                'unresolved_states':sum(x['quality']['unresolved_states'] for x in rows_out),
                'changed_actions':sum(x['quality']['changed_actions'] for x in rows_out),
                'all_state_retention':all(x['quality']['all_state_gross_noninferiority'] for x in rows_out),
                'diagnostics':dict(diag_total)}
            result['models'][label]={'edit':entry,'summary':summary,'worlds':rows_out,'calls':calls,
                                    'groups':save(directory/'CHARGE_GROUPS.json',details)}
            print(json.dumps({'completed':label,'summary':summary}),flush=True)
        assert result['model_calls']==96
        result['status']='COMPLETED'
        result['inputs_unchanged']=all(pin(Path(p['path']))==p for p in plan['inputs']+plan['sources'])
        assert result['inputs_unchanged']
    except BaseException as error:
        import traceback
        result['status']='FAIL';result['error']=repr(error);result['traceback']=traceback.format_exc()
    result['wall_seconds']=time.perf_counter()-start;result['parent_cpu_seconds']=time.process_time()-cpu
    result['child_cpu_seconds']=child_cpu()-child
    result['maximum_parent_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    receipt=save(out/'RESULT.json',result)
    print(json.dumps({'receipt':receipt,'status':result['status'],'model_calls':result['model_calls'],
                     'wall_seconds':result['wall_seconds'],'error':result.get('error')},sort_keys=True))
    if result['status']=='FAIL':raise SystemExit(2)


if __name__=='__main__':
    {'prepare':prepare,'run':run}[sys.argv[1]]()
