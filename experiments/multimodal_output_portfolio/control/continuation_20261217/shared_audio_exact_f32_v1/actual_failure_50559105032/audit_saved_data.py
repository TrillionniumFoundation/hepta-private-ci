"""Read only retained bytes. No model, source import, exp/log, or scoring."""
from pathlib import Path
import collections
from fractions import Fraction as F
import hashlib
import io
import json
import lzma
import struct
import zipfile

ROOT = Path(__file__).resolve().parent
ORIG = ROOT / 'originals'
SCI = ORIG / 'run_01'
CHECKS = []

def sha(b):
    return hashlib.sha256(b).hexdigest()

def check(name, value):
    CHECKS.append({'name': name, 'passed': bool(value)})
    if not value:
        raise ValueError(name)

def obj(path):
    return json.loads(path.read_bytes())

def q(x):
    if isinstance(x, dict):
        return F(int(x['numerator']), int(x['denominator']))
    return F(int(x[0]), int(x[1]))

def rec(x):
    return [str(x.numerator), str(x.denominator)]

def pin(b):
    return {'bytes': len(b), 'sha256': sha(b),
            'git_blob_computed_not_a_publication_claim': hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}

def diff(a, b, path=''):
    if type(a) != type(b):
        return [{'path': path, 'old': a, 'new': b}]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append({'path': path+'/'+k, 'old': a.get(k), 'new': b.get(k)})
            else:
                out.extend(diff(a[k], b[k], path+'/'+k))
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [{'path': path+'/length', 'old': len(a), 'new': len(b)}]
        return [v for i, (x, y) in enumerate(zip(a, b)) for v in diff(x, y, path+'/'+str(i))]
    return [] if a == b else [{'path': path, 'old': a, 'new': b}]

spec = obj(ORIG/'INPUT.json')
manifest = obj(SCI/'ARTIFACT_MANIFEST.json')
ver = obj(SCI/'verification.json')
receipt = obj(SCI/'process_receipt.json')
collection = obj(ORIG/'CI_COLLECTION.json')
actual = {str(p.relative_to(SCI)): p for p in SCI.rglob('*') if p.is_file()}
rows = manifest['files']
check('prefix exact 34 listed plus manifest', len(rows) == 34 and len(actual) == 35
      and set(actual) == {r['name'] for r in rows} | {'ARTIFACT_MANIFEST.json'})
for r in rows:
    b = actual[r['name']].read_bytes()
    check('science '+r['name'], len(b) == r['bytes'] and sha(b) == r['sha256'])
check('manifest exact sum', sum(r['bytes'] for r in rows) == manifest['total_before_manifest'])
check('manifest incomplete as scientific failure', manifest['complete'] is False
      and manifest['expected_success_file_count_including_manifest'] == 87)
check('receipt prefix hash list exact', receipt['completed_before_receipt'] == rows[:-1]
      and rows[-1]['name'] == 'process_receipt.json'
      and receipt['bytes_before_receipt'] == sum(r['bytes'] for r in rows[:-1]))
check('receipt exit1 noncommit', receipt['program_exit_code'] == 1 and not receipt['complete']
      and not receipt['committed'] and not receipt['deployment_accepted'])
check('verification failure before inverse', ver['program_exit_code'] == 1
      and ver['exception'] == 'fresh baseline strict-law and content exact'
      and ver['exception_type'] == 'ValueError' and ver['inverse_calls'] == 0
      and ver['inverse_head_entries'] == ver['inverse_head_returns'] == 0
      and not ver['inverse_returned'])
check('observed baseline calls', all(ver[k] == v for k, v in {
    'fresh_head_entries':608, 'fresh_head_returns':608, 'fresh_policy_entries':72,
    'fresh_policy_returns':72, 'fresh_advance_entries':64, 'fresh_advance_returns':64,
    'fresh_initial_entries':8, 'fresh_initial_returns':8,
    'BP_or_autograd_calls':0, 'encoder_calls':0, 'initializer_calls':0,
    'policy_search_candidates':0, 'scientific_retry_count':0}.items()))
check('no candidate decision or dev output', not any(n.startswith(('train_candidate/', 'retained_dev/'))
      or n in ('decision.json','inverse_queries.json','checkpoints/proposed.f32le') for n in actual))
check('only13 carrier files', {str(p.relative_to(ORIG)) for p in ORIG.iterdir() if p.is_file()}
      == set(collection['carrier_originals']) | {'CI_COLLECTION.json'})
for n, p in collection['carrier_originals'].items():
    b=(ORIG/n).read_bytes()
    check('carrier '+n, len(b)==p['bytes'] and sha(b)==p['sha256'])
for n, p in collection['files'].items():
    b=(SCI/n).read_bytes()
    check('collection '+n, len(b)==p['bytes'] and sha(b)==p['sha256'])
check('collector valid failed prefix', collection['prefix_manifest_verified'] is True
      and collection['complete'] is False and collection['scientific_service_exit_code']==1)
check('source and input exact', (SCI/'source.original.py').read_bytes()==(ORIG/'runner.py').read_bytes()
      and (SCI/'input.original.json').read_bytes()==(ORIG/'INPUT.json').read_bytes())
for name,p in spec['sources'].items():
    b=(SCI/'source_originals'/('legacy_model.py' if name=='legacy_model' else name+'.py')).read_bytes()
    check('source pin '+name,len(b)==p['bytes'] and sha(b)==p['sha256'])

archive = spec['archives']['failed59']
compressed = (ROOT.parent/'originals_59_failed_prefix.zip.xz').read_bytes()
check('fixed old archive', len(compressed)==archive['bytes'] and sha(compressed)==archive['sha256'])
d = lzma.LZMADecompressor(memlimit=64<<20)
raw = d.decompress(compressed, max_length=(96<<20)+1)
check('bounded old decode identity', d.eof and not d.unused_data and len(raw)==archive['zip_bytes']
      and sha(raw)==archive['zip_sha256'])
z = zipfile.ZipFile(io.BytesIO(raw))
old_reads = {}
def old_role(k):
    p=spec['roles'][k]; b=z.read(p['member'])
    check('old role '+k,len(b)==p['bytes'] and sha(b)==p['sha256'])
    old_reads[k]={'member':p['member'],**pin(b)}
    return b

check('same full incumbent weights and layout', old_role('incumbent_checkpoint')==(SCI/'checkpoints/incumbent.f32le').read_bytes()
      and old_role('incumbent_layout')==(SCI/'checkpoints/incumbent.layout.json').read_bytes())
base_comparisons={}
for k in ['baseline_interval','baseline_content','baseline_interval_input']:
    a=old_role(k); b=(SCI/'train_baseline'/Path(spec['roles'][k]['member']).name).read_bytes()
    changes=diff(json.loads(a),json.loads(b))
    base_comparisons[k]={'old':pin(a),'new':pin(b),'bytes_equal':a==b,'json_equal':not changes,
                         'difference_count':len(changes),'differences':changes}
oi=json.loads(old_role('baseline_interval')); ni=obj(SCI/'train_baseline/interval.json')
ql=q(ni['ce_interval']['lower'])-q(oi['ce_interval']['upper'])
qu=q(ni['ce_interval']['upper'])-q(oi['ce_interval']['lower'])
ce={'new_minus_old_quantized_ce':[rec(ql),rec(qu)],'decimal_display':[float(ql),float(qu)],
    'including_two_Q32_reward_errors':[rec(ql-F(1,2**32)),rec(qu+F(1,2**32))],
    'including_two_Q32_reward_errors_decimal':[float(ql-F(1,2**32)),float(qu+F(1,2**32))],
    'exp_or_log_recomputed':False}

fields=collections.Counter()
contexts=[]
pcm_total_changed=0
pcm_max_abs=0
mode_counts={m:{'occurrences':0,'raw_changed':0,'quality_changed':0,'head_sha_changed':0,
                'head_argument_changed':0,'emission_state_changed':0,'feedback_changed':0} for m in ['text','image','audio','video']}
for i in range(8):
    a=json.loads(old_role(f'tree_{i:02d}')); b=obj(SCI/f'train_baseline/tree_{i:02d}.json')
    ba=old_role(f'bundle_{i:02d}'); bb=(SCI/f'train_baseline/tree_{i:02d}.payloads.bin').read_bytes()
    for lab,t,body in [('old',a,ba),('new',b,bb)]:
        st=t['payload_storage']; offsets=st['offsets']
        check(f'{i} {lab} bundle identity', len(body)==st['bundle']['bytes'] and sha(body)==st['bundle']['sha256']
              and len(offsets)==len(t['payloads'])==st['count']==76 and offsets[0]==0)
        for j,p in enumerate(t['payloads']):
            end=offsets[j+1] if j+1<76 else len(body)
            block=body[offsets[j]:end]
            check(f'{i} {lab} payload {j}',len(block)==p['bytes'] and sha(block)==p['sha256'])
        check(f'{i} {lab} canonical law',len(t['leaves'])==73 and len(t['policy_nodes'])==9
              and sum(x['count'] for x in t['leaves'])==1024)
    detail={'index':i,'video_id':b['video_id'],'bundle_bytes_equal':ba==bb,
            'payload_fields_changed':collections.Counter(),'node_fields_changed':collections.Counter(),
            'leaf_fields_changed':collections.Counter(),'audio_pcm_changed_words':0,'audio_pcm_max_abs_change':0}
    check(f'{i} targets and cohort IDs equal',a['video_id']==b['video_id'] and a['targets_sha256']==b['targets_sha256'])
    for j,(pa,pb) in enumerate(zip(a['payloads'],b['payloads'])):
        check(f'{i} paired payload mode {j}',pa['mode']==pb['mode'])
        m=mode_counts[pb['mode']]; m['occurrences']+=1
        for name,key in [('raw_changed','sha256'),('quality_changed','quality'),('head_sha_changed','head_f32_sha256'),
                         ('head_argument_changed','model_head_argument_state_f32_hex'),('emission_state_changed','emission_public_state_f32_hex'),
                         ('feedback_changed','feedback_f64_hex')]:
            m[name]+=pa.get(key)!=pb.get(key)
        for k in set(pa)|set(pb):
            if pa.get(k)!=pb.get(k): detail['payload_fields_changed'][k]+=1
        if pb['mode']=='audio':
            old_part=ba[a['payload_storage']['offsets'][j]:a['payload_storage']['offsets'][j]+pa['bytes']]
            new_part=bb[b['payload_storage']['offsets'][j]:b['payload_storage']['offsets'][j]+pb['bytes']]
            check(f'{i} fixed WAV header {j}',len(old_part)==len(new_part)==32044 and old_part[:44]==new_part[:44])
            wa=struct.unpack('<16000h',old_part[44:]); wb=struct.unpack('<16000h',new_part[44:])
            nd=sum(x!=y for x,y in zip(wa,wb)); md=max(abs(x-y) for x,y in zip(wa,wb))
            detail['audio_pcm_changed_words']+=nd; detail['audio_pcm_max_abs_change']=max(detail['audio_pcm_max_abs_change'],md)
            pcm_total_changed+=nd; pcm_max_abs=max(pcm_max_abs,md)
    for a1,b1 in zip(a['policy_nodes'],b['policy_nodes']):
        for k in set(a1)|set(b1):
            if a1.get(k)!=b1.get(k): detail['node_fields_changed'][k]+=1
    for a1,b1 in zip(a['leaves'],b['leaves']):
        for k in set(a1)|set(b1):
            if a1.get(k)!=b1.get(k): detail['leaf_fields_changed'][k]+=1
    for group in ['payload_fields_changed','node_fields_changed','leaf_fields_changed']:
        for k,v in detail[group].items(): fields[group+'/'+k]+=v
        detail[group]=dict(detail[group])
    contexts.append(detail)

resources=obj(SCI/'runtime_resources.json')
cg=resources['cgroup_initial']
check('observed admitted cgroup exact',cg['memory_max_bytes']==1073741824 and cg['swap_max_bytes']==0
      and cg['cpu_max']==['100000','100000'] and cg['control_group_is_not_RLIMIT_AS'] is True)
check('one cpu affinity and threads', resources['affinity']==[0] and resources['nice']==15
      and resources['torch_threads']==resources['torch_interop_threads']==1)
report={'schema':'saved-data.f32-baseline-prequery-failure-audit.v1',
    'scope':'Only retained bytes, ZIP/manifest hashes, JSON fields, exact rational endpoint differences and PCM word comparisons. No actor/model/source import, no exp/log, no target scoring, no new scientific run.',
    'run_id':50559105032,'job_id':156005322888,'artifact_id':17341594019,
    'transport':obj(ROOT/'TRANSPORT_LOCAL.json'),
    'scientific_prefix':{'files':len(actual),'bytes':sum(p.stat().st_size for p in actual.values()),'complete':False,
        'exit_code':1,'committed':False,'inverse_calls':0,'retained_checkpoint_sha256':spec['accepted_checkpoint_sha256']},
    'failure':{'message':ver['exception'],'source_line':812,'traceback':ver['traceback'],
        'not_only_metadata':True,'old_to_new_backend_causal_mechanism_is_not_identified':True},
    'base_comparisons':base_comparisons,'ce_difference_from_saved_endpoints':ce,
    'contexts':contexts,'mode_summary':mode_counts,'changed_field_counts':dict(fields),
    'audio_pcm_word_summary':{'total_words':152*16000,'changed_words':pcm_total_changed,'maximum_absolute_word_change':pcm_max_abs},
    'source_and_input':{'source':pin((ORIG/'runner.py').read_bytes()),'input':pin((ORIG/'INPUT.json').read_bytes())},
    'old_input_reads':old_reads,
    'resources':{'cgroup_initial':cg,'actual_process_cpu_seconds':receipt['cpu_seconds'],
       'actual_process_wall_seconds':receipt['wall_seconds'],'process_peak_rss_bytes':receipt['peak_rss_bytes'],
       'systemd_unit_properties_text':(ORIG/'UNIT_PROPERTIES.txt').read_text(),
       'systemd_memory_peak_and_process_RSS_are_separate_observations':True,
       'same_version_is_not_cross_backend_bit_identity':True},
    'all_checks_passed':all(x['passed'] for x in CHECKS),'checks':CHECKS}
(ROOT/'SAVED_DATA_REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'checks':len(CHECKS),'all_passed':report['all_checks_passed'],
    'scientific_prefix':report['scientific_prefix'],'mode_summary':mode_counts,
    'changed_field_counts':dict(fields),'audio_pcm':report['audio_pcm_word_summary'],
    'saved_endpoint_ce_difference':ce},indent=2))
