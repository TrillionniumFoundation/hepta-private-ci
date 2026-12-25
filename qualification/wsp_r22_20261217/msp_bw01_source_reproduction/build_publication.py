"""Select a public source/evidence package; never include weight-bearing originals."""
from pathlib import Path
import csv
import hashlib
import io
import json

ROOT = Path(__file__).resolve().parent
BW = ROOT / 'bw01'


def sha(b): return hashlib.sha256(b).hexdigest()


def put(p, b):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f: f.write(b)


def jsave(p, x): put(p, (json.dumps(x, indent=2, sort_keys=True, allow_nan=False) + '\n').encode())


def payload(path):
    d = json.loads(path.read_bytes())
    if d.get('status') == 'fulfilled': d = d['value']
    if d.get('isError'): return d
    return d.get('structuredContent') or json.loads(next(x['text'] for x in d['content'] if x['type'] == 'text'))


gen = json.loads((BW/'recovered/GENERATION_RESULT.json').read_bytes())
ev = json.loads((BW/'recovered/EVALUATION_RESULT.json').read_bytes())
assert ev['generation_result_sha256'] == sha((BW/'recovered/GENERATION_RESULT.json').read_bytes())
assert [a['arm'] for a in gen['arms']] == [a['arm'] for a in ev['arms']]
log_names = ['download_logs_1', 'prepare_source_logs_2', 'generation_logs_1',
             'prepare_source_v2_logs_1', 'generation_v2_logs_1', 'prepare_evaluation_logs_1',
             'evaluation_intake_logs_1', 'evaluation_evaluate_logs_1']
for name in log_names:
    p = payload(BW/'evidence'/f'{name}.json')
    for stream in ('stdout', 'stderr'):
        b = bytes.fromhex(p[stream]['bytes_hex'])
        assert b.decode() == p[stream]['text'] and len(b) == p[stream]['size'] and p[stream]['eof']
        dest = BW/'recovered'/f'{name}.{stream}'
        put(dest,b)
markers = payload(BW/'evidence/started_markers_1.json')['files']
marker_names = ['GENERATION_V1_STARTED.json','GENERATION_V2_STARTED.json','EVALUATION_DOWNLOAD_STARTED.json','EVALUATION_STARTED.json']
for item,name in zip(markers,marker_names):
    b=item['text'].encode(); assert sha(b)==item['sha256'] and len(b)==item['size']
    put(BW/'recovered'/name,b)

candidate_rows = []
private = []
remote = '/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1'
for g,e in zip(gen['arms'],ev['arms']):
    candidate_rows.append({k:g[k] for k in ('arm','candidate','candidate_identity_sha256','identity',
                          'changed_decoder_bit_words','changed_decoder_numeric_values','protected_encoder_words')})
    private.append({'kind':'original_sealed_candidate','arm':g['arm'],
                    'remote_path':remote+'/generation_v2/'+g['candidate']['path'],
                    'sha256':g['candidate']['sha256'],'bytes':g['candidate']['bytes'],
                    'local_raw_parameter_carrier':'bw01/private/'+g['arm']+'.raw.json',
                    'local_candidate_archive_downloaded':False})
    p=BW/'private'/Path(e['raw_receipt']['path']).name
    assert len(p.read_bytes())==e['raw_receipt']['bytes'] and sha(p.read_bytes())==e['raw_receipt']['sha256']
    private.append({'kind':'actual_evaluation_raw_receipt_with_arrays','arm':g['arm'],
                    'local_path':str(p.relative_to(ROOT)),'remote_path':remote+'/evaluation/'+e['raw_receipt']['path'],
                    'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())})
for filename in ['original.npz','calibration.pt','evaluation_inputs.pt','native_raw_predictions.json','native_report.json']:
    p=BW/'private'/filename
    private.append({'kind':'original_public_asset_kept_out_of_git','local_path':str(p.relative_to(ROOT)),
                    'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())})
jsave(ROOT/'CANDIDATE_IDENTITIES.json',{'schema':'msp-bw01-candidate-identities-v1','selection':'none','candidates':candidate_rows})
jsave(ROOT/'PRIVATE_ARTIFACTS.json',{'schema':'msp-bw01-private-artifacts-v1','published_raw_weight_or_array_files':False,'artifacts':private})

table=io.StringIO();writer=csv.writer(table,delimiter='\t',lineterminator='\n')
writer.writerow(['arm','role','calibration_sse','evaluation_sse','native_S_plus','healthy_gap_recovery',
                 'encoder_retained','numerical_gate','zero_gradient_eligible','generation_CPU_s','generation_wall_s'])
for g,e in zip(gen['arms'],ev['arms']):
    writer.writerow([g['arm'],'diagnostic' if g['arm'].endswith('_f32') else 'main',g['calibration_sse'],
                     e['metrics']['target_patched'],e['native_S_plus'],e['healthy_gap_recovery']['recovery_fraction'],
                     e['metrics']['normal_outputs_exact'],e['numerical_recovery_and_encoder_retention_only'],
                     e['zero_gradient_method_eligible'],g['generation_cpu_seconds_before_calibration_measure'],
                     g['generation_seconds_before_calibration_measure']])
put(ROOT/'RESULTS.tsv',table.getvalue().encode())

specs = [
 ('metadata','evidence/process_start_1.json','evidence/process_status_1.json'),
 ('calibration_intake','bw01/evidence/download_start_1.json','bw01/evidence/download_status_1.json'),
 ('prepare_generation_v1','bw01/evidence/prepare_source_start_1.json','bw01/evidence/prepare_source_status_1.json'),
 ('failed_generation_v1','bw01/evidence/generation_start_1.json','bw01/evidence/generation_status_1.json'),
 ('prepare_generation_v2','bw01/evidence/prepare_source_v2_start_1.json','bw01/evidence/prepare_source_v2_status_1.json'),
 ('generation_v2','bw01/evidence/generation_v2_start_1.json','bw01/evidence/generation_v2_status_1.json'),
 ('prepare_evaluation','bw01/evidence/prepare_evaluation_start_1.json','bw01/evidence/prepare_evaluation_status_1.json'),
 ('evaluation_intake','bw01/evidence/evaluation_intake_start_1.json','bw01/evidence/evaluation_intake_status_1.json'),
 ('evaluation','bw01/evidence/evaluation_evaluate_start_1.json','bw01/evidence/evaluation_evaluate_status_1.json')]
jobs=[]
for stage,start,status in specs:
    a,b=payload(ROOT/start),payload(ROOT/status)
    if 'job' not in a: raise RuntimeError('start metadata schema '+start)
    j=a['job']
    assert b['job_id']==j['id']
    jobs.append({'stage':stage,'host':j['host'],'job_id':j['id'],'idempotency_key':j['idempotency_key'],
                 'request_digest':j['request_digest'],'created_unix_ms':j['created_unix_ms'],
                 'exit_code':b['exit_code'],'state':b['state'],'timed_out':b['timed_out'],
                 'output_complete':b['output_complete'],'output_durable':b['output_durable'],
                 'source_start':start,'source_status':status})
jsave(ROOT/'JOBS.json',{'schema':'msp-bw01-actual-job-ledger-v1','jobs':jobs,'new_LLM_API_calls':0})
costs={'schema':'msp-bw01-exposure-cost-ledger-v1','generation_result_sha256':ev['generation_result_sha256'],
       'evaluation_result_sha256':sha((BW/'recovered/EVALUATION_RESULT.json').read_bytes()),
       'successful_generation':gen['cost'],'evaluation':ev['cost'],
       'first_failed_generation':{'wall_seconds':json.loads((BW/'recovered/GENERATION_V1_FAILURE.json').read_bytes())['wall_seconds'],
                                  'cpu_seconds':None,'cpu_seconds_unavailable':True,'no_solver_or_optimizer_completed':True},
       'ordered_stage_markers':[{k:f[k] for k in ('path','sha256','size','version')} for f in markers],
       'eval_files_downloaded_after_all_candidates_sealed':True,
       'new_model_selection_after_scoring':False,'public_nonblind_task':True,
       'method_cost_scope':'One CPU trial per fixed arm; method intervals exclude post-generation calibration measurement and common imports. Different audit plumbing overhead remains.'}
jsave(ROOT/'EXPOSURE_AND_COST.json',costs)

integration={'schema':'msp-bw01-root-integration-v1','status':'COMPLETE_FIXED_SIX_CANDIDATE_PUBLIC_REPRODUCTION',
             'recommended_ci_path':'qualification/wsp_r22_20261217/msp_bw01_source_reproduction',
             'generation_result_sha256':ev['generation_result_sha256'],
             'evaluation_result_sha256':sha((BW/'recovered/EVALUATION_RESULT.json').read_bytes()),
             'independent_receipt_check_sha256':sha((BW/'INDEPENDENT_RECEIPT_CHECK.json').read_bytes()),
             'paper':'https://arxiv.org/abs/2612.20369','official_source_commit':'9ed2aebf8a03c66efb418c1c19b5c4c096947ce6',
             'dataset_revision':'469f8c659c5e67ebb6b9e70118fbad80e5a056ea',
             'manifest':'MANIFEST.json','report':'README_BW01_ZH.md','table':'RESULTS.tsv','jobs':'JOBS.json',
             'qualification_scope':'One published B-W01 task. Original four arms plus two fixed serialization diagnostics, no selection. Not an author cold-harness or full benchmark certificate.',
             'critical_boundaries':['Public same-axis calibration/evaluation overlap','Encoder-only retention',
                 'Finite LoRA baseline, not mathematical gradient upper bound','Native S+ ceiling differs from tied healthy denominator',
                 'Exact recorded direct-output residual is slightly below 4; real rank theorem is not an FP64 all-parameter certificate'],
             'weights_excluded':True,'git_refs_updated_by_this_agent':False}
jsave(ROOT/'INTEGRATION.json',integration)

# Explicit roots and exclusions: private original assets and raw parameter carriers never enter this list.
selected={p for p in ROOT.iterdir() if p.is_file() and p.name not in {'MANIFEST.json'}}
selected.update(p for p in (ROOT/'recovered').iterdir() if p.is_file())
selected.update(p for p in (ROOT/'evidence').iterdir() if p.is_file() and p.name not in {'manifest_binary_1.json','read_small_metadata_files.json'})
selected.update(p for p in BW.iterdir() if p.is_file() and not p.name.endswith('_payload.json'))
selected.update(p for p in (BW/'generation_v2').rglob('*') if p.is_file())
selected.update([BW/'generation/run_generation.py',BW/'generation/SOURCE_LOCK.json'])
selected.update(p for p in (BW/'evaluation').rglob('*') if p.is_file())
selected.update(p for p in (BW/'recovered').iterdir() if p.is_file())
excluded_evidence={'generation_failure_binary_1.json','generation_v2_result_binary_1.json',
                   'evaluation_download_result_binary_1.json','evaluation_result_binary_1.json',
                   'download_files.json','started_markers_1.json'}
selected.update(p for p in (BW/'evidence').iterdir() if p.is_file() and p.name not in excluded_evidence and p.suffix=='.json')
files={str(p.relative_to(ROOT)):{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(selected)}
assert all('private/' not in n and not n.endswith(('.npz','.pt','.safetensors')) for n in files)
manifest={'schema':'msp-bw01-publication-manifest-v1','files':files,'file_count':len(files),
          'total_bytes':sum(x['bytes'] for x in files.values()),
          'source_and_receipt_byte_preservation':True,
          'not_included':['All raw checkpoint/candidate archives','Raw scoring assets containing parameter arrays',
                          'Six evaluation auxiliary receipts containing parameter arrays','Duplicate base64 transfer envelopes'],
          'source_reconstruction_note':'The exact source preparation requests embed all original payload bytes, including the complete failed-v1 and successful-v2 vendor snapshots. Standalone vendor files are included once under generation_v2.'}
jsave(ROOT/'MANIFEST.json',manifest)
print(json.dumps({'file_count':len(files)+1,'bytes_including_manifest':manifest['total_bytes']+(ROOT/'MANIFEST.json').stat().st_size,
                  'manifest_sha256':sha((ROOT/'MANIFEST.json').read_bytes())},sort_keys=True))
