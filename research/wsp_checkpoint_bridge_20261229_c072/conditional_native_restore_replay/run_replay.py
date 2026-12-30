"""Known historical replay only; verify frozen modules before importing them."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import types

KNOWN_HISTORICAL_REPLAY = True


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    raw = (root / 'PROTOCOL.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.protocol_sha256:
        raise RuntimeError('FROZEN_PROTOCOL_SHA_MISMATCH')
    protocol = json.loads(raw)
    names = ['replay_support', 'native_transport', 'historical_quality', 'replay_engine']
    paths = ['run_replay.py'] + [name + '.py' for name in names]
    if set(protocol['source_files_sha256']) != set(paths):
        raise RuntimeError('EXACT_EXECUTABLE_SOURCE_SET_REQUIRED')
    sources = {}
    for name in paths:
        path = root / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
            raise RuntimeError('REGULAR_BOUNDED_SOURCE_REQUIRED')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != protocol['source_files_sha256'][name]:
            raise RuntimeError('FROZEN_SOURCE_SHA_MISMATCH')
        sources[name] = data
    modules = {}
    for name in names:
        module = types.ModuleType(name)
        module.__file__ = str(root / (name + '.py'))
        sys.modules[name] = module
        exec(compile(sources[name + '.py'], module.__file__, 'exec'), module.__dict__)
        modules[name] = module
    return modules['replay_engine'].run(protocol, hashlib.sha256(raw).hexdigest())


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.exit(main())
