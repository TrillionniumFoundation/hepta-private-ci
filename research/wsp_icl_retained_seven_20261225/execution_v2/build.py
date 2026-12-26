"""Freeze the retained-seven protocol and reproducible source-only cloud envelope."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def main():
    assert not (ROOT / 'PROTOCOL.json').exists(), 'Frozen protocol already exists'
    for name in ['driver.py', 'prepare.py']:
        ast.parse((ROOT / name).read_text(), filename=name)
    protocol = {
        'schema': 'hepta-icl-retained-seven-protocol-v2',
        'paper': 'https://arxiv.org/abs/2611.26841',
        'upstream_commit': '82a218c340b4ba32b5f224d552100090cd70a69e',
        'runs': ['antonym_gemini150_s0', 'capital_fable_s2', 'past_tense_fable_p50',
                 'past_tense_astra_s0', 'en_fr_opus_s0', 'times_2_opus_s0', 'add_7_astra_s0'],
        'wordings': ['train', 'qa', 'arrow', 'word_answer'],
        'antonym_component_ablations': ['key_only', 'value_only'],
        'component_definition': {'key_only': 'gate_proj and up_proj edited entries',
                                 'value_only': 'down_proj edited entries'},
        'baseline_cache': 'one unedited model evaluation per unique task and author split seed, six keys',
        'ICL_condition': 'first author training-demo order, evaluated once per task/seed',
        'scoring': 'unchanged author normalized answer prefix scorer; additionally report strict normalized equality on the same generations',
        'decoding': 'unchanged author greedy generation; maximum answer token length computed on train+development+test as upstream',
        'perplexity': 'unchanged author perplexity function, first 24 nonoverlapping 512-token windows from first400000 characters of WikiText2 raw test',
        'model_dtype': 'float32', 'TF32': False, 'required_accelerator': 'T4',
        'accuracy_tolerance': 0.001, 'perplexity_tolerance': 0.01,
        'no_adaptive_tolerance_changes': True,
        'expected_generation_evaluations': 66, 'expected_generation_rows': 9612,
        'expected_perplexity_evaluations': 10, 'expected_edited_model_rollbacks': 9,
        'maximum_forward_calls': 8000,
        'preparation_wall_limit_seconds': 160, 'science_wall_limit_seconds': 480,
        'whole_job_science_deadline_seconds': 560, 'provider_timeout_seconds': 600,
        'provider_priority': 'Colab Tomas after factored-v3 and public diagnosis replay collection and release',
        'resource_profile': 'public-ml-600s-work1g-art32m-v1',
        'transport_revision': {'download_workers': 1, 'max_attempts_per_file': 3, 'retry_http': [429, 502, 503, 504], 'Retry_After': 'honor unless beyond unchanged budget, then fail'},
        'preparation_environment_qualification': 'verify provided Torch CUDA/T4 before downloading public model; recheck in unchanged scientific driver',
        'predecessor_protocol_sha256': 'b7deaa36074b7bd167ebe3bcc2158e6be9ee152d0b87f76427c8483ba59acdc1',
        'public_only_inputs': True, 'new_editor_calls': 0, 'gradient_updates': 0,
        'rollback': 'restore all touched coordinates in finally, including partial apply failure; verify bitwise per edit and full parameter hash after all edits',
        'timeout': 'terminate only this isolated child process; no persistent model checkpoint is written',
        'failure_accounting': 'operation intent before model load/digest/evaluation/parameter writes; generations after each evaluation; forward return snapshot every32; SIGTERM attempts finally rollback; hard-killed unpersisted effects remain unknown',
        'science_claim_boundary': 'seven released retained edits and fixed wording/component ablations, not a reproduction of all224 runs or of the unreleased editing agent',
        'artifacts': ['ICL_EVIDENCE.zip', 'JOB_SUMMARY.json']
    }
    for name, key in [('driver.py', 'driver_sha256'), ('prepare.py', 'prepare_sha256'),
                      ('INPUT_PINS.json', 'input_pins_sha256'), ('WHEELS.json', 'wheels_sha256')]:
        protocol[key] = sha((ROOT / name).read_bytes())
    dump('PROTOCOL.json', protocol)
    members = ['driver.py', 'prepare.py', 'PROTOCOL.json', 'INPUT_PINS.json', 'WHEELS.json']
    buf = io.BytesIO()
    closure = []
    with tarfile.open(fileobj=buf, mode='w:xz') as archive:
        for name in members:
            body = (ROOT / name).read_bytes()
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(body), 0, 0o600
            archive.addfile(info, io.BytesIO(body))
            closure.append({'path': name, 'bytes': len(body), 'sha256': sha(body)})
    compressed = buf.getvalue()
    launcher = '''import base64,hashlib,io,pathlib,runpy,tarfile
archive=base64.b64decode(PAYLOAD,validate=True)
assert hashlib.sha256(archive).hexdigest()==ARCHIVE_HASH
root=pathlib.Path.cwd()/'icl_retained_seven_program_v2'
root.mkdir(exist_ok=False)
with tarfile.open(fileobj=io.BytesIO(archive),mode='r:xz') as stream:
    entries=stream.getmembers()
    assert len(entries)==5
    for entry in entries:
        assert entry.isfile() and entry.name in MEMBERS and '/' not in entry.name
        body=stream.extractfile(entry).read()
        assert len(body)==MEMBERS[entry.name]['bytes']
        assert hashlib.sha256(body).hexdigest()==MEMBERS[entry.name]['sha256']
        with (root/entry.name).open('xb') as f:f.write(body)
runpy.run_path(str(root/'prepare.py'),run_name='__main__')
'''
    launcher = ('PAYLOAD=' + repr(base64.b64encode(compressed).decode()) + '\nARCHIVE_HASH=' +
                repr(sha(compressed)) + '\nMEMBERS=' + repr({x['path']: x for x in closure}) + '\n' + launcher)
    body = launcher.encode()
    assert len(body) <= 262144
    ast.parse(launcher)
    (ROOT / 'SOURCE.py').write_bytes(body)
    dump('BUILD_RECEIPT.json', {'source_bytes': len(body), 'source_sha256': sha(body),
         'archive_bytes': len(compressed), 'archive_sha256': sha(compressed), 'closure': closure,
         'driver_sha256': protocol['driver_sha256'], 'new_model_executions': 0,
         'new_dependency_installs': 0, 'cloud_allocations': 0})
    print(json.dumps({'source_bytes': len(body), 'source_sha256': sha(body), 'members': len(closure)}))


if __name__ == '__main__':
    main()
