"""Bounded immutable artifact parts on the already-owned Colab profile."""
import hashlib
import json
import logging
import os
from pathlib import Path
import sys

import input_transfer as original


def run():
    os.umask(0o077)
    os.environ['XDG_RUNTIME_DIR'] = '/run/user/1000'
    os.environ['DBUS_SESSION_BUS_ADDRESS'] = 'unix:path=/run/user/1000/bus'
    logging.disable(logging.CRITICAL)
    root = original.ROOT
    manifest = json.loads((root/'PARTS_MANIFEST.json').read_text())
    data = original.LOCAL.read_bytes()
    assert len(data) == original.SIZE and hashlib.sha256(data).hexdigest() == original.SHA
    assert manifest['archive_bytes'] == len(data) and manifest['archive_sha256'] == original.SHA
    assert len(manifest['parts']) == 41
    chunks = root/'input_chunks'
    chunks.mkdir(mode=0o700, exist_ok=True)
    assert not chunks.is_symlink()
    offset = 0
    for i, part in enumerate(manifest['parts']):
        assert part['index'] == i and 0 < part['bytes'] <= 65536
        assert part['remote_path'] == f'/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_{i:02}.bin'
        raw = data[offset:offset+part['bytes']]
        assert hashlib.sha256(raw).hexdigest() == part['sha256']
        local = chunks/f'part_{i:02}.bin'
        if local.exists():
            assert not local.is_symlink() and local.read_bytes() == raw
        else:
            original.publish(f'input_chunks/part_{i:02}.bin', raw)
        offset += len(raw)
    assert offset == len(data)
    sys.path.insert(0, str(original.RELEASE))
    import account_launcher
    from manage_colab import private_read
    from hepta_colab import OfficialSDKProvider, Profile
    account = account_launcher.configure('tomas', json.loads(account_launcher.CONFIG.read_text()))
    path, _ = account_launcher.scoped_profile(account, 'tomas', original.KEY, 'run', ['status'])
    profile = Profile(**private_read(path))
    provider = OfficialSDKProvider(profile)
    verified = []
    current = None
    stage = 'BEGIN'
    try:
        for part in manifest['parts']:
            current = part['index']
            identity = {**part, 'profile_hash': profile.fingerprint, 'endpoint': profile.endpoint,
                        'kernel_id': profile.kernel_id, 'session_id': profile.session_id}
            verified_path = root/f'PART_{current:02}.VERIFIED.json'
            if verified_path.exists():
                old = json.loads(verified_path.read_text())
                assert all(old[k] == v for k, v in identity.items())
                verified.append(old)
                continue
            admitted_path = root/f'PART_{current:02}.PUT_ADMITTED.json'
            stage = 'READ_EXISTING'
            try:
                observed = provider.read_bytes(part['remote_path'])
            except FileNotFoundError:
                observed = None
            if observed is None:
                if admitted_path.exists():
                    raise RuntimeError('ADMITTED_PART_NOT_OBSERVED_NO_REPLAY')
                original.publish(admitted_path.name, original.canonical({**identity, 'status': 'PUT_MAY_HAVE_BEEN_SENT', 'put_attempts': 1}))
                stage = 'PUT_ONCE'
                provider.contents.upload(str(chunks/f'part_{current:02}.bin'), part['remote_path'])
                stage = 'COMPLETE_READBACK'
                observed = provider.read_bytes(part['remote_path'])
            assert len(observed) == part['bytes'] and hashlib.sha256(observed).hexdigest() == part['sha256']
            result = {**identity, 'status': 'COMPLETE_PART_READBACK_VERIFIED'}
            original.publish(verified_path.name, original.canonical(result))
            verified.append(result)
            print(json.dumps({'verified_part': current, 'bytes': part['bytes'], 'sha256': part['sha256']}), flush=True)
        receipt = {'schema': manifest['schema'], 'status': 'ALL_41_PARTS_FULL_READBACK_VERIFIED',
                   'archive_bytes': len(data), 'archive_sha256': hashlib.sha256(data).hexdigest(),
                   'profile_hash': profile.fingerprint, 'parts': verified, 'original_whole_put_replayed': False,
                   'scientific_executions': 0}
        if not (root/'PARTS_TRANSFER_VERIFIED.json').exists():
            original.publish('PARTS_TRANSFER_VERIFIED.json', original.canonical(receipt))
        print(json.dumps({'status': receipt['status'], 'archive_sha256': receipt['archive_sha256'], 'verified_parts': len(verified)}), flush=True)
    except BaseException as error:
        failure = {'status': 'PART_TRANSFER_INCOMPLETE_DO_NOT_DISPATCH_SCIENCE', 'part': current,
                   'stage': stage, 'error_type': type(error).__name__, 'verified_parts': len(verified),
                   'put_admitted': current is not None and (root/f'PART_{current:02}.PUT_ADMITTED.json').exists(),
                   'automatic_retry': False, 'original_whole_put_replayed': False}
        name = f'PART_{current:02}.FAILURE.json' if current is not None else 'PARTS_START_FAILURE.json'
        if not (root/name).exists():
            original.publish(name, original.canonical(failure))
        print(json.dumps(failure), flush=True)
        raise SystemExit(2)
    finally:
        provider.close()


if __name__ == '__main__':
    run()
