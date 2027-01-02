"""SOURCE_ONLY assembly: exact plaintext literals, no imports of runtime modules."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
REMOTE = '/home/qian-qi/ndu-r399-machine-mix-282018-v1'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def literal(text):
    for delimiter in ("'''", '"""'):
        if delimiter not in text:
            return 'r' + delimiter + text + delimiter
    return repr(text)


def main():
    names = ['saved_tensor_io', 'saved_reconstruction_words', 'saved_tensor_codec',
             'machine_mix_common', 'machine_checkpoint', 'machine_mix_bindings',
             'machine_mix_replay', 'machine_mix_exact', 'machine_mix_publish', 'machine_mix_inference']
    sources = {'source/' + name + '.py':(ROOT/'source'/(name+'.py')).read_bytes().decode('utf-8') for name in names}
    owner = 'owner/MACHINE_MIX_WORKER.py'
    sources[owner] = (ROOT/owner).read_bytes().decode('utf-8')
    base = 'science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/'
    original = ['global_ndu_training_round_v1/training_models.py',
                'global_ndu_training_round_v1/training_meter.py',
                'global_ndu_training_round_v1/context_stream.py',
                'content_ndu_gradient_v1/model_data.py',
                'content_ndu_gradient_v1/prepare_train_batch4.py',
                'image_reconstruction/image_models.py',
                'speech_reconstruction/speech_models.py', 'text_models.py']
    paths = [base + name for name in original] + [
        'science_repo/tools/hcsn/direct_stem_20261227/upstream/' + name for name in ('config.py','model.py')]
    for name in paths:
        sources[name] = (ROOT/'original42'/name).read_bytes().decode('utf-8')
    inputs = {p.name:pin(p.read_bytes()) for p in sorted((ROOT/'compact_inputs').iterdir())}
    assert len(inputs) == 6 and sum(x['bytes'] for x in inputs.values()) == 8156017
    assert all(x['bytes'] <= 4 << 20 for x in inputs.values())
    config = dict(colab_request_id='ndu-r399-machine-mix-282018-colab-qiqian-v1',
                  rog_request_id='ndu-r399-machine-mix-282018-rog-v1',
                  inputs=inputs, sources={name:pin(text.encode()) for name,text in sources.items()})
    template = (ROOT/'owner/BOOTSTRAP_TEMPLATE.py').read_bytes().decode('utf-8')
    pieces = [template.rstrip()+'\n\nCONFIG = '+repr(config)+'\nSOURCES = {\n']
    for name,text in sources.items():
        pieces.append(repr(name)+': '+literal(text)+',\n')
    pieces.append('}\n\nif __name__ == "__main__":\n    bootstrap(CONFIG, SOURCES)\n')
    capsule = ''.join(pieces).encode()
    assert len(capsule) <= 262144, (len(capsule), 'source cap')
    artifacts = [f'RAW{i:02}.part' for i in range(9)] + [f'RESULT{i:02}.part' for i in range(8)] + [
        'ORIGINAL_SOURCE.py','INPUT_BINDING.json','BOOTSTRAP.json','RUN_FREEZE.json',
        'PUBLICATION.json','WORKER_STATUS.json']
    assert len(artifacts) == 23 and len(artifacts)+2 <= 32
    private_manifest = dict(schema='hepta-private-input-manifest-v1', owning_task=config['colab_request_id'],
        is_private=True, license_name='UserAuthorizedDerivedResearch', total_bytes=8156017,
        files=[dict(name=name,path=REMOTE+'/inputs/'+name,**expected) for name,expected in inputs.items()])
    plan_args = ['plan','--request-id',config['colab_request_id'],'--source',REMOTE+'/SOURCE.py',
        '--provider','colab','--account','qiqian','--accelerator','cpu','--timeout','600',
        '--private-input-manifest',REMOTE+'/PRIVATE_INPUT_MANIFEST.json',
        '--colab-resource-profile','private-ml-cpu600-as16g-art96m-v1','--colab-private-inputs-cpu600-v1']
    for name in artifacts:
        plan_args += ['--artifact',name]
    plan_args += ['--json']
    requests = dict(schema='hepta.machine-mix.normal-requests.source-only.v1',
        source=pin(capsule), private_manifest=private_manifest, artifacts=artifacts,
        plan=dict(host='rog',executable='/home/qian-qi/.local/bin/hepta-compute',args=plan_args,
            idempotency_key='ndu-r399-machine-mix-plan-282018-v1',timeout_seconds=180,
            cpu_quota_percent=100,memory_max_bytes=1 << 30,nice=15),
        execute=dict(host='rog',executable='/home/qian-qi/.local/bin/hepta-compute',
            args=['execute','--request-id',config['colab_request_id']],
            idempotency_key='ndu-r399-machine-mix-execute-282018-v1',timeout_seconds=900,
            cpu_quota_percent=100,memory_max_bytes=1 << 30,nice=15),
        inspect=dict(host='rog',executable='/home/qian-qi/.local/bin/hepta-compute',
            args=['inspect','--request-id',config['colab_request_id']],
            idempotency_key='ndu-r399-machine-mix-inspect-282018-v1',timeout_seconds=180,
            cpu_quota_percent=100,memory_max_bytes=1 << 30,nice=15),
        native_request_requires_frozen_new_binding_and_review=True, dispatched=False)
    result = dict(schema='hepta.machine-mix.capsule-source-only.v1', source=pin(capsule),
        embedded_members=config['sources'], member_count=len(sources),
        source_template=pin(template.encode()), physical_inputs=inputs,
        input_bytes=8156017, input_capacity=8 << 20, input_remaining=(8 << 20)-8156017,
        original_full42_historical_source_identity_separate=True, scientific_imports=0,
        torch_imports=0, model_forward_calls=0, AST_calls=0)
    outputs = {'SOURCE.py':capsule, 'SOURCE_MEMBERS.json':(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode(),
        'PRIVATE_INPUT_MANIFEST.json':(json.dumps(private_manifest,sort_keys=True,separators=(',',':'))+'\n').encode(),
        'NORMAL_REQUESTS.json':(json.dumps(requests,sort_keys=True,separators=(',',':'))+'\n').encode()}
    dest = ROOT/'capsule_source_v3'
    dest.mkdir(mode=0o700, exist_ok=False)
    for name,raw in outputs.items():
        (dest/name).write_bytes(raw)
        (dest/name).chmod(0o600)
    print(json.dumps(dict(directory=str(dest),source=pin(capsule),members=len(sources),
        inputs=8156017,explicit_artifacts=len(artifacts)),sort_keys=True))


if __name__ == '__main__':
    main()
