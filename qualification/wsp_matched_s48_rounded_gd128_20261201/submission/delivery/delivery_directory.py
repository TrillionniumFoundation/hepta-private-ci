"""Create one private byte-transfer directory and its durable intent; no dispatch."""
import hashlib
import json
import os
import resource
import stat
import sys

ROOT = '/var/tmp/hepta_matched_gd128_private_delivery_4cbd_20261201_v1'
INTENT = {
    'schema': 'hepta.matched-gd128.private-byte-delivery-intent.v1',
    'directory': ROOT,
    'filename': 'Hepta_Matched_S48_GD128_Private_Prepared_20261201.zip',
    'bytes': 400290,
    'sha256': '6249dd7bbf008167ca96efe3ad60cfdf7b9f37ec471ef77321ed109f3af6b4b7',
    'publish_mode': 'create-only',
    'stage_identity': 'wsp-matched-gd128-kaggle-source-stage-20261201-4cbd-v1',
    'provider_dispatches': 0,
    'scientific_calls': 0,
}


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
    os.umask(0o077)
    if len(sys.argv) != 1:
        raise ValueError('NO_ARGUMENTS_ALLOWED')
    parent = os.open('/var/tmp', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    root_fd = None
    intent_fd = None
    try:
        # Existing or symlinked names are not adopted; preserve them and stop.
        basename = ROOT.rsplit('/', 1)[1]
        os.mkdir(basename, mode=0o700, dir_fd=parent)
        os.fsync(parent)
        root_fd = os.open(basename, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                          dir_fd=parent)
        st = os.fstat(root_fd)
        if not stat.S_ISDIR(st.st_mode) or stat.S_IMODE(st.st_mode) != 0o700:
            raise ValueError('DIRECTORY_IDENTITY_OR_MODE')
        body = (json.dumps(INTENT, sort_keys=True, separators=(',', ':')) + '\n').encode()
        if len(body) > 4096:
            raise ValueError('INTENT_CAP')
        intent_fd = os.open('INTENT.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                            os.O_NOFOLLOW, 0o600, dir_fd=root_fd)
        offset = 0
        while offset < len(body):
            count = os.write(intent_fd, body[offset:])
            if count <= 0:
                raise OSError('SHORT_WRITE')
            offset += count
        os.fsync(intent_fd)
        os.close(intent_fd)
        intent_fd = None
        os.fsync(root_fd)
        os.fsync(parent)
        print(json.dumps({'schema': 'hepta.matched-gd128.private-byte-directory-result.v1',
                          'status': 'PREPARED', 'directory': ROOT,
                          'intent_bytes': len(body),
                          'intent_sha256': hashlib.sha256(body).hexdigest(),
                          'provider_dispatches': 0, 'scientific_calls': 0},
                         sort_keys=True), flush=True)
    finally:
        if intent_fd is not None:
            os.close(intent_fd)
        if root_fd is not None:
            os.close(root_fd)
        os.close(parent)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps({'status': 'FAILED_PREFIX', 'error_type': type(exc).__name__,
                          'error': str(exc)[:512], 'provider_dispatches': 0,
                          'scientific_calls': 0}, sort_keys=True), file=sys.stderr, flush=True)
        raise
