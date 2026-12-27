"""One original-profile head comparison of the frozen RN32 storage endpoints."""
import resource
import signal
resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(30)
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
import time
import traceback
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
START, CPU = time.monotonic(), time.process_time()
OUT = ROOT / 'actual_producer_v2'
OUT.mkdir(mode=0o700)
ledger = {'parent_calls_started': 0, 'parent_calls_completed': 0,
          'naive_calls_started': 0, 'naive_calls_completed': 0,
          'robust_calls_started': 0, 'robust_calls_completed': 0,
          'input_bytes_read': 0, 'output_bytes': 0, 'new_encoder_or_PMF_or_worlds': 0,
          'parameter_transactions': 0, 'gradient_or_optimizer_calls': 0}
MUTABLE = tuple(range(144, 192)) + (195,)


def need(condition, message):
    if not condition: raise ValueError(message)


def budget():
    need(time.process_time() - CPU < 13 and time.monotonic() - START < 27, 'bounded whole producer qualification')


def version(s):
    return tuple(getattr(s,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink'))


def read_bound(path, ident):
    path = Path(path); before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == ident['bytes'], 'original regular file size')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as f:
        need(version(os.fstat(f.fileno())) == version(before), 'original opened file identity')
        raw = f.read(before.st_size + 1)
        need(version(os.fstat(f.fileno())) == version(before), 'original file unchanged during read')
    ledger['input_bytes_read'] += len(raw)
    need(ledger['input_bytes_read'] <= 4 * 1024**2, 'bounded non-runtime input bytes')
    need(version(path.lstat()) == version(before) and len(raw) == ident['bytes'] and hashlib.sha256(raw).hexdigest() == ident['sha256'], 'fixed input complete SHA')
    return raw


def save(name, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    need(len(raw) <= 4 * 1024**2 and ledger['output_bytes'] + len(raw) <= 8 * 1024**2, 'bounded output')
    with (OUT/name).open('xb') as f: f.write(raw);f.flush();os.fsync(f.fileno())
    ledger['output_bytes'] += len(raw)
    return {'name':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    need(len(sys.argv) == 2, 'one frozen protocol SHA argument')
    pb = (ROOT/'PRODUCER_PROTOCOL.json').read_bytes()
    need(hashlib.sha256(pb).hexdigest() == sys.argv[1], 'external frozen producer protocol')
    p = json.loads(pb)
    need(str(ROOT) == p['remote_root'], 'isolated source namespace')
    payload = {}
    for name, record in p['inputs'].items(): payload[name] = read_bound(record['path'], record)
    source_bytes = {}
    for name, record in p['sources'].items(): source_bytes[name] = read_bound(ROOT/name, record)
    need(source_bytes[Path(__file__).name] == Path(__file__).read_bytes(), 'actual executed source')
    admit = json.loads(payload['A_ACCEPTANCE.json'])
    need(admit['authoritative_exit_code'] == 0 and admit['completed']
         and admit['matching_final_stdout_and_RESULT'] and admit['all_six_referenced_outputs_complete_readback']
         and admit['robust_preflight_eligible'], 'actual A complete terminal admission')
    need(hashlib.sha256(payload['A_RESULT.json']).hexdigest() == admit['result_sha256']
         == p['A_result_sha256'], 'actual A result binding')
    result_a = json.loads(payload['A_RESULT.json'])
    need(result_a['schema'] == 'wsp-b49-rn32-storage-one-ray-v1'
         and result_a['completed'] is True and result_a['robust_candidate_created'] is True,
         'one actual A pair of frozen stored endpoints')
    need(result_a['robust']['eligible_for_separate_producer_check'] is True
         and result_a['robust']['all1977_original_rows_pass'] is True
         and result_a['robust']['positive_margin_pass'] is True,
         'robust mathematical admission; naive remains diagnostic regardless of failed rows')
    for role in ('naive', 'robust'):
        need(result_a[role]['body']['bytes'] == len(payload[role]) == 1568
             and result_a[role]['body']['sha256'] == hashlib.sha256(payload[role]).hexdigest(),
             'actual A stored body identity '+role)
    save('INTENT.json', {'protocol_sha256':sys.argv[1],
        'candidate_sha256':{r:result_a[r]['body']['sha256'] for r in ('naive','robust')},
        'parent_calls_cap':1236, 'naive_calls_cap':1236, 'robust_calls_cap':1236,
        'new_encoder_calls':0, 'new_PMF_calls':0, 'production_writes':0,
        'negative_control_only_not_production_eligible':'naive'})
    for key in p['thread_variables']: os.environ[key] = '1'
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15: os.setpriority(os.PRIO_PROCESS,0,15)
    sys.path.insert(0,str(ROOT))
    import numpy as np
    import numeric_profile as profile
    from cached_program import CachedProgram,first_legal
    for name in ('cached_program','numeric_profile','export_inputs'):
        need(Path(sys.modules[name].__file__).resolve() == ROOT/(name+'.py'), 'actual fixed module path')
    before = profile.profile(np)
    save('NUMERIC_PROFILE_BEFORE.json',before)
    need(before == json.loads(payload['profile']), 'original complete NumPy/BLAS profile')
    parent = payload['parent']
    need(len(parent) == 1568, 'complete original196 parent word axis')
    par = [F.from_float(x[0]) for x in struct.iter_unpack('<d',parent)]
    preflight = {}
    radius2 = F(7473634191514381335401,18889465931478580854784)
    for role in ('naive','robust'):
        candidate = payload[role]
        need(all(candidate[i*8:(i+1)*8] == parent[i*8:(i+1)*8]
                 for i in range(196) if i not in MUTABLE), 'protected147 exact '+role)
        cur = [F.from_float(x[0]) for x in struct.iter_unpack('<d',candidate)]
        words = []
        for i in MUTABLE:
            raw = candidate[8*i:8*(i+1)]
            packed = struct.pack('<f',struct.unpack('<d',raw)[0])
            need(struct.pack('<d',struct.unpack('<f',packed)[0]) == raw,
                 'actual stored word is an exact RN32 widening including signed zero')
            words.append(packed)
        f32raw = b''.join(words)
        need(result_a[role]['mutable_words']['bytes'] == len(f32raw) == 196
             and result_a[role]['mutable_words']['sha256'] == hashlib.sha256(f32raw).hexdigest(),
             'actual49 F32 word image matches A receipt')
        norm2 = sum((cur[i]-par[i])**2 for i in MUTABLE)
        need(norm2 == F(result_a[role]['norm2_original_parent'])
             and radius2 == F(result_a[role]['original_radius2'])
             and norm2 <= radius2 and result_a[role]['original_radius_pass'] is True
             and result_a[role]['protected147_exact'] is True, 'same actual A exact parent norm/protection '+role)
        preflight[role] = {'protected147_exact':True, '49_RN32_widened_words_byte_exact':True,
            'actual_A_word_image_sha256':hashlib.sha256(f32raw).hexdigest(),
            'original_squared_edit_norm':str(norm2), 'original_radius2':str(radius2),
            'original_radius_pass':True, 'A_math_positive_margin_pass':result_a[role]['positive_margin_pass']}
    save('STORAGE_PREFLIGHT.json',preflight)
    axes = json.loads(payload['axis']); hraw = payload['hidden']; qraw = payload['scores']
    need(len(axes)==1236 and len(hraw)==474624 and len(qraw)==59328, 'all frozen teacher-supported states')
    hidden = np.frombuffer(hraw,dtype='<f8').reshape(1236,48)
    need(np.isfinite(hidden).all(), 'finite fixed hidden')
    program = CachedProgram(payload['producer_source'])
    need(program.identities == p['producer_identities'], 'original cached producer AST')
    nets = {role:program.network(payload[role]) for role in ('parent','naive','robust')}
    refs, stats = {}, {}
    for role in ('parent','naive','robust'):
        qparts=[]; actions=[]; bad=[]; fixed_bad=[]; details=[]
        for i,axis in enumerate(axes):
            budget(); ledger[role+'_calls_started']+=1
            q,out = program.call(nets[role],hidden[i]); ledger[role+'_calls_completed']+=1
            raw=np.asarray(q,dtype='<f8').tobytes(); qparts.append(raw)
            action=first_legal(q,axis['mask']); actions.append(action)
            if role=='parent':
                if raw!=qraw[48*i:48*(i+1)]: bad.append(i)
            else:
                if action!=axis['teacher']: bad.append(i)
                if raw[:32]!=qraw[48*i:48*i+32]: fixed_bad.append(i)
            details.append({'support_row':i, 'teacher':axis['teacher'], 'actual_action':action,
                            'actual_logit':float(out[3]).hex()})
        refs[role]={'Q6':save(role+'_Q6.f64le',b''.join(qparts)),
                    'actions':save(role+'_ACTIONS.u8',bytes(actions)),
                    'rows':save(role+'_ROWS.private.json',details)}
        stats[role]={'calls':1236, 'mismatches':bad, 'fixed_score_mismatches':fixed_bad}
        if role=='parent':
            need(not bad, 'whole original parent Q6 byte reproduction before either candidate')
            parent_actions=actions
        else:
            stats[role]['changed_supported_actions_vs_parent']=sum(a!=b for a,b in zip(actions,parent_actions))
            stats[role]['observed_teacher_and_fixed_outputs_pass']=not bad and not fixed_bad
    after=profile.profile(np); save('NUMERIC_PROFILE_AFTER.json',after)
    need(after==before, 'original numerical profile unchanged')
    for name,record in p['inputs'].items(): need(read_bound(record['path'],record)==payload[name], 'input bytes unchanged')
    for name,record in p['sources'].items(): need(read_bound(ROOT/name,record)==source_bytes[name], 'source bytes unchanged')
    budget()
    accepted=stats['robust']['observed_teacher_and_fixed_outputs_pass']
    return {'accepted':accepted, 'robust_accepted':accepted, 'naive_diagnostic_only':True,
            'naive_production_eligible':False, 'stats':stats, 'refs':refs, 'storage_preflight':preflight,
            'candidate_sha256':{r:hashlib.sha256(payload[r]).hexdigest() for r in ('naive','robust')},
            'parent_Q6_all_bytes_match':True, 'profile_unchanged':True,
            'teacher_own_law_path_inheritance_condition_met_for_robust':accepted,
            'inheritance_scope':'same previously fixed177 own-law teacher support, initial state, masks, costs, terminal payoffs; no new PMF evaluation',
            'independent_law_or_calibration_or_production_NDU_proved':False,
            'new_Actor_full_representation_calls':0, 'cached_head_calls':3708,
            'runtime_hash_bytes':profile.HASH_BYTES_COMPLETED, 'runtime_hash_precharge':profile.HASH_BYTES_CHARGED,
            'runtime_maps_bytes':profile.MAP_BYTES_COMPLETED,
            'original_inputs_533_not_reopened':True, 'no_restart_no_reselection':True}


try:
    result=main(); result['completed']=True
except Exception as e:
    result={'completed':False,'accepted':False,'error_type':type(e).__name__,'error':str(e),'traceback':traceback.format_exc()}
result['schema']='root-b49-storage32-original-producer-result-v95'
result['ledger']=dict(ledger); result['CPU_seconds_before_result']=time.process_time()-CPU
result['wall_seconds_before_result']=time.monotonic()-START
r=save('RESULT.json',result)
budget()
print(json.dumps({'completed':result['completed'],'accepted':result['accepted'],'result':r,
                  'CPU_seconds_through_fsync':time.process_time()-CPU,'wall_seconds_through_fsync':time.monotonic()-START},sort_keys=True),flush=True)
raise SystemExit(0 if result['completed'] else 2)
