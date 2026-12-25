"""Offline recomputation of the recorded CPU V5 fixture. No model or external call."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import tarfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(kind, values):
    state = hashlib.sha256(('hepta.neuron.shared-encoder.' + kind + '.q24.v1').encode())
    state.update(len(values).to_bytes(8, 'big'))
    for v in values:
        assert type(v) is int
        state.update(v.to_bytes(8, 'big', signed=True))
    return state.hexdigest()


def verify(p, freeze):
    read = lambda name: json.loads((p / name).read_bytes())
    router = read('router-receipt.json')
    manifest = read('hepta-execution-manifest.json')
    assert router['state'] == 'COLLECTED' and router['outcome']['provider_terminal_state'] == 'COMPLETE'
    assert router['outcome']['compute_succeeded'] and router['provider_request_id'] == manifest['request_id']
    assert router['execution_configuration'] == {'visibility':'private_notebook','network':'disabled'}
    assert [e['stage'] for e in router['events'] if e['event']=='effect_intent_persisted'] == ['submit']
    assert router['intent']['accelerator'] == 'cpu' and router['request_id'] == freeze['request_id']
    assert router['intent']['kaggle_model_sources'] == ['qwen-lm/qwen-3/transformers/0.6b/1']
    for row in router['outputs']['files']:
        content = (p / row['name']).read_bytes()
        assert row['bytes'] == len(content) and row['sha256'] == sha(content)
    archive = p / 'objective_qwen_evidence.tar.xz'
    assert sha(archive.read_bytes()) == 'ebbbe0b7eb73687cc84b452820468a19b795d43f2c1866cd4f00226aa0322a3c'
    assert manifest['files'] == [{'bytes':34388,'path':archive.name,'sha256':sha(archive.read_bytes())}]
    with tarfile.open(archive) as tar:
        assert len(tar.getnames()) == len(set(tar.getnames())) == 10
        for m in tar:
            assert m.isfile() and Path(m.name).name == m.name and m.size < 512000
            assert tar.extractfile(m).read() == (p / 'originals' / m.name).read_bytes()
    stdout = (p / 'stdout.log').read_bytes()
    page, = read('provider-log-pages.json')
    assert page['text'].encode() == stdout and not page['redacted'] and page['eof']
    assert page['request_id'] == router['provider_request_id'] and page['notebook_version'] == 1
    assert sha(stdout) == router['outputs']['logs']['stdout']['sha256'] == page['snapshot_sha256']
    r = read('originals/RESULT.json')
    assert [json.loads(e['data']) for e in json.loads(stdout) if e['stream_name']=='stdout'] == [r]
    assert r['ok'] and r['forward_device']=='cpu' and r['verified_asset_count']==9
    assert r['model_loads']==r['forward_attempts']==r['forward_completed']==1
    assert not any(r[k] for k in ('user_episodes','training_updates','new_task_utility_samples',
        'authenticated_agentd_source','resource_limits_changed','managed_weight_bytes_written',
        'package_install_attempts','downloaded_bytes','network_enabled_by_task','old_native_3072_head_used'))
    actual = read('originals/ACTUAL_FORWARD.json')
    assert not actual['native_shared_encoder_owner_executed'] and actual['generation']==5
    encoder = read('originals/ENCODER_IDENTITY.json')
    identity = encoder['identity']
    assert sha(json.dumps(identity,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()) == encoder['encoder_digest'] == r['encoder_digest'] == actual['encoder_digest']
    assert identity['assets']==freeze['assets'] and identity['input_profile']==freeze['input_profile']
    assert identity['output_profile']==freeze['output_profile']==actual['output_profile']
    assert identity['dependencies']==r['dependencies_actual']
    assert dict(identity['dependencies'],python=identity['python'])==freeze['dependencies']
    assert identity['device']=='cpu' and identity['torch_threads']==identity['torch_interop_threads']==1
    assert identity['deterministic_algorithms'] and identity['dtype']=='float32' and identity['attention']=='eager'
    assert sha((p/'originals/SOURCE.py').read_bytes())==freeze['source_sha256']==identity['source_sha256']==r['source_sha256']==router['intent']['source_sha256']
    w = r['managed_weight']
    assert w['verified'] and w['stable_stat_before_after'] and read('originals/MANAGED_WEIGHT.json')==w
    small = read('originals/SMALL_ASSET_VERIFICATION.json')
    assert len(small)==8 and small==r['small_asset_verification'] and all(s['verified'] for s in small)
    pins={s['filename']:(s['bytes_read'],s['actual_sha256']) for s in small}
    pins['model.safetensors']=(w['bytes_read'],w['sha256'])
    assert pins=={s['filename']:(s['bytes'],s['sha256']) for s in freeze['assets']}
    body = (p/'originals/INPUT_FIXTURE.json').read_bytes()
    prompt = read('originals/PROMPT.json')
    assert sha(body)==freeze['fixture_sha256']==prompt['body_sha256'] and len(body)==739
    assert prompt['no_truncation'] and len(prompt['token_ids'])==r['prompt_tokens']==297
    assert prompt['prompt'].count(identity['prompt_prefix']+body.decode())==1
    assert sha(prompt['prompt'].encode())==prompt['prompt_sha256']
    values = [v << 16 for v in body]
    assert values == actual['input_features_q24'] and digest('input',values) == r['input_digest'] == actual['input_digest']
    h=actual['raw_hidden_f32']
    assert len(h)==1024 and all(math.isfinite(x) and struct.unpack('>f',struct.pack('>f',x))[0]==x for x in h)
    norm=math.sqrt(math.fsum(v*v for v in h))
    assert norm == actual['normalization_l2_f64'] and norm>0
    features=[round((v/norm)*(1<<24)) for v in h]
    assert features==actual['feature_vector_q24'] and all(abs(x)<=1<<24 for x in features)
    assert digest('feature',features)==r['feature_digest']==actual['feature_digest']
    error = max(abs(v/norm - x/(1<<24)) for v,x in zip(h,features,strict=True))
    assert error <= 2**-25
    return {'source_sha256':r['source_sha256'],'provider_request_id':router['provider_request_id'],
        'actual_forward_sha256':sha((p/'originals/ACTUAL_FORWARD.json').read_bytes()),
        'asset_bytes':sum(x[0] for x in pins.values()),'input_bytes':len(body),'tokens_recorded':len(prompt['token_ids']),
        'tokenizer_rerun':False,'forward_rerun':False,'actual_recorded_cpu_forwards':1,
        'raw_fp32_values_verified':len(h),'q24_values_recomputed':len(features),'max_abs_dequantization_error':error,
        'normalized_hidden_l2':norm,'dequantized_l2':math.sqrt(sum(v*v for v in features))/(1<<24),
        'encoder_digest':r['encoder_digest'],'input_digest':r['input_digest'],'feature_digest':r['feature_digest'],
        'model_load_seconds':r['model_load_seconds'],'forward_seconds':r['forward_seconds'],
        'weight_sha256_seconds':w['hash_wall_seconds'],'total_program_seconds':r['wall_seconds'],
        'user_episodes':0,'new_task_utility_samples':0,'training_updates':0,'shared_encoder_owner_calls_in_cloud_task':0}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions must be enabled')
    package = Path(__file__).resolve().parent
    evidence, frozen = (map(Path, sys.argv[1:]) if len(sys.argv)>1 else
        (package/'evidence',package/'runtime_receipts/QWEN_MANAGED_SOURCE_FREEZE_V5.json'))
    print(json.dumps(verify(evidence,json.loads(frozen.read_bytes())),indent=2))
