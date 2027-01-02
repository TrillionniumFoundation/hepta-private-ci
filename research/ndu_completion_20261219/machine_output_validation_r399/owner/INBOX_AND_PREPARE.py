"""Exact source-only inbox materialization followed by the pinned data preparer."""
from pathlib import Path
import hashlib
import json
import os
import sys

ROOT = Path('/home/qian-qi/ndu-r399-machine-mix-inbox-282018-v1')
NAMES = {'SOURCE.py', 'PRIVATE_INPUT_MANIFEST.json', 'AUTHORITY.json',
         'PREPARE_MIX.py', 'STAGE_CONFIG.json'}


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    report = dict(schema='hepta.machine-mix.inbox-stage.v1', status='STARTED',
                  files={}, current=None, first_error=None, worker_launches=0,
                  model_calls=0, torch_imports=0)
    try:
        if len(sys.argv) != 3 or not sys.flags.isolated or not sys.dont_write_bytecode:
            raise ValueError('isolated fixed inbox payload identity')
        raw = sys.stdin.buffer.read((1 << 20) + 1)
        if len(raw) > 1 << 20 or pin(raw) != dict(bytes=int(sys.argv[1]), sha256=sys.argv[2]):
            raise ValueError('complete bounded inbox payload')
        payload = json.loads(raw)
        if (set(payload) != {'files', 'prepare_argv'} or set(payload['files']) != NAMES
                or ROOT.exists() or any(p.is_symlink() for p in ROOT.parents)):
            raise ValueError('fresh exact private inbox and five-file inventory')
        originals = {}
        for name, item in payload['files'].items():
            content = item['utf8'].encode('utf-8')
            if pin(content) != item['pin']:
                raise ValueError('exact inbox member bytes')
            originals[name] = content
        module = dict(__name__='machine_mix_prepare_helpers',
                      __file__=str(ROOT / 'PREPARE_MIX.py'))
        exec(compile(originals['PREPARE_MIX.py'], module['__file__'], 'exec'), module)
        v = os.statvfs(ROOT.parent)
        if v.f_bavail * v.f_frsize < 256 << 20:
            raise ValueError('fixed inbox 256 MiB free-space floor')
        os.umask(0o077)
        ROOT.mkdir(mode=0o700, exist_ok=False)
        report['payload'] = pin(raw)
        for name, content in originals.items():
            row = {}
            report['files'][name] = row
            report['current'] = name
            module['write'](ROOT / name, content, row)
        report.update(status='MATERIALIZED_BEFORE_PREPARE', current=None)
        receipt = module['canonical'](report)
        module['write'](ROOT / 'INBOX_RECEIPT.json', receipt, {})
        print(receipt.decode('ascii'), end='', flush=True)
        argv = payload['prepare_argv']
        expected = ['-I', '-S', '-B', str(ROOT / 'PREPARE_MIX.py'),
                    str(ROOT / 'STAGE_CONFIG.json'), str(len(originals['STAGE_CONFIG.json'])),
                    pin(originals['STAGE_CONFIG.json'])['sha256']]
        if argv != expected:
            raise ValueError('exact preparer invocation with no scientific launch')
        os.execve(sys.executable, [sys.executable] + argv, dict(os.environ))
    except BaseException as error:
        message = str(error)
        report.update(status='FAILED', first_error=dict(type=type(error).__name__,
            message=message[:2048], message_complete=len(message) <= 2048,
            complete_message_utf8=pin(message.encode('utf-8', 'surrogatepass'))))
        print(json.dumps(report, sort_keys=True, separators=(',', ':'), ensure_ascii=True), flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
