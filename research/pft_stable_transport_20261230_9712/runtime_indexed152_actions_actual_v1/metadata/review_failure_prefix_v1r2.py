"""Saved JSON/byte review only; no provider, helper, model or tensor imports."""
from pathlib import Path
import hashlib, json, os, resource, time
from decimal import Decimal

BASE = Path('/home/agent/hepta-research-9712401570d1/runtime_indexed152_actions_actual_v1')
SOURCE = BASE.parent / 'runtime_pythia_indexed12_provider_v1'
SUPPLIER = BASE.parent / 'runtime_indexed152_actions_v1'
OUT = BASE / 'metadata/FAILURE_PREFIX_SAVED_RECORD_REVIEW_V1R2.json'
resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
START = time.monotonic()
CHECKS, FAILURES, READS = 0, [], {}

def pin(value):
    return {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()}
def raw(path):
    value = path.read_bytes()
    READS[str(path.relative_to(BASE)) if path.is_relative_to(BASE) else str(path)] = pin(value)
    return value
def obj(path):
    return json.loads(raw(path))
def check(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok: FAILURES.append(label)
def identity(path, expected, label):
    check(pin(raw(path)) == {k: expected[k] for k in ('bytes', 'sha256')}, label)
def cost(receipt):
    phases = []
    for p in receipt['phases']:
        cpu = sum((Decimal(str(r['user_seconds'])) + Decimal(str(r['system_seconds'])) for r in p['wait4']), Decimal(0))
        check(p['primary_terminal_received'] and p['owned_tree_empty'] and not p['terminal_unknown'] and p['complete_owned_cost_available'], 'whole child terminal ' + p['name'])
        phases.append({'name': p['name'], 'completed': p['completed'], 'exit_code': p['primary_exit_code'], 'whole_wait4_cpu_seconds': str(cpu), 'wall_seconds_through_cleanup': p['wall_seconds_through_cleanup'], 'peak_rss_max_kib': max(r['peak_rss_kib'] for r in p['wait4']), 'raw_wait4': p['wait4']})
    return {'phases': phases, 'phase_wait4_cpu_sum_seconds': str(sum((Decimal(p['whole_wait4_cpu_seconds']) for p in phases), Decimal(0))), 'owner_prefix': receipt['owner_cost_before_final_serialization'], 'scope': 'Phase wait4 includes descendants. Inner owner/worker costs are not added again. Owner prefix excludes final serialization. Setup/checkout/upload whole CPU is unknown.'}

extraction = obj(BASE / 'metadata/EXTRACTION_MANIFEST_V1.json')
outer_archives = [a for a in extraction['archives'] if a['archive'].startswith('artifacts/')]
check(len(outer_archives) == 4 and len(extraction['archives']) == 6, 'four outer artifacts plus two nested archives')
for archive in extraction['archives']:
    identity(BASE / archive['archive'], archive, archive['archive'])
    check(archive['complete'], 'complete extraction ' + archive['archive'])
outer_members = sum(len(a['members']) for a in outer_archives)
check(outer_members == 30, '30 outer members')
freeze = obj(SOURCE / 'SOURCE_FREEZE_V1.json')
action_freeze = obj(SUPPLIER / 'source/SOURCE_FREEZE_ACTIONS_V1.json')
binding = obj(SUPPLIER / 'source/INDEXED_SOURCE_BINDING_V1.json')
receipts, owners, inner_members = {}, {}, 0
for mode, aid, did in [('interfaces','18411870631','18411342733'), ('model','18411038924','18411785528')]:
    external, inner = BASE/'extracted'/aid, BASE/'science_original'/aid
    seal = obj(BASE/'extracted'/did/'DELIVERY_SEAL.json')
    check(seal['artifact_ready'] and seal['full_scientific_archive'] and not seal['errors'], mode+' full seal')
    actual_roster = {p.name for p in external.iterdir() if p.is_file()} | {'logs/'+p.name for p in (external/'logs').iterdir()}
    check(actual_roster == {r['path'] for r in seal['members']}, mode+' sealed roster')
    for item in seal['members']: identity(external/item['path'], item, mode+' seal '+item['path'])
    check(sum(r['bytes'] for r in seal['members']) == seal['artifact_bytes'], mode+' sealed bytes')
    check(raw(BASE/'extracted'/did/'artifacts/RUN_RECEIPT.json') == raw(external/'RUN_RECEIPT.json'), mode+' delivery receipt')
    manifest = obj(inner/'ARCHIVE_MANIFEST.json')
    check(raw(inner/'ARCHIVE_MANIFEST.json') == raw(external/'ARCHIVE_MANIFEST.json'), mode+' manifest copies')
    check(manifest['complete_after_known_owner_terminal'], mode+' manifest terminal')
    inner_members += len(manifest['files'])+1
    for item in manifest['files']: identity(inner/item['path'], item, mode+' inner '+item['path'])
    r = receipts[mode] = obj(external/'RUN_RECEIPT.json')
    o = owners[mode] = obj(inner/mode/'OWNER_RESULT.json')
    check(r['source_before'] == r['source_after'] == action_freeze['files'] and r['source_unchanged'], mode+' 12 supplier identities')
    check(r['indexed_source_before'] == r['indexed_source_after'] and r['indexed_source_before']['bound_count'] == 381, mode+' indexed summaries')
    expected = {k:{x:v[x] for x in ('bytes','sha256')} for k,v in freeze['files'].items()}
    check(o['source_before'] == o['source_after'] == expected, mode+' 381 source identities')
    check(o['python_before'] == o['python_after'], mode+' Python identity')
    check(o['inventory_complete'] and o['primary_terminal_received'] and o['owned_tree_empty'] and not o['terminal_unknown'], mode+' owner terminal')
    check(raw(external/'logs'/(mode+'.stdout')) == raw(inner/mode/'OWNER_RESULT.json'), mode+' owner stdout exact')
    identity(external/'INDEXED_RESULTS_ARCHIVE.zip', r['archive']['identity'], mode+' ZIP identity')
    for phase in r['phases']:
        for stream in ('stdout','stderr'): identity(external/'logs'/(phase['name']+'.'+stream), phase[stream], mode+' phase '+phase['name']+'.'+stream)
check(inner_members == 22, '22 nested members')
review = obj(BASE/'metadata/INTERFACES_SAVED_RECORD_REVIEW_V1.json')
check(review['status'] == 'verified_interface_records' and not review['failures'], '2821 interface review')
interfaces = obj(BASE/'science_original/18411870631/interfaces/INTERFACE_RESULT.json')
check(interfaces['groups']==8 and interfaces['API_entries']==9 and interfaces['status']=='passed', '8 groups 9 entries')
check(receipts['interfaces']['completed'] and owners['interfaces']['primary_exit_code']==0, 'interfaces exit0 accepted')
model = BASE/'science_original/18411038924/model'
c = obj(model/'COMBINATION_RESULT.json')
check(all(v==0 for v in c['counts'].values()), 'zero forward/native counters')
check(c['rpc_attempts']==1 and c['retries']==0, 'one RPC no retry')
for k in ('raw_forward_records','teacher','protection','recursive'): check(c[k]==[], 'no model rows '+k)
requests = [json.loads(x) for x in raw(model/'REQUESTS.jsonl').splitlines()]
responses = [json.loads(x) for x in raw(model/'RESPONSES.jsonl').splitlines()]
check(len(requests)==len(responses)==1 and requests[0]['op']=='open', 'one Session.open')
check(responses[0]['ok'] is False and responses[0]['error']['code']=='INDEX_CLOSURE_ROSTER', 'open refusal')
done_paths, pending_paths = list((model/'artifacts/requests').glob('*.done.json')), list((model/'artifacts/requests').glob('*.pending.json'))
check(len(done_paths)==len(pending_paths)==1 and done_paths[0].name.replace('.done.','.pending.')==pending_paths[0].name, 'one terminal pending/done pair')
done, pending = obj(done_paths[0]), obj(pending_paths[0])
check(done['response']==responses[0] and done['counts']['forward_examples']==0, 'done matches error')
load = obj(model/'artifacts/8c4347844b6607eb63c517254a7b3242713782bac20b9312b3c15852ad6e0265.json')
for k in ('candidate_RNE','candidate_constructions','checkpoint_decode_attempted','checkpoint_decode_returned','model_init_attempted','model_init_returned','model_forward_calls','tokenizer_encode_calls','tokenizer_parse_attempted','tokenizer_parse_returned'): check(load[k]==0, 'loader zero '+k)
check(load['geometry_pack']=={} and load['primary_error']['code']=='INDEX_CLOSURE_ROSTER', 'pre-geometry refusal')
check(owners['model']['assets_before']==owners['model']['assets_after']==load['input_identities']=={**binding['downloaded_assets'],**binding['checked_out_assets']}, 'seven assets exact before/after')
check(not receipts['model']['completed'] and not receipts['model']['scientific_completed'] and not receipts['model']['scientific_gates_passed'] and not receipts['model']['terminal_unknown'], 'known failed scientific prefix')
check(owners['model']['primary_exit_code']==1, 'model owner exit1')
a = obj(BASE/'extracted/18411038924/logs/A.stdout')
b = obj(BASE/'extracted/18411038924/logs/B.stdout')
installed = obj(BASE/'extracted/18411038924/logs/installed.stdout')
check(a['completed'] and len(a['objects'])==44 and a['body_get_attempts']==44, '44 objects acquired')
check(a['http_body_bytes_returned']==306218450==sum(o['expected_bytes'] for o in a['objects']), 'body byte total')
for v in a['objects']: check(v['body_returned']==v['written_returned']==v['expected_bytes'] and v['expected_sha256']==v['written_prefix_sha256'] and v['fsynced'] and v['promoted'] and v['status']=='verified', 'acquire exact '+v['id'])
check(b['completed'] and b['objects_before']==b['objects_after'] and len(b['wheel_checks'])==39, 'B 44 objects and 39 wheels')
check(installed['completed'] and installed['model_loads']==0, 'installed metadata no model')
check([p['name'] for p in receipts['model']['phases']]==['A','B','venv','install','pip_check','installed','model'], 'six supply then model')
check(all(p['completed'] and p['primary_exit_code']==0 for p in receipts['model']['phases'][:6]), 'six supply phases passed')
closure = obj(SOURCE/'prepared/workers/weight/weight_runtime/HEPTA_SOURCE_CLOSURE_V1.json')
resources = sorted(v['path'] for v in closure['files'] if not v['path'].endswith('.py'))
check(resources==['hia_binary64_gemm2x128_reference.hepta','hia_binary64_r50_reference.hepta'], 'two fixed resources')
check(len(closure['files'])==339 and sum(v['bytes'] for v in closure['files'])==5242035, 'closure count/bytes')
costs = {mode:cost(r) for mode,r in receipts.items()}
report = {'schema':'pft.indexed152-failed-run-saved-record-review.v1','run_id':53157088861,'job_id':164609044033,'commit':'76ab1c46c9f78384dea45fc57408f3daef85afcf','checks':CHECKS,'failures':FAILURES,'status':'verified_failed_prefix_and_interface_success' if not FAILURES else 'review_failed','artifacts':{'count':4,'bytes':sum(x['bytes'] for x in outer_archives),'outer_members':outer_members,'nested_members':inner_members},'interfaces_saved_review':pin((BASE/'metadata/INTERFACES_SAVED_RECORD_REVIEW_V1.json').read_bytes()),'interfaces':{'groups':8,'API_entries':9,'returns':4,'refusals':5,'model_calls':0,'ELF_calls':0},'supply':{'body_GETs':a['body_get_attempts'],'http_opens':a['http_open_attempted'],'redirect_hops':a['redirect_hops'],'body_bytes':a['http_body_bytes_returned'],'six_phases_passed':True},'model_failure':{'code':'INDEX_CLOSURE_ROSTER','Session_open_requests':1,'checkpoint_decode_attempted':0,'model_init_attempted':0,'model_forwards':0,'HIA_or_ELF_calls':0,'geometry_pack_attempted':0,'terminal_unknown':False,'old_run_rerun':False,'non_Python_resources_rejected_by_original_all_py_predicate':resources},'cost':costs,'inner_nested_cost_not_added':{mode:{'whole_wait4_cpu_seconds':o['whole_owned_cpu_seconds'],'worker_wall_before_cleanup':o['child_wall_before_cleanup'],'owner_wall_before_final_serialization':o['owner_wall_before_final_serialization'],'peak_rss_kib':o['raw_wait4_peak_rss_max_kib']} for mode,o in owners.items()},'custody_read_identities':READS,'scientific_reexecution':0,'array_decode':0,'review_cost_cutoff':{'wall_seconds':time.monotonic()-START,'process_cpu_seconds':time.process_time(),'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
encoded = (json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
with OUT.open('xb') as f: f.write(encoded); f.flush(); os.fsync(f.fileno())
print(json.dumps({'status':report['status'],'checks':CHECKS,'failures':FAILURES,**pin(encoded),'phase_cpu':{k:v['phase_wait4_cpu_sum_seconds'] for k,v in costs.items()}}))
raise SystemExit(bool(FAILURES))
