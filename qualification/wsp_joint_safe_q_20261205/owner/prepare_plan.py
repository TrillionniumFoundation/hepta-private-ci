"""Freeze exact inputs and request bytes, without launching any Runtime."""
from pathlib import Path
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import tarfile

from mcp_transport import encoded
from prior_owner_stdio import overlay

ROOT = Path(__file__).resolve().parent
REMOTE = '/home/alex/.local/state/wsp-train64-joint91-ndu-owner-20261205-v1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    old_raw = (ROOT / 'PRIOR_STDIO_PLAN.json').read_bytes()
    assert pin(old_raw)['sha256'] == 'c779516a074d0a035b53de4c35dba9ba42246764beb3af0f61fbaf966a3afa2c'
    old = json.loads(old_raw)
    manifest_raw = (ROOT / 'inputs/INPUT_MANIFEST.json').read_bytes()
    assert pin(manifest_raw)['sha256'] == 'fcd5548758c9efeff79fc11c0482ce000391056e17f071c990c710bb6a52aec7'
    manifest = json.loads(manifest_raw)
    inputs = {}
    for name, expected in manifest.items():
        raw = (ROOT / 'inputs' / name).read_bytes()
        assert pin(raw) == {k: expected[k] for k in ['bytes', 'sha256']}
        inputs[name] = pin(raw)
    source_names = ['PLAN.md', 'prepare_plan.py', 'owner_once.py', 'prior_owner_stdio.py',
                    'mcp_transport.py', 'owned_cleanup.py', 'PRIOR_STDIO_PLAN.json', 'PRIOR_STDIO_RESULT.json']
    sources = {name: pin((ROOT / name).read_bytes()) for name in source_names}
    assert sources['prior_owner_stdio.py']['sha256'] == 'fa2149fe61bf46994c3635e2aba61ac1b5303b58df181f06648255fe6cc379d6'
    assert sources['mcp_transport.py']['sha256'] == 'd5f65b27fed20ba79b4829f6e2422756bfc2eae542f108006de3759b0ef02d31'
    assert sources['owned_cleanup.py']['sha256'] == 'e8f7d4e07f0b42c089458207c85eee4873d099cddac391cb5f172044ea1c9c4c'
    plan = {k: old[k] for k in ['binary_bytes', 'binary_path', 'binary_sha256', 'build_result_path',
        'build_result_sha256', 'implementation_sha256', 'source_manifest_path', 'source_manifest_sha256',
        'source_root', 'runtime_env']}
    plan.update(schema='hepta.train64.joint91.two-half-owner-plan.v1', remote=REMOTE,
                frozen_utc=datetime.now(timezone.utc).isoformat(), execution_sources=sources, inputs=inputs,
                input_manifest_sha256=pin(manifest_raw)['sha256'],
                trained_sha256=inputs['trained.json']['sha256'], candidate_sha256=inputs['candidate.json']['sha256'],
                environment_reference_sha256=inputs['environment.json']['sha256'],
                prior_native_result_sha256=inputs['prior_native_RESULT.json']['sha256'],
                host='pocket4', cpu_quota_percent=100, memory_max_bytes=2*1024**3, nice=19,
                outer_timeout_seconds=660, latest_effect_start_elapsed_seconds=120,
                per_rpc_maximum_seconds=420, native_math_deadline_seconds=30,
                pre_effect_rollback_disk_reserve_bytes=64*1024**2,
                model_refits=0, entropy_draws=0, candidate_reselection=False)
    base, candidate, packet = [(ROOT / 'inputs' / n).read_bytes() for n in ['trained.json', 'candidate.json', 'environment.json']]
    original = overlay(base)
    common = {'operation': 'roundtrip', 'profile': 'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1',
        'expected_implementation_sha256': plan['implementation_sha256'],
        'environment_reference': {'packet_json': packet.decode(), 'expected_packet_sha256': plan['environment_reference_sha256']},
        'path': REMOTE + '/output/fixtures/true-trained.safetensors', 'expected_sha256': pin(original)['sha256'],
        'checkpoint_json': base.decode(), 'expected_checkpoint_sha256': plan['trained_sha256'],
        'candidate_checkpoint_json': candidate.decode(), 'expected_candidate_checkpoint_sha256': plan['candidate_sha256'],
        'maximum_update_l2_norm': 128., 'declared_edit_cost': 0., 'minimum_net_gain': 0.}
    prior = json.loads((ROOT / 'inputs/prior_native_RESULT.json').read_bytes())
    halves = []
    for first in [0, 32]:
        ordinals = list(range(first, first+32))
        worlds = [{'public_json': (ROOT / 'inputs' / ('world_%02d.json' % i)).read_text(),
                   'expected_public_sha256': inputs['world_%02d.json' % i]['sha256']} for i in ordinals]
        request = encoded(dict(common, worlds=worlds))
        assert len(request) <= 3*1024**2
        halves.append({'label': 'half_%02d_%02d' % (first, first+31), 'start': first, 'ordinals': ordinals,
                       'native_states': sum(prior['worlds'][i]['states'] for i in ordinals),
                       'augmented_states': sum(prior['worlds'][i]['ndu_native_quality']['augmented_states'] for i in ordinals),
                       'typed_request_bytes': len(request), 'typed_request_sha256': pin(request)['sha256']})
    assert [h['augmented_states'] for h in halves] == [99061, 100870]
    plan['halves'] = halves
    raw = encoded(plan)
    with (ROOT / 'PLAN.json').open('xb') as f:
        f.write(raw)
    payload = io.BytesIO()
    members = [ROOT / n for n in source_names] + [ROOT / 'PLAN.json'] + sorted((ROOT / 'inputs').iterdir())
    with tarfile.open(fileobj=payload, mode='w') as archive:
        for path in members:
            data = path.read_bytes()
            item = tarfile.TarInfo(str(path.relative_to(ROOT)))
            item.size, item.mtime, item.mode = len(data), 0, 0o600
            archive.addfile(item, io.BytesIO(data))
    stage = gzip.compress(payload.getvalue(), mtime=0)
    (ROOT / 'STAGE.tar.gz').write_bytes(stage)
    receipt = {'plan': pin(raw), 'stage': pin(stage), 'members': len(members), 'remote': REMOTE, 'halves': halves}
    (ROOT / 'STAGE.json').write_bytes(encoded(receipt))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
