#!/usr/bin/env python3
"""Reproduce live adapter/header bindings without loading a model or Torch.

Usage: python compare_live_adapters.py EVIDENCE_ROOT HISTORICAL_SOURCE_NPZ OUTPUT
The output is create-only. Inputs are SHA-bound historical/private evidence.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import struct
from zoneinfo import ZoneInfo

import numpy as np


def pin(p):
    b = p.read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def tensors(p, sha):
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == sha
    n = struct.unpack('<Q', raw[:8])[0]
    assert 0 < n <= 16384 and 8+n <= len(raw)
    h = json.loads(raw[8:8+n])
    body = raw[8+n:]
    out, spans = {}, []
    for k,v in h.items():
        if k == '__metadata__':
            continue
        assert v['dtype'] == 'F32'
        a,b = v['data_offsets']
        assert 0 <= a <= b <= len(body) and b-a == 4*math.prod(v['shape'])
        out[k] = np.frombuffer(body[a:b], dtype='<f4').reshape(v['shape']).copy()
        assert np.isfinite(out[k]).all()
        spans.append((a,b))
    spans.sort()
    assert spans[0][0] == 0 and spans[-1][1] == len(body)
    assert all(a[1] == b[0] for a,b in zip(spans,spans[1:]))
    return out


def compare(a,b):
    assert a.shape == b.shape and a.dtype == b.dtype
    d = a.astype(np.float64)-b.astype(np.float64)
    return {'shape': list(a.shape),
            'raw_words_identical': bool(np.array_equal(a.view(np.uint32),b.view(np.uint32))),
            'changed_numeric_coordinates': int(np.count_nonzero(a != b)),
            'changed_F32_words': int(np.count_nonzero(a.view(np.uint32) != b.view(np.uint32))),
            'factor_max_abs_delta_diagnostic_only': float(np.abs(d).max(initial=0)),
            'factor_delta_l2_not_effective_matrix_norm': float(np.linalg.norm(d.ravel()))}


def date(ms):
    d = datetime.fromtimestamp(ms/1000, timezone.utc)
    return {'UTC': d.isoformat(), 'America_New_York': d.astimezone(ZoneInfo('America/New_York')).isoformat()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('evidence_root',type=Path)
    ap.add_argument('historical_source_npz',type=Path)
    ap.add_argument('output',type=Path)
    a = ap.parse_args()
    r = a.evidence_root
    t = json.loads((r/'04_adapters/payload_stdout.json').read_text())
    s = json.loads((r/'03_checkpoints/payload_stdout.json').read_text())
    q = json.loads((r/'02_progress/payload_stdout.json').read_text())
    runtime = json.loads((r/'05_runtime_parity/payload_stdout.json').read_text())
    paths = {'latest':r/'private/latest_94a8.adapter.safetensors',
             'previous':r/'private/previous_f8f7.adapter.safetensors',
             'parent':r/'private/parent_52ad.adapter.safetensors'}
    hashes = {'latest':'94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0',
              'previous':'f8f71a43303e13208411ecfe340ee1f5e4b87c4fef33545b6deb5b530c452032',
              'parent':'52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'}
    arrays = {k:tensors(p,hashes[k]) for k,p in paths.items()}
    assert pin(a.historical_source_npz)['sha256'] == '1b1e62af65cbc5f050278ecd9a624b3e676d89c1314ffd8009e1697b9185b73c'
    with np.load(a.historical_source_npz,allow_pickle=False) as z:
        h = {k:z[k].copy() for k in z.files}
    source_match = {k:compare(v,h['source_factor__'+k]) for k,v in arrays['latest'].items()}
    parent_match = {k:compare(v,h['parent_factor__'+k]) for k,v in arrays['parent'].items()}
    assert all(x['raw_words_identical'] for x in source_match.values())
    assert all(x['raw_words_identical'] for x in parent_match.values())
    from_runtime_parent = {k:compare(v,h['parent_factor__'+k]) for k,v in arrays['latest'].items()}
    from_previous = {k:compare(v,arrays['previous'][k]) for k,v in arrays['latest'].items()}
    changed = sum(x['changed_numeric_coordinates'] for x in from_runtime_parent.values())
    latest = t['latest_candidates'][0]['candidate']
    assert latest['sha256'] == '4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9'
    assert changed == latest['selected']['changed_parameters'] == 2251
    assert latest['selected']['adapter_sha256'] == hashes['latest']
    assert s['base_tensor_header_and_hash']['sha256'] == '9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
    assert len(runtime['source_files']) == 6 and all(x['matches_config_pin'] for x in runtime['source_files'])
    assert runtime['ACT_mask'] == {'rows':[0,1],'columns':list(range(64)),'rank':1,'coordinate_count':128}
    quote = q['source_health']['selected']
    out = {
        'schema':'wsp77ebb.live.historical-checkpoint-byte-binding.v2',
        'code':pin(Path(__file__)),
        'numpy_version':np.__version__,
        'recovery_note':'Recomputed from exact tool-log bytes after executor /tmp reset; original numerical conclusions reproduced; adoption scope narrowed explicitly.',
        'inputs':{k:{'path':str(p),**pin(p)} for k,p in paths.items()},
        'historical_snapshot':{'path':str(a.historical_source_npz),**pin(a.historical_source_npz)},
        'live_payloads':{str(p.relative_to(r)):pin(p) for p in sorted(r.glob('0*/payload_stdout.json'))},
        'latest_identity':{
            'job_id':t['latest_candidates'][0]['job_id'],
            'candidate_internal_id':latest['selected']['candidate_id'],
            'candidate_file_sha256':latest['sha256'],
            'adapter_sha256':hashes['latest'],
            'created':date(latest['selected']['created_at_ms']),
            'age_days_at_read':(int(t['unix_ns'])/1e6-latest['selected']['created_at_ms'])/86400000,
            'promotion_not_demonstrated_in_inspected_records':True,
            'external_deployment_paths_exhaustively_inspected':False},
        'parameter_counts':{k:sum(v.size for v in d.values()) for k,d in arrays.items()},
        'latest_six_factors_vs_historical':source_match,
        'parent_four_factors_vs_historical':parent_match,
        'latest_vs_runtime_initialized_parent':from_runtime_parent,
        'changed_parameter_count_matches_candidate_record':changed,
        'latest_vs_previous_candidate':from_previous,
        'parent_disk_has_ACT_factors':False,
        'runtime_initialized_ACT_A_and_zero_B_bound_separately_by_historical_capture':True,
        'base':{k:v for k,v in s['base_tensor_header_and_hash'].items() if k!='tensors'},
        'six_runtime_sources_rehashed_and_match':True,
        'runtime_source_files':runtime['source_files'],
        'latest_authoritative_quote':date(quote['latest_source_quote_ms']),
        'quote_age_days_at_read':quote['latest_quote_age_ms']/86400000,
        'next_calendar_eligibility_not_worker_admission':date(s['status'][0]['data']['next_training_at_ms']),
        'scope':{'four_historical_states_bound_to_same_latest_completed_parameter_bytes':True,
                 'new_hidden_capture':False,'new_episode':False,'new_model_forward':False,
                 'new_quality_or_NDU_result':False,'production_mutations':False,
                 'all_current_inputs_covered':False,'all_runtime_sources_rehashed':False}}
    with a.output.open('x') as f:
        json.dump(out,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')
    print(json.dumps({'output':str(a.output),**pin(a.output),'all_live_source_words_match':True,
                      'changed_parameters':changed,'latest_vs_previous_counts':{k:v['changed_numeric_coordinates'] for k,v in from_previous.items()}}))


if __name__ == '__main__':
    main()
