"""Controlled historical artifact handoff; verify frozen code before loading it."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import types

CONTROLLED_HISTORICAL_ARTIFACT_ONLY = True
TASK = Path('/home/qian/hepta-hia-release-e8e4620c-270d-r3/binary-readiness-v1/'
            'ordinary-stdio/workspace/c072-controlled-fresh-recovery-20261230-v1')
MODULES = ('recovery_support', 'recovery_bindings', 'recovery_transport', 'recovery_phases')


def require(value, code):
    if not value:
        raise RuntimeError(code)


def read_frozen(path, cap):
    require(path.resolve(strict=True) == path, 'NONCANONICAL_FROZEN_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                before.st_uid == os.geteuid() and stat.S_IMODE(before.st_mode) == 0o600
                and 0 < before.st_size <= cap, 'PRIVATE_BOUNDED_FROZEN_FILE')
        data = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(identity(before) == identity(after) and len(data) == before.st_size,
                'FROZEN_FILE_CHANGED_DURING_READ')
    return data


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'DUPLICATE_PROTOCOL_KEY')
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--mode', choices=('coordinator', 'patch_handoff', 'recover'), required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{64}', args.protocol_sha256) is not None, 'EXACT_PROTOCOL_SHA')
    require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.platform == 'linux',
            'ISOLATED_NO_SITE_LINUX_REQUIRED')
    root = Path(__file__).resolve().parent
    require(root == TASK and root.resolve(strict=True) == root, 'ONE_DECLARED_TASK_ONLY')
    st = root.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and
            stat.S_IMODE(st.st_mode) == 0o700, 'PRIVATE_TASK_OWNER_MODE')
    raw = read_frozen(root / 'PROTOCOL.json', 65536)
    require(hashlib.sha256(raw).hexdigest() == args.protocol_sha256, 'FROZEN_PROTOCOL_SHA_MISMATCH')
    protocol = json.loads(raw, object_pairs_hook=strict_object,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_PROTOCOL_NUMBER')))
    require(protocol['schema'] == 'hepta.wsp.controlled-fresh-process-recovery.protocol.v1' and
            protocol['controlled_historical_artifact_only'] is True and
            protocol['quality_status'] is None, 'EXACT_CONTROLLED_ARTIFACT_PROTOCOL')
    names = ('run_recovery.py',) + tuple(x + '.py' for x in MODULES)
    require(set(protocol['source_files_sha256']) == set(names), 'EXACT_FIVE_SOURCE_SET')
    sources = {}
    for name in names:
        sources[name] = read_frozen(root / name, 65536)
        require(hashlib.sha256(sources[name]).hexdigest() == protocol['source_files_sha256'][name],
                'FROZEN_SOURCE_SHA_MISMATCH')
    loaded = {}
    for name in MODULES:
        module = types.ModuleType(name)
        module.__file__ = str(root / (name + '.py'))
        sys.modules[name] = module
        exec(compile(sources[name + '.py'], module.__file__, 'exec'), module.__dict__)
        loaded[name] = module
    phase = loaded['recovery_phases']
    if args.mode == 'coordinator':
        return phase.run_coordinator(protocol, args.protocol_sha256)
    return phase.run_phase(args.mode, protocol, args.protocol_sha256)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.exit(main())
