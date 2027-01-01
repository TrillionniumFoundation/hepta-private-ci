"""One fixed saved512 readout comparison; preparation must never run this module.
No fit, encoder, neural-tail, Actor, DP, native loading, or production mutation.
The stored new F64 matrix consumes actual prior native-returned integers.
"""
from __future__ import annotations
import os
import sys
import time
import signal
import resource
GUARD_START=time.monotonic_ns()
CPU_START=time.process_time_ns()
resource.setrlimit(resource.RLIMIT_CPU,(10,10))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024*1024,2*1024*1024))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
def alarm_handler(_sig,_frame):
    raise TimeoutError('GUARDED_WALL_LIMIT_20_SECONDS')
signal.signal(signal.SIGALRM,alarm_handler)
signal.alarm(20)
if hasattr(os,'sched_getaffinity'):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})

import argparse
import gzip
import hashlib
import json
import math
import platform
import struct
import traceback
from contextlib import ExitStack
from fractions import Fraction as F
from pathlib import Path


K=7
GRID=1<<23
DENOM=GRID*GRID
EPS=F(1,GRID)
ALPHA=F(GRID-7,GRID)
MAX_OUTPUT=2*1024*1024
ORDINARY_OUTPUT_CAP=MAX_OUTPUT-128*1024
MAX_DECOMPRESSED=8*1024*1024
COUNTS={}
PHASES=[]
RESERVED=0
WRITES=[]
ENV_KEYS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
          'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','CUDA_VISIBLE_DEVICES',
          'HIP_VISIBLE_DEVICES','ROCR_VISIBLE_DEVICES')
EXPECTED_COUNTS={
    'new_seven_class_matrix_applications':512,
    'new_F64_dot_products':3584,
    'new_F64_dot_multiply_terms':25088,
    'new_output_normalization_divisions':3584,
    'new_Fraction_affine_components':3584,
    'exact_input_normalization_rows':512,
    'exact_input_normalization_divisions':3584,
    'Fraction_to_F64_input_conversions':3584,
    'native_fixture_observations_rechecked':62,
    'actual_native_matrix_words_consumed':49,
    'new_matrix_F64_words_read_back':49,
    'old_exact_matrix_applications':0,
    'new_exact_matrix_applications':0,
    'old_F64_matrix_applications':0,
    'native_calls':0,
    'model_forward_calls':0,
    'encoder_calls':0,
    'optimizer_steps':0,
    'new_worlds':0,
}
for key in EXPECTED_COUNTS: COUNTS[key]=0

def count(key,n=1):
    COUNTS[key]=COUNTS.get(key,0)+n

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def jb(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,
                       separators=(',',':'),allow_nan=False)+'\n').encode()

def write(out,name,raw,final=False):
    """Logical aggregate reservation before each write; no overwrite."""
    global RESERVED
    assert '/' not in name and name not in ('','.','..')
    limit=MAX_OUTPUT if final else ORDINARY_OUTPUT_CAP
    assert len(raw)<=MAX_OUTPUT and RESERVED+len(raw)<=limit,'OUTPUT_BYTE_RESERVATION'
    if final: assert len(raw)<=65536,'FINAL_RECORD_SIZE'
    RESERVED+=len(raw)
    path=out/name
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    WRITES.append({'path':name,'bytes':len(raw),'sha256':sha(raw)})
    return raw

def snap():
    return {'guarded_wall_ns':time.monotonic_ns()-GUARD_START,
            'cpu_ns_since_guard':time.process_time_ns()-CPU_START,
            'process_cpu_ns':time.process_time_ns(),
            'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'counts':dict(sorted(COUNTS.items()))}

def mark(name):
    PHASES.append({'phase':name,**snap()})

def fraction(v):
    return F(*v.as_integer_ratio())

def qrecord(q):
    assert isinstance(q,F)
    assert max(q.numerator.bit_length(),q.denominator.bit_length())<=11000
    return str(q)

def exact(value):
    assert isinstance(value,str) and len(value)<=8000
    q=F(value)
    qrecord(q)
    return q

def fsum(values):
    values=list(values);count('fsum_calls');count('fsum_input_terms',len(values))
    return math.fsum(values)

def dot(x,y):
    assert len(x)==len(y)==K
    count('new_F64_dot_multiply_terms',K);count('new_F64_dot_products')
    return fsum(a*b for a,b in zip(x,y))

def argmax(q):
    return max(range(K),key=lambda k:q[k])

def bitset(q):
    maximum=max(q)
    return sum(1<<k for k in range(K) if q[k]==maximum)

def profile():
    """Read interpreter/images/fds only; no arrays, normalization or fitting."""
    paths={str(Path(sys.executable).resolve())}
    for line in Path('/proc/self/maps').read_text().splitlines():
        parts=line.split(None,5)
        if len(parts)==6 and parts[5].startswith('/'):
            path=parts[5]
            assert not path.endswith(' (deleted)'),'DELETED_MAPPED_IMAGE'
            paths.add(str(Path(path).resolve()))
    images=[];total=0
    for name in sorted(paths):
        p=Path(name);size=p.stat().st_size;total+=size
        assert total<=64*1024*1024,'NUMERIC_IMAGE_READ_CAP'
        h=hashlib.sha256()
        with p.open('rb') as f:
            while chunk:=f.read(65536):h.update(chunk)
        images.append({'path':name,'bytes':size,'sha256':h.hexdigest()})
    fds=[]
    for p in sorted(Path('/proc/self/fd').iterdir(),key=lambda p:int(p.name)):
        try:target=os.readlink(p)
        except FileNotFoundError:continue
        fds.append({'fd':int(p.name),'target':target})
    assert not any(any(s in x['target'] for s in ('/dev/kfd','/dev/dri/','/dev/nvidia')) for x in fds),'DEVICE_FD_OPEN'
    assert sys.float_info.radix==2 and sys.float_info.mant_dig==53
    stable={'schema':'hepta-simplex-stdlib-numeric-profile-v1','python':sys.version,
            'executable':str(Path(sys.executable).resolve()),'machine':platform.machine(),
            'platform':sys.platform,'byteorder':sys.byteorder,
            'float_info':list(sys.float_info),'int_info':list(sys.int_info),
            'pinned_affinity':sorted(os.sched_getaffinity(0)),
            'environment':{k:os.environ.get(k) for k in ENV_KEYS},
            'isolated':sys.flags.isolated,'no_site':sys.flags.no_site,
            'numeric_images':images,'numeric_image_bytes':total,
            'external_numeric_packages':[],
            'float_order':'explicit Python scalar products and math.fsum; no BLAS/FMA API',
            'Fraction_scope':'exact raw F32 normalization and feasible dyadic matrices'}
    return {'stable':stable,'stable_sha256':sha(jb(stable)),'open_fds':fds,
            'home':str(Path.home()),'guard_snapshot':snap()}

def normalize_input(raw):
    vals=list(struct.unpack('<7f',raw))
    assert all(math.isfinite(x) and 0<=x<=1 for x in vals)
    r=[fraction(x) for x in vals];s=sum(r,F());assert s>0
    p=[x/s for x in r];assert sum(p,F())==1
    count('exact_input_normalization_rows');count('exact_input_normalization_divisions',K)
    pf=[float(x) for x in p];count('Fraction_to_F64_input_conversions',K)
    return p,pf,{'raw_sum_exact':qrecord(s),
                 'F64_normalized_sum_exact':qrecord(sum(map(fraction,pf),F())),
                 'normalization':'exact raw F32 rational division, then separately rounded binary64 components'}

def metrics(q,y):
    assert len(q)==K and all(math.isfinite(v) and 0<=v<=1 for v in q)
    pred=argmax(q)
    return {'brier':fsum((q[k]-(k==y))**2 for k in range(K)),
            'nll':-math.log(q[y]) if q[y]>0 else None,
            'nll_infinite':q[y]==0,'prediction':pred,'hit':pred==y}

def load_jsonl_gz(raw):
    decoded=gzip.decompress(raw)
    assert len(decoded)<=MAX_DECOMPRESSED
    lines=decoded.splitlines()
    assert len(lines)==512 and all(lines)
    records=[json.loads(line) for line in lines]
    assert [r['row'] for r in records]==list(range(512))
    return records

def checked_inputs(root,p):
    loaded={}
    for key,r in p['inputs'].items():
        path=(root/r['path']).resolve(strict=True)
        assert path.is_relative_to(root.resolve()) and not (root/r['path']).is_symlink()
        raw=path.read_bytes()
        assert len(raw)==r['bytes'] and sha(raw)==r['sha256'],('INPUT_IDENTITY',key)
        loaded[key]=raw
    assert len(loaded)==p['input_count']
    assert sum(map(len,loaded.values()))==p['input_bytes']
    return loaded

def native_numerators(d,p,parent_words):
    """Consume retained actual native returns; never dlopen or execute HIA."""
    core_sha=sha(d['native_core'])
    elf_sha=sha(d['native_elf'])
    obj_sha=sha(d['native_object'])
    build=json.loads(d['native_build'])
    ev=json.loads(d['native_evaluation'])
    cv=json.loads(d['native_core_verification'])
    nv=json.loads(d['native_verification'])
    ms=json.loads(d['native_measurements'])
    work=json.loads(d['native_workload'])
    wm=json.loads(d['native_workload_map'])
    assert build['core_sha256']==core_sha and build['candidate']['sha256']==core_sha
    assert build['native_artifact']['sha256']==elf_sha
    assert build['native_build']['artifact_sha256']==elf_sha
    assert build['object_sha256']==obj_sha and build['object_artifact']['sha256']==obj_sha
    assert cv['candidate_core_sha256']==core_sha==nv['candidate_core_sha256']
    for receipt,wanted in [(cv,{'core_admission','behavior_equivalence'}),
                           (nv,{'encoding_check','lowering_refinement'})]:
        assert {c['claim'] for c in receipt['checks']}==wanted
        assert all(c['status']=='proved' for c in receipt['checks'])
        assert all(c['subject']['candidate_core_sha256']==core_sha for c in receipt['checks'])
    for check in nv['checks']:
        assert check['subject']['native_artifact']['sha256']==elf_sha
        assert check['subject']['build_receipt']['sha256']==sha(d['native_build'])
    assert ev['candidate_core_sha256']==core_sha==ev['baseline_core_sha256']
    assert ev['candidate_artifact']['sha256']==elf_sha==ev['baseline_artifact']['sha256']
    assert ev['build_receipt']['sha256']==sha(d['native_build'])
    assert ev['measurements']['sha256']==sha(d['native_measurements'])
    assert ev['adopted'] is False and ev['report_complete'] is True
    assert ev['termination_confirmed'] is True and ev['planned_workload_complete'] is True
    assert ev['net_optimization_benefit_proved'] is False
    assert {r['sha256'] for r in ev['verification_receipts']}=={
        sha(d['native_core_verification']),sha(d['native_verification'])}
    assert ms['candidate_artifact']['sha256']==elf_sha
    assert ms['planned_workload_complete'] is True and ms['planned_cases']==62
    assert ms['workload']['sha256']==sha(d['native_workload'])
    assert len(ms['observations'])==62==len(work['cases'])
    assert work['repetitions']==1 and work['warmup_iterations']==0
    for arm in ('baseline','candidate'):
        run=ms['native_runs'][arm]['normal']
        assert run['termination_confirmed'] is True and run['returncode']==0
        assert run['report']['artifact_sha256']==elf_sha
        assert run['report']['complete'] is True
        assert run['report']['completed_cases']==62==run['report']['measured_calls']
        assert len(run['report']['observations'])==62
    all_n=[]
    for i,(obs,case) in enumerate(zip(ms['observations'],work['cases'])):
        assert obs['index']==i and obs['function']=='wsp_uniform_floor_word_v1'
        assert case['function']==obs['function'] and case['arguments']==obs['arguments']
        assert len(obs['arguments'])==1 and type(obs['arguments'][0]) is int
        m=obs['arguments'][0];assert 0<=m<2**32
        expected=GRID+(GRID-7)*m if m<=GRID else DENOM
        assert case['expected']=={'status':'returned','values':[expected]}
        for arm in ('baseline','candidate'):
            for kind in ('native','vm'):
                got=obs[arm+'_'+kind]
                assert got['status']=='returned' and got['values']==[expected]
                assert type(got['values'][0]) is int
                if kind=='native': assert got['mismatch'] is False
            assert ms['native_runs'][arm]['normal']['report']['observations'][i]==obs[arm+'_native']
        all_n.append(obs['candidate_native']['values'][0])
        count('native_fixture_observations_rechecked')
    assert wm['matrix_case_offset']==13 and wm['matrix_cases']==49
    assert wm['grid_M']==GRID and wm['sentinel']==DENOM
    assert wm['source_grid_shape']==[7,7] and wm['source_grid_order']=='row-major'
    assert wm['source_grid_sha256']==sha(parent_words)
    integers=[]
    for v in struct.unpack('<49f',parent_words):
        value=fraction(v)*GRID
        assert value.denominator==1 and 0<=value<=GRID
        integers.append(int(value))
    assert wm['source_grid_integers_row_major']==integers
    assert [o['arguments'][0] for o in ms['observations'][13:]]==integers
    assert all(sum(integers[k*K+l] for k in range(K))==GRID for l in range(K))
    n=all_n[13:]
    assert all(type(v) is int and GRID<=v<=DENOM-6*GRID for v in n)
    assert n==[GRID+(GRID-7)*m for m in integers]
    assert all(sum(n[k*K+l] for k in range(K))==DENOM for l in range(K))
    count('actual_native_matrix_words_consumed',49)
    return n,integers,{'candidate_core_sha256':core_sha,'native_elf_sha256':elf_sha,
        'native_object_sha256':obj_sha,'measurements_sha256':sha(d['native_measurements']),
        'source_hia_sha256':sha(d['native_hia_source']),
        'matrix_case_offset':13,'actual_numerators_row_major':n,
        'native_execution_repeated':False,'native_proof_scope':'retained conditional scalar proof only',
        'NDU_benefit_or_adoption':False}

def safetensor(words):
    header={'price_readout.matrix':{'dtype':'F64','shape':[7,7],'data_offsets':[0,392]},
            '__metadata__':{'schema':'hepta.research.uniform-affine-readout.v1',
                            'production_admission':'NONE',
                            'integer_denominator':str(DENOM)}}
    raw=json.dumps(header,sort_keys=True,separators=(',',':')).encode()
    raw+=b' '*((-len(raw))%8)
    return struct.pack('<Q',len(raw))+raw+words

def summarize(records,exact_values):
    result={}
    for group,lo,hi in [('train32',0,32),('exposed480',32,512),('all512',0,512)]:
        part=records[lo:hi];n=len(part)
        item={'n':n,'label_counts':[sum(r['target']==k for r in part) for k in range(K)]}
        for name in ('old_saved_F64','new_F64'):
            mm=[r[name] for r in part]
            item[name]={'hits':sum(m['hit'] for m in mm),
                'mean_brier':fsum(m['brier'] for m in mm)/n,
                'nll_infinite_rows':sum(m['nll_infinite'] for m in mm),
                'mean_nll':fsum(m['nll'] for m in mm)/n if all(m['nll'] is not None for m in mm) else None,
                'prediction_counts':[sum(m['prediction']==k for m in mm) for k in range(K)]}
        be=exact_values[lo:hi]
        item['new_ideal']={'hits':sum(r['ideal_new_prediction']==r['target'] for r in part),
            'mean_brier_from_exact_rows_rounded_F64':fsum(float(v) for v in be)/n,
            'Brier_aggregate_semantics':'each row exact Brier converted to F64, math.fsum, then divide; no exact aggregate claim',
            'nll_infinite_rows':0,
            'nll_semantics':'each exact target probability is positive; log is not claimed exact'}
        item['published_F64_prediction_changes']=sum(r['old_saved_F64']['prediction']!=r['new_F64']['prediction'] for r in part)
        item['new_F64_vs_new_ideal_argmax_differences']=sum(r['new_F64']['prediction']!=r['ideal_new_prediction'] for r in part)
        result[group]=item
    return result

def scientific(root,p,out):
    assert p['status']=='FROZEN_APPROVED_ONCE','NOT_AUTHORIZED'
    assert p['source_sha256']==sha(Path(__file__).read_bytes())
    assert p['grid_M']==GRID and p['epsilon_exact']=='1/8388608'
    assert p['expected_counts']==EXPECTED_COUNTS
    before=profile()
    assert before['stable_sha256']==p['numeric_profile_stable_sha256'],'NUMERIC_PROFILE_CHANGED'
    write(out,'NUMERIC_PROFILE_BEFORE.json',jb(before));mark('profile_bound')
    d=checked_inputs(root,p)
    old_before=json.loads(d['old_profile_before'])
    old_after=json.loads(d['old_profile_after'])
    assert old_before['stable']==before['stable']==old_after['stable']
    assert old_before['stable_sha256']==before['stable_sha256']==old_after['stable_sha256']
    old_protocol=json.loads(d['old_protocol'])
    assert old_protocol['source_sha256']==sha(d['original_source'])
    assert old_protocol['status']=='FROZEN_APPROVED_ONCE'
    old_result=json.loads(d['old_result'])
    assert old_result['source_sha256']==sha(d['original_source'])
    assert old_result['protocol_sha256']==sha(d['old_protocol'])
    parent_header_size=struct.unpack_from('<Q',d['parent_artifact'],0)[0]
    parent_header=json.loads(d['parent_artifact'][8:8+parent_header_size])
    assert parent_header['price_readout.matrix']=={'dtype':'F32','shape':[7,7],'data_offsets':[0,196]}
    assert d['parent_artifact'][8+parent_header_size:]==d['parent_words']
    original_manifest=json.loads(d['original_output_manifest'])
    old_output_records={r['path']:r for r in original_manifest['files']}
    for key,name in p['old_output_links'].items():
        rec=old_output_records[name]
        assert rec['bytes']==len(d[key]) and rec['sha256']==sha(d[key])
    n,ints,binding=native_numerators(d,p,d['parent_words'])
    se=[[F(n[k*K+l],DENOM) for l in range(K)] for k in range(K)]
    sf=[[float(v) for v in row] for row in se]
    assert all(fraction(sf[k][l])==se[k][l] for k in range(K) for l in range(K))
    words=struct.pack('<49d',*(v for row in sf for v in row))
    write(out,'affine.matrix.F64.words',words)
    write(out,'affine.matrix.safetensors',safetensor(words))
    stored_words=(out/'affine.matrix.F64.words').read_bytes()
    stored_artifact=(out/'affine.matrix.safetensors').read_bytes()
    assert stored_words==words and stored_artifact==safetensor(stored_words)
    actual=struct.unpack('<49d',stored_words)
    sf=[[actual[k*K+l] for l in range(K)] for k in range(K)]
    se_disk=[[fraction(v) for v in row] for row in sf]
    assert se_disk==se
    assert all(sum(se[k][l] for k in range(K))==1 for l in range(K))
    assert all(math.fsum(sf[k][l] for k in range(K))==1. for l in range(K))
    assert all(sum(sf[k][l] for k in range(K))==1. for l in range(K))
    count('new_matrix_F64_words_read_back',49)
    parameter_delta=sum(((se[k][l]-F(ints[k*K+l],GRID))**2
                         for k in range(K) for l in range(K)),F())
    binding.update({'words_sha256':sha(stored_words),'artifact_sha256':sha(stored_artifact),
        'new_dtype':'F64','shape':[7,7],'new_denominator':DENOM,
        'all_exact_column_sums_one':True,'positive_minimum_exact':qrecord(EPS),
        'Frobenius_delta_squared_exact':qrecord(parameter_delta),
        'old_grid_SHA_and_reverse_identity':sha(d['parent_words']),
        'old_F32_parent_unmodified':True,'production_artifact_written':False})
    write(out,'MATRIX_BINDING.json',jb(binding));mark('new_matrix_stored_and_read_back')
    train_rows=json.loads(d['train_index']);audit_rows=json.loads(d['exposed_index'])
    assert len(train_rows)==32 and len(audit_rows)==480
    rows=train_rows+audit_rows
    assert len({r['row_id'] for r in train_rows})==32
    assert len({r['row_id'] for r in audit_rows})==480
    assert len({r['row_id'] for r in rows})==512
    assert len(d['train_raw'])==32*28 and len(d['exposed_raw'])==480*28
    raw=d['train_raw']+d['exposed_raw']
    old_q=load_jsonl_gz(d['old_exact_q'])
    old_normalization=load_jsonl_gz(d['old_normalization'])
    old_metrics=load_jsonl_gz(d['old_row_metrics'])
    assert len(d['old_linear_q'])==len(d['old_normalized_q'])==512*56
    metrics_rows=[];exact_rows=[];normal_rows=[];new_linear=[];new_normalized=[]
    exact_briers=[];new_inf=[];old_inf=[];f64_changes=[];f64_ideal_changes=[]
    mass_failures=[];positive_failures=[]
    max_linear_mass=F();max_normal_mass=F();max_linear_error=F();max_normal_error=F()
    minimum_linear=None;minimum_normal=None;minimum_positive_margin=None
    full_ties=0
    for i,row in enumerate(rows):
        y=row['target_class'];assert type(y) is int and 0<=y<K
        rowraw=raw[28*i:28*(i+1)]
        assert sha(rowraw)==row['raw_sha256']
        pe,pf,norm=normalize_input(rowraw)
        assert old_normalization[i]=={'row':i,**norm}
        group='train32' if i<32 else 'exposed480'
        prior_record=old_metrics[i]
        assert prior_record['row_id']==row['row_id']
        assert prior_record['group']==group and prior_record['target']==y
        qe=[exact(v) for v in old_q[i]['q']]
        assert len(qe)==K and all(0<=v<=1 for v in qe) and sum(qe,F())==1
        old_exact_pred=argmax(qe)
        assert old_q[i]['prediction']==old_exact_pred
        assert exact(old_q[i]['brier_exact'])==sum(((qe[k]-(k==y))**2 for k in range(K)),F())
        qnew_exact=[ALPHA*v+EPS for v in qe]
        count('new_Fraction_affine_components',K)
        assert all(EPS<=v<=1-6*EPS for v in qnew_exact)
        assert sum(qnew_exact,F())==1
        assert argmax(qnew_exact)==old_exact_pred and bitset(qnew_exact)==bitset(qe)
        old_pub=list(struct.unpack_from('<7d',d['old_normalized_q'],i*56))
        old_lin=list(struct.unpack_from('<7d',d['old_linear_q'],i*56))
        assert all(math.isfinite(v) and v>=0 for v in old_lin)
        old_m=metrics(old_pub,y)
        saved_m=prior_record['models']['analytic_grid']
        for key in old_m: assert old_m[key]==saved_m[key],('OLD_SAVED_METRIC_REPLAY',i,key)
        linear=[dot(sf[k],pf) for k in range(K)]
        count('new_seven_class_matrix_applications')
        assert all(math.isfinite(v) and v>0 for v in linear),'NONFINITE_OR_NONPOSITIVE_NEW_DOT'
        total=fsum(linear);assert math.isfinite(total) and total>0
        mass_ok=abs(total-1.)<=1e-12
        q=[v/total for v in linear]
        count('new_output_normalization_divisions',K)
        assert all(math.isfinite(v) and 0<v<=1 for v in q)
        mm=metrics(q,y)
        if not mass_ok:mass_failures.append(i)
        if min(q)<2.**-32:positive_failures.append(i)
        linear_mass=sum(map(fraction,linear),F())-1
        normal_mass=sum(map(fraction,q),F())-1
        linear_error=max(abs(fraction(linear[k])-qnew_exact[k]) for k in range(K))
        normal_error=max(abs(fraction(q[k])-qnew_exact[k]) for k in range(K))
        max_linear_mass=max(max_linear_mass,abs(linear_mass))
        max_normal_mass=max(max_normal_mass,abs(normal_mass))
        max_linear_error=max(max_linear_error,linear_error)
        max_normal_error=max(max_normal_error,normal_error)
        minimum_linear=min(linear) if minimum_linear is None else min(minimum_linear,min(linear))
        minimum_normal=min(q) if minimum_normal is None else min(minimum_normal,min(q))
        winner=argmax(qnew_exact)
        margins=[qnew_exact[winner]-qnew_exact[k] for k in range(K) if k!=winner]
        margin=min(margins)
        if margin>0: minimum_positive_margin=margin if minimum_positive_margin is None else min(minimum_positive_margin,margin)
        else: full_ties+=1
        brier_exact=sum(((qnew_exact[k]-(k==y))**2 for k in range(K)),F())
        exact_briers.append(brier_exact)
        record={'row':i,'row_id':row['row_id'],'group':group,'target':y,
            'old_saved_F64':old_m,'new_F64':mm,
            'ideal_old_prediction':old_exact_pred,'ideal_new_prediction':winner,
            'ideal_maximizers_bitset':bitset(qnew_exact),
            'ideal_top_gap_exact':qrecord(margin),
            'new_linear_mass_error_exact':qrecord(linear_mass),
            'new_normalized_mass_error_exact':qrecord(normal_mass),
            'new_linear_vs_ideal_max_component_error_exact':qrecord(linear_error),
            'new_normalized_vs_ideal_max_component_error_exact':qrecord(normal_error),
            'new_F64_linear_mass_gate':mass_ok,
            'new_target_probability':q[y],
            'old_target_probability':old_pub[y],
            'new_class0_probability':q[0],
            'new_ideal_target_probability_exact':qrecord(qnew_exact[y])}
        metrics_rows.append(record)
        exact_rows.append({'row':i,'row_id':row['row_id'],'target':y,
            'q':[qrecord(v) for v in qnew_exact],'brier_exact':qrecord(brier_exact),
            'prediction':winner,'maximizers_bitset':bitset(qnew_exact),
            'provenance':'ALPHA times retained original exact q plus EPS; no new exact matrix dot'})
        normal_rows.append({'row':i,**norm})
        new_linear.extend(linear);new_normalized.extend(q)
        if old_m['nll_infinite']:old_inf.append(record)
        if mm['nll_infinite']:new_inf.append(i)
        if old_m['prediction']!=mm['prediction']:f64_changes.append(i)
        if mm['prediction']!=winner:f64_ideal_changes.append(i)
    assert len(metrics_rows)==512
    assert [r['row'] for r in old_inf]==p['original_infinite_nll_rows']
    assert all(r['target']==0 for r in old_inf)
    assert all(v==0 for v in ints[:K])
    assert all(v==EPS for v in se[0])
    summary=summarize(metrics_rows,exact_briers)
    assert summary['train32']['label_counts']==[0,5,8,9,5,4,1]
    assert summary['exposed480']['label_counts']==[8,49,58,193,78,83,11]
    assert summary['train32']['old_saved_F64']['hits']==13
    assert summary['exposed480']['old_saved_F64']['hits']==115
    for group in ('train32','exposed480'):
        old_quality=old_result['F64_normalized_output_quality']['analytic_grid'][group]
        now=summary[group]['old_saved_F64']
        for key in ('hits','mean_brier','nll_infinite_rows','mean_nll','prediction_counts'):
            assert old_quality[key]==now[key],('OLD_AGGREGATE_REPLAY',group,key)
    write(out,'affine.linear_q.f64le',struct.pack('<3584d',*new_linear))
    write(out,'affine.normalized_q.f64le',struct.pack('<3584d',*new_normalized))
    write(out,'affine.exact_q.jsonl.gz',gzip.compress(b''.join(jb(r) for r in exact_rows),mtime=0))
    write(out,'ROW_METRICS.jsonl.gz',gzip.compress(b''.join(jb(r) for r in metrics_rows),mtime=0))
    write(out,'INPUT_NORMALIZATION.jsonl.gz',gzip.compress(b''.join(jb(r) for r in normal_rows),mtime=0))
    write(out,'ORIGINAL_EIGHT_INFINITE_NLL.json',jb({'rows':old_inf,
        'ideal_new_class0_probability':'1/8388608',
        'ideal_each_new_NLL_expression':'23 * log(2)',
        'ideal_NLL_rounded_display':23*math.log(2),
        'finite_NLL_is_not_accuracy_improvement':True}))
    assert all(COUNTS[k]==v for k,v in EXPECTED_COUNTS.items())
    mark('all_512_rows_saved_once')
    after=profile()
    assert after['stable']==before['stable']
    assert after['stable_sha256']==before['stable_sha256']
    write(out,'NUMERIC_PROFILE_AFTER.json',jb(after));mark('profile_after_bound')
    gates={'all_rows_completed':True,'actual_native_words_bound':True,
        'stored_F64_exact_transform_bound':True,'ideal_all_row_ties_and_argmax_preserved':True,
        'new_F64_linear_mass_gate_all_rows':not mass_failures,
        'new_F64_probability_at_least_2_pow_minus_32_all_rows':not positive_failures,
        'new_F64_finite_NLL_all_rows':not new_inf,
        'new_F64_vs_old_saved_F64_argmax_equal_all_rows':not f64_changes,
        'new_F64_vs_new_ideal_argmax_equal_all_rows':not f64_ideal_changes,
        'same_numeric_profile_as_original':True}
    return {'schema':'hepta.research.affine512.observed-comparison.v1',
        'mechanical_and_numeric_gates':gates,
        'qualification_passed':all(gates.values()),
        'quality':summary,'matrix_binding':binding,
        'differences':{'new_F64_vs_old_saved_prediction_rows':f64_changes,
            'new_F64_vs_ideal_prediction_rows':f64_ideal_changes,
            'mass_gate_failed_rows':mass_failures,'positive_bound_failed_rows':positive_failures,
            'new_infinite_NLL_rows':new_inf,
            'max_linear_mass_error_exact':qrecord(max_linear_mass),
            'max_normalized_mass_error_exact':qrecord(max_normal_mass),
            'max_linear_vs_ideal_component_error_exact':qrecord(max_linear_error),
            'max_normalized_vs_ideal_component_error_exact':qrecord(max_normal_error),
            'minimum_linear_F64_probability':minimum_linear,
            'minimum_normalized_F64_probability':minimum_normal,
            'ideal_tied_maximum_rows':full_ties,
            'minimum_strict_ideal_top_gap_exact':None if minimum_positive_margin is None else qrecord(minimum_positive_margin)},
        'old_prior_and_baseline_quality_verbatim':json.loads(d['saved_baselines']),
        'prior_control_from_original_event':old_result['F64_normalized_output_quality']['prior_new_F64_control'],
        'counts':dict(sorted(COUNTS.items())),'phases':PHASES,'resources_at_result_construction':snap(),
        'scope':{'data':'same exposed train32 plus already exposed480; no new validation',
            'old_probability_matrix_applications_repeated':0,'new_probability_matrix_applications':512,
            'new_neural_forwards':0,'new_fits':0,'new_native_calls':0,
            'matrix_representation':'new independent F64 readout; not original F32 grid or LoRA update family',
            'exact_output_provenance':'affine transformation of pinned prior exact outputs, not independent recomputation of prior matrix dots',
            'all_input_ideal_argmax_property':'mathematical; finite saved512 F64 comparison does not prove all-input F64 equivalence',
            'ACT_or_trading_quality':'not evaluated; probability entropy/moments may change despite identical PRICE class',
            'old_552_tail_event':'FAILED_CPU_BOUNDARY_AND_CHILD_NOOP; unchanged and not rerun',
            'production_admission':False,'NDU_benefit_proved':False,
            'new_FW_gap_or_optimum_claim':False}}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    parser.add_argument('--protocol-sha256',required=True)
    args=parser.parse_args()
    root=Path(args.root).resolve(strict=True)
    protocol=(root/'PROTOCOL_FROZEN.json').read_bytes()
    assert sha(protocol)==args.protocol_sha256
    p=json.loads(protocol)
    assert p['status']=='FROZEN_APPROVED_ONCE'
    assert p['resource_limits']=={'cpu_seconds':10,'python_wall_seconds':20,
        'supervisor_wall_seconds':30,'address_space_bytes':268435456,
        'aggregate_output_bytes':2097152,'per_file_bytes':2097152,
        'nofile':64,'ordinary_output_bytes':1966080}
    out=root/'output';out.mkdir(exist_ok=False)
    status='FAILED_RETAINED_NO_RETRY';code=1
    try:
        write(out,'PROTOCOL_FROZEN.json',protocol)
        result=scientific(root,p,out)
        result.update(source_sha256=p['source_sha256'],protocol_sha256=sha(protocol),input_records=p['inputs'])
        write(out,'RESULT.json',jb(result))
        if result['qualification_passed']:
            status='COMPLETED_FIXED_COMPARISON';code=0
        else: status='COMPLETED_OBSERVED_GATE_FAILURE'
    except BaseException as exc:
        failure={'status':'FAILED_RETAINED_NO_RETRY','type':type(exc).__name__,
            'message':str(exc),'traceback':traceback.format_exc(),
            'counts':COUNTS,'phases':PHASES,'resource_snapshot':snap()}
        write(out,'FAILED.json',jb(failure),final=True)
        code=1;status='FAILED_RETAINED_NO_RETRY'
    files=[];total=0
    for path in sorted(out.iterdir()):
        assert path.is_file() and not path.is_symlink()
        raw=path.read_bytes();total+=len(raw)
        with path.open('rb') as f: os.fsync(f.fileno())
        files.append({'path':path.name,'bytes':len(raw),'sha256':sha(raw)})
    assert total<=RESERVED<=MAX_OUTPUT
    manifest=jb({'files':files,'bytes_excluding_manifest':total,
        'scope':'bounded new event outputs; complete original inputs remain pinned dependencies'})
    write(out,'OUTPUT_MANIFEST.json',manifest,final=True)
    directory_fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory_fd)
    finally:os.close(directory_fd)
    terminal={'status':status,'exit_code':code,'resources_after_all_output_fsync':snap(),
        'output_bytes_including_manifest':total+len(manifest),
        'output_manifest_sha256':sha(manifest),
        'guard_scope':'module guard entry through terminal stdout flush; supervisor includes interpreter startup and teardown',
        'cpu_scope':'guard snapshot plus process CPU snapshot; durable exit and hard RLIMIT_CPU also required',
        'aggregate_scope':'logical bytes reserved before every write, final manifest included; filesystem block overhead and stdout are separate'}
    assert terminal['resources_after_all_output_fsync']['guarded_wall_ns']<=20_000_000_000
    encoded=json.dumps(terminal,sort_keys=True)
    assert len(encoded.encode())<=16384
    print(encoded,flush=True)
    signal.alarm(0)
    raise SystemExit(code)

if __name__=='__main__':main()

