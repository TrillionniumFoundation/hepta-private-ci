"""Use --train to refit all leaves. Without that flag, replay the archived predictions."""
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import argparse, gzip, json, os, shutil, subprocess, sys
root = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError('Assertions must be enabled')

def package():
    parser = argparse.ArgumentParser()
    parser.add_argument('--train', action='store_true')
    parser.add_argument('--workers', type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    with TemporaryDirectory(dir=root) as td:
        target = Path(td) / 'compose'
        target.mkdir()
        (Path(td) / 'organic').symlink_to(root.parent / 'organic', target_is_directory=True)

        def call(name, *opts):
            subprocess.run([sys.executable, '-B', name + '.py', *map(str, opts)], cwd=target, check=True)
        for p in root.glob('*.py'):
            shutil.copyfile(p, target / p.name)
        if args.train:
            for name in ['train', 'exclude', 'flow', 'indirect']:
                with ThreadPoolExecutor(max_workers=args.workers) as pool:
                    list(pool.map(lambda i: call(name, i, args.workers), range(args.workers)))
                if name in ('train', 'exclude'):
                    call(name)
            call('bound')
        else:
            for p in [*root.glob('*.gz'), root / 'bound.json', root / 'choices.json', root / 'exclusion.json']:
                shutil.copyfile(p, target / p.name)
        for script in ['verify', 'audit', 'support', 'evaluate_flow', 'evaluate_indirect']:
            call(script)
        expected = {'evaluation.json', 'support.json', 'flow.json', 'indirect.json'}
        if args.train:
            expected.update((p.name for p in root.glob('*.json')))
            expected.update((p.name for p in root.glob('*.gz') if not p.name.startswith(('temp', 'contrast'))))

        def data(path):
            b = path.read_bytes()
            return json.loads(gzip.decompress(b) if path.suffix == '.gz' else b)
        for name in sorted(expected):
            if data(root / name) != data(target / name):
                raise RuntimeError('Mismatch in ' + name)
        print('PASS', len(expected), 'frozen outputs from training' if args.train else 'reports from replay')
if __name__ == '__main__':
    package()
