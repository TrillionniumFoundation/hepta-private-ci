"""Freeze a smaller timed baseline before fitting or reading any test scores."""
from pathlib import Path
import ast,datetime,difflib,hashlib,json

P=Path(__file__).resolve().parent
old=json.loads((P/'FROZEN_CPU_PROTOCOL.json').read_bytes())
f=dict(old)
f.update(schema='hepta-public-scan-reduced-cpu-backprop-v1',frozen_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
         computation_wall_seconds=480,step_checkpoints=[10],planned_training_steps=80,
         planned_candidate_snapshots=8,planned_complete_torch_forward_calls=90)
f['parent_cpu_protocol_sha256']=hashlib.sha256((P/'FROZEN_CPU_PROTOCOL.json').read_bytes()).hexdigest()
f['selector']=f['selector'].replace('eight grid snapshots','two grid snapshots')
f['resource_amendment']={
    'reason':'Two clear cloud plan refusals and measured CPU cost make the full2400step grid infeasible. Original grid was interrupted before any completed trajectory or heldout scoring. Preserve the failure; do not extend to fill steps.',
    'learning_rates':[0.001,0.01], 'steps_per_trajectory':10,
    'official_supports_unchanged':True,'optional_same257_support_unchanged':True,
    'fit65_labels_unchanged':True,'selector_unchanged':True,'no_candidate_or_test_score_used_to_design_reduction':True,
    'torch_denormal_flush_for_training':True,'numpy_scorer_denormal_flush':False,
    'numerical_change_disclosed':'Fixed65row input-only probe found max absolute gradient change4.81482486096809e-35 from enabling denormal flushing; this is a documented CPU numerical mode, not byte-identical original CPU training.',
    'original_grid_failure_record_sha256':hashlib.sha256((P/'CPU_GRID_INTERRUPTION.json').read_bytes()).hexdigest(),
    'all_call_counters_persist_before_and_after_calls':True,
    'all_source_and_public_assets_reused_after_hash_reverification':True,
}
f['all_candidate_outputs']='Persist all8 final child-value artifacts and training losses from two10step trajectories per family. Base and candidates selected by the frozen training-CE tuple; final scores for four winners plus fixed WSP and shared base.'
f['selection_rule_differs_from_original']+=' The original8point grid is reduced to two10step candidates per family after an explicitly retained resource failure, before any candidate test scoring.'
f['information_budget_limitations']=list(f['information_budget_limitations'])+[
    'This bounded run has only10steps per trajectory and two candidates per support family; it is not the paper full8candidate grid or a well-tuned upper bound on gradient training.',
    'The interrupted original CPU grid has no persistent partial step counters; its wall duration and this uncertainty are preserved, not reported as zero computation.'
]
body=(P/'cpu_body.py').read_text()
a=body.index('def fetch_archive():')
b=body.index('\ndef record_forward',a)
cache='''def fetch_archive():
    root = Path('/home/agent/.cache/wsp-scan-bp-run-a467-v1/wsp_scan_bp_work/upstream')
    for item in SOURCE_MANIFEST['files']:
        raw = (root / item['path']).read_bytes()
        identity = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\\0' + raw).hexdigest()
        if identity != item['sha']:
            raise ValueError('cached fixed source mismatch: ' + item['path'])
    save('SOURCE_IDENTITY.json', {'repository': SOURCE_MANIFEST['repository'], 'commit': FROZEN['source_commit'],
         'verified_files': len(SOURCE_MANIFEST['files']), 'files': SOURCE_MANIFEST['files'], 'public_cache_reused': True})
    sys.path.insert(0, str(root))
    return root


def persist_progress():
    raw = json_bytes({'phase': PHASE, 'counts': COUNTS, 'wall_seconds': time.monotonic()-WALL_START,
                      'cpu_seconds': time.process_time()-CPU_START})
    target = EVIDENCE / 'LIVE_PROGRESS.json'
    temp = EVIDENCE / 'LIVE_PROGRESS.tmp'
    with temp.open('wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(target)

'''
body=body[:a]+cache+body[b:]
body=body.replace('    group["rows"] += rows\n','    group["rows"] += rows\n    persist_progress()\n')
body=body.replace('    torch.set_num_threads(FROZEN["torch_threads"])\n','    if not torch.set_flush_denormal(True):\n        raise RuntimeError("explicit CPU denormal mode unavailable")\n    torch.set_num_threads(FROZEN["torch_threads"])\n')
body=body.replace('    downloads = WORK / "downloads"\n','    downloads = Path("/home/agent/.cache/wsp-scan-bp-run-a467-v1/wsp_scan_bp_work/downloads")\n')
body=body.replace('        result = old_forward(params, x)\n','        torch.set_flush_denormal(False)\n        try:\n            result = old_forward(params, x)\n        finally:\n            torch.set_flush_denormal(True)\n')
for text in ('COUNTS["optimizer_steps_started"] += 1','COUNTS["optimizer_steps_completed"] += 1',
             'COUNTS["backward_started"] += 1','COUNTS["backward_completed"] += 1'):
    assert text in body
    body=body.replace('        '+text+'\n','        '+text+'\n        persist_progress()\n')
body=body.replace('"device": device_settings, "cuda_version": torch.version.cuda,','"device": device_settings, "torch_training_flush_denormal": True, "numpy_scoring_flush_denormal": False, "cuda_version": torch.version.cuda,')
diff=''.join(difflib.unified_diff((P/'cpu_body.py').read_text().splitlines(True),body.splitlines(True),fromfile='cpu_body.py',tofile='reduced_cpu_body.py')).encode()
f['reduced_driver_diff_sha256']=hashlib.sha256(diff).hexdigest()
source=json.loads((P.parent/'weightcode_source_manifest.json').read_bytes())
wsp=json.loads((P.parent/'weightcode_scan_evidence/sparse_parameter_evidence.json').read_bytes())
script=('FROZEN = '+repr(f)+'\nSOURCE_MANIFEST = '+repr(source)+'\nWSP_PATCH = '+repr(wsp)+'\n'+body).encode()
ast.parse(script.decode())
files={'FROZEN_REDUCED_CPU_PROTOCOL.json':(json.dumps(f,indent=2,sort_keys=True)+'\n').encode(),
       'run_reduced_scan_bp_cpu.py':script,'reduced_cpu_body.py':body.encode(),'REDUCED_CPU_DRIVER_DIFF.patch':diff}
receipt={}
for name,raw in files.items():
    with (P/name).open('xb') as stream:stream.write(raw)
    receipt[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
with (P/'REDUCED_FREEZE_RECEIPT.json').open('xb') as stream:stream.write((json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps(receipt))
