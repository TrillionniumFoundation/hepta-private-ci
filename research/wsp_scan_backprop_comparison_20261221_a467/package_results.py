"""Public research tree and completed evidence; no source cache or environment copy."""
from pathlib import Path
import datetime,hashlib,json,tarfile
P=Path(__file__).resolve().parent;ROOT=P.parent
PUB=ROOT/'wsp_scan_backprop_comparison_20261221_a467';PUB.mkdir(exist_ok=False)
OLD=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v1')
NEW=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v2');E=NEW/'wsp_scan_bp_work/evidence'
def encoded(x):return (json.dumps(x,indent=2,sort_keys=True)+'\n').encode()
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    with dst.open('xb') as f:f.write(src.read_bytes())
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(encoded(obj))
files=['README.zh-CN.md','ASSET_AUDIT.json','FROZEN_PROTOCOL.json','FROZEN_CPU_PROTOCOL.json',
       'FROZEN_REDUCED_CPU_PROTOCOL.json','FREEZE_RECEIPT.json','REDUCED_FREEZE_RECEIPT.json',
       'CPU_DRIVER_DIFF.patch','REDUCED_CPU_DRIVER_DIFF.patch','CPU_GRID_INTERRUPTION.json',
       'TRAIN_SELECTION_LIMITATION.md','SAVED_CANDIDATE_VERIFICATION.json','EDIT_GEOMETRY.json',
       'prepare_assets.py','cloud_body.py','cpu_body.py','reduced_cpu_body.py',
       'freeze_cloud_protocol.py','freeze_reduced_cpu_protocol.py','run_public_scan_bp.py',
       'run_public_scan_bp_cpu.py','run_reduced_scan_bp_cpu.py','run_cpu_supervisor.py',
       'run_reduced_cpu_supervisor.py','diagnose_cpu_denormals.py','parallel_frozen_family_readout.py',
       'verify_saved_candidates.py','package_results.py']
for name in files:copy(P/name,PUB/name)
copy(ROOT/'weightcode_source_manifest.json',PUB/'SOURCE_MANIFEST.json')
copy(OLD/'DENORMAL_DIAGNOSTIC.json',PUB/'DENORMAL_DIAGNOSTIC.json')
copy(OLD/'stderr.log',PUB/'failures/unavailable_time_command.stderr.txt')
for name in ('BASE_QUALIFICATION.json','RUNTIME.json','PROTOCOL.json'):
    copy(OLD/'wsp_scan_bp_work/evidence'/name,PUB/'failures/original_cpu_grid'/name)
for path in E.rglob('*.json'):copy(path,PUB/'training_evidence'/path.relative_to(E))
for name in ('result.json','START_RECEIPT.json','PROCESS_RECEIPT.json','stdout.log','stderr.log'):
    copy(NEW/name,PUB/'training_process'/name)
for name in ('PROTOCOL.json','PROGRESS.json'):
    copy(NEW/'independent_readout'/name,PUB/'parallel_readout'/name)
parallel=json.loads((NEW/'independent_readout/PROGRESS.json').read_bytes())
write(PUB/'parallel_readout/INTERRUPTION.json',{'reason':'All three official immutable selections equal the existing base; stop repeated base inference and reuse the byte-verified prior cache. The changed same257 model is scored in a separately authorized once-only event.',
      'stop_utc':'2026-12-22T02:13:02+00:00','control_exit_code':130,'last_durable_progress':parallel,
      'in_flight_call_final_status':'unknown','full_process_cpu_seconds':None,'new_candidate_score_completed':False,
      'optimizer_steps':0,'gradient_calls':0,'original_1200second_event_preserved':True})
for name in ('readout.py','supervise.py','PROTOCOL.json','PATCH.json','BUNDLE_MANIFEST.json',
             'RESULT.json','RECONSTRUCTION.json','PROCESS_RECEIPT.json','FORWARD_LEDGER.jsonl'):
    copy(P/'same257_readout'/name,PUB/'same257_readout'/name)
upstream=OLD/'wsp_scan_bp_work/upstream'
for name in ('LICENSE','weightcode/baselines/fit/seqgrad.py','weightcode/baselines/fit/scanrefs.py',
             'weightcode/common/identity.py','weightcode/models/transformer.py','weightcode/evalkit/scanskill.py'):
    copy(upstream/name,PUB/'upstream'/name)
failures=[]
for ordinal,name in enumerate(('CLOUD_PLAN_QIQIAN_REJECTED.private.json','CLOUD_PLAN_TOMAS_REJECTED.private.json'),1):
    receipt=json.loads((P/name).read_bytes());body=json.loads(receipt['text']);ev=body['error']['details']['evaluation'];c=ev['candidates'][0]
    failures.append({'ordinal':ordinal,'provider':c['provider'],'error_code':body['error']['code'],
         'ready':c['ready'],'active_runtime_count':c['active_runtime_count'],'blockers':c['blockers'],
         'observed_at':c['observed_at'],'completed_at':c['completed_at'],'elapsed_seconds':ev['elapsed_seconds'],
         'stage':'plan, before allocation','training_dispatched':False,'existing_runtime_adopted':False})
write(PUB/'RESOURCE_FAILURES.json',{'schema':'public-scan-resource-attempts-v1','colab_plan_failures':failures,
       'kaggle_readiness':'All three configured account probes returned ready=false with HTTP_ERROR; no Kaggle job was submitted',
       'account_identifiers_and_credentials_omitted':True,'unknown_ROG_readiness_probe':'Read-only PTY acknowledgement unresolved; not used as cloud-eligibility evidence',
       'training_fallback':'Isolated CPU venv, torch2.9.1+cpu, numpy2.3.5','final_readout':'Original desktop CPU/NumPy2.5.4; no GPU used'})
verification=json.loads((P/'SAVED_CANDIDATE_VERIFICATION.json').read_bytes())
readout=json.loads((P/'same257_readout/RESULT.json').read_bytes())
wsp=json.loads((ROOT/'weightcode_scan_evidence/heldout_readout.json').read_bytes())
training=json.loads((NEW/'result.json').read_bytes())
process=json.loads((NEW/'PROCESS_RECEIPT.json').read_bytes())
final={'schema':'scan-short-bp-versus-direct-final-comparison-v1','status':'completed_bounded_short_run_comparison_with_all_failures_retained',
       'full_official_grid_reproduced':False,'original_CLI_reproduced':False,'training_candidates_completed':8,
       'known_completed_training_updates':80,'known_completed_training_backwards':80,'interrupted_first_attempt_extra_counts':'unknown',
       'official_selected_procedures':verification['official_selected_procedures'],
       'same257_live_readout':readout,'published_direct_wsp_readout':wsp,
       'model_identity':{'parent':'9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc',
          'direct':'6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0',
          'same257':readout['child_params_sha256']},
       'training_process_counts':training['counts'],'training_process_receipt':process,
       'parallel_inference_last_durable_counts':parallel['counts'],
       'test_labels_used_for_fit_or_selection':False,'strict_unseen_test_inputs_claimed':False,
       'equal_information_or_edit_norm_comparison_claimed':False,'all_training_methods_impossible_claimed':False,
       'binary_training_evidence':pin((NEW/'evidence.tar.gz').read_bytes()),
       'stronger_baseline_limitations':['Full8point/dev-selected grid not completed','Rule-generated supervision not compared','One checkpoint and seed','Update magnitudes not matched','Seven rejected raw training candidates have no complete test readout'],
       'generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
write(PUB/'FINAL_COMPARISON.json',final);write(P/'FINAL_COMPARISON.json',final)
manifest={'files':[{'path':str(f.relative_to(PUB)),**pin(f.read_bytes())} for f in sorted(PUB.rglob('*')) if f.is_file()]}
write(PUB/'PUBLIC_ARTIFACT_MANIFEST.json',manifest)
archive=ROOT/'scan_bp_public_evidence_20261221_a467.tar.gz'
with tarfile.open(archive,'x:gz',compresslevel=6) as tar:
    tar.add(PUB,arcname='research')
    tar.add(NEW/'evidence.tar.gz',arcname='binary/training_evidence.tar.gz')
    tar.add(P/'same257_readout/PREDICTIONS.npz',arcname='binary/same257_predictions.npz')
    tar.add(P/'same257_readout/base_predictions.npz.gz',arcname='binary/cached_base_predictions.npz.gz')
receipt={'publication_tree':str(PUB),'public_files':len(manifest['files'])+1,'public_bytes':sum(x['bytes'] for x in manifest['files']),
         'archive':{'path':str(archive),**pin(archive.read_bytes())},'private_inputs_included':False,'source_cache_or_venv_duplicated':False}
write(P/'PACKAGE_RECEIPT.json',receipt)
print(json.dumps(receipt))
