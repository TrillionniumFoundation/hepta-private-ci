"""One immutable research input uploaded through the admitted official Colab SDK."""
import hashlib
import json
import logging
import os
from pathlib import Path
import stat
import sys

RELEASE = Path('/home/qian-qi/.local/share/hepta-colab/releases/20261109-scoped-profiles-v4')
LOCAL = Path('/home/qian-qi/.local/share/hepta-kaggle/workloads/neuron3fa20261201confirmationb/Hepta_Analytic_Belief_Cloud_Confirmation_Inputs_20261201.zip')
REMOTE = '/content/hepta_neuron3fa_confirmb_8f08d17f9262fc50.inputs.zip'
SHA = '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967'
SIZE = 2677399
KEY = 'neuron3fa-confirmb-colab-v1'
ROOT = Path(__file__).resolve().parent


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode()


def publish(name, data):
    path = ROOT/name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    os.environ['XDG_RUNTIME_DIR'] = '/run/user/1000'
    os.environ['DBUS_SESSION_BUS_ADDRESS'] = 'unix:path=/run/user/1000/bus'
    logging.disable(logging.CRITICAL)
    sys.path.insert(0, str(RELEASE))
    import account_launcher
    from manage_colab import private_read
    from hepta_colab import OfficialSDKProvider, Profile
    entry = account_launcher.configure('tomas', json.loads(account_launcher.CONFIG.read_text()))
    profile_path, _ = account_launcher.scoped_profile(entry, 'tomas', KEY, 'run', ['status'])
    profile = Profile(**private_read(profile_path))
    descriptor = os.open(LOCAL, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        assert stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
        data = stream.read(SIZE+1)
    assert len(data) == SIZE and hashlib.sha256(data).hexdigest() == SHA
    identity = {'schema': 'hepta-colab-immutable-input-v1', 'provision_key': KEY,
                'profile_hash': profile.fingerprint, 'endpoint': profile.endpoint,
                'kernel_id': profile.kernel_id, 'session_id': profile.session_id,
                'remote_path': REMOTE, 'bytes': SIZE, 'sha256': SHA}
    provider = OfficialSDKProvider(profile)
    try:
        try:
            previous = provider.read_bytes(REMOTE)
        except FileNotFoundError:
            previous = None
        if previous is not None:
            assert len(previous) == SIZE and hashlib.sha256(previous).hexdigest() == SHA
            if not (ROOT/'INPUT_TRANSFER_VERIFIED.json').exists():
                publish('INPUT_TRANSFER_VERIFIED.json', canonical({**identity, 'status': 'VERIFIED_EXISTING_SAME_BYTES'}))
            print(json.dumps({'status': 'VERIFIED_EXISTING_SAME_BYTES', 'sha256': SHA, 'bytes': SIZE}))
            return
        if (ROOT/'INPUT_PUT_ADMITTED.json').exists():
            raise RuntimeError('PREVIOUS_PUT_NOT_OBSERVED_NO_REPLAY')
        publish('INPUT_PUT_ADMITTED.json', canonical({**identity, 'status': 'PUT_MAY_HAVE_BEEN_SENT', 'put_attempts': 1}))
        # Official ContentsClient bulk artifact upload, not the old 64 KiB control-message API.
        provider.contents.upload(str(LOCAL), REMOTE)
        observed = provider.read_bytes(REMOTE)
        assert len(observed) == SIZE and hashlib.sha256(observed).hexdigest() == SHA
        publish('INPUT_TRANSFER_VERIFIED.json', canonical({**identity, 'status': 'UPLOADED_COMPLETE_READBACK_VERIFIED'}))
        print(json.dumps({'status': 'UPLOADED_COMPLETE_READBACK_VERIFIED', 'sha256': SHA, 'bytes': SIZE}))
    finally:
        provider.close()


if __name__ == '__main__':
    try:
        main()
    except BaseException as exc:
        # Provider exception URLs can carry authentication: only a bounded type is public.
        failure = {'status': 'NOT_VERIFIED_DO_NOT_DISPATCH_SCIENCE', 'error_type': type(exc).__name__,
                   'put_admitted': (ROOT/'INPUT_PUT_ADMITTED.json').exists(),
                   'automatic_retry': False}
        if not (ROOT/'INPUT_TRANSFER_FAILURE.json').exists():
            publish('INPUT_TRANSFER_FAILURE.json', canonical(failure))
        print(json.dumps(failure))
        raise SystemExit(2)
