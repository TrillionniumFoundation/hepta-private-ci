"""Single-process local reproduction. No network calls or persistent sample logs."""
import contextlib
import json
from pathlib import Path
import sys
import tempfile

import evaluate
import report
from sources import TASKS, HERE


@contextlib.contextmanager
def command(out, args):
    original = sys.argv
    try:
        sys.argv = [original[0], *(str(v) for v in args)]
        with out.open('w') as stream, contextlib.redirect_stdout(stream):
            yield
    finally:
        sys.argv = original


def compare(fresh, saved):
    if fresh['pins'] != saved['pins']:
        raise ValueError('different source or plan pin')
    for name in TASKS:
        new, old = fresh['tasks'][name],saved['tasks'][name]
        for item in ('network', 'full_corpus', 'coverage'):
            if new[item] != old[item]:
                raise ValueError(f'{name} different {item}')
        if new['evaluated']['rows_sha256'] != old['evaluated']['rows_sha256']:
            raise ValueError(f'{name} different cases, decoding or score')


def main():
    if len(sys.argv) != 3:
        raise SystemExit('Usage: python -B reproduce.py LOOPED_CHECKOUT DATA_PARENT')
    root=Path(sys.argv[1])
    data=Path(sys.argv[2])
    if not (root/'weights/run.py').is_file() or not (data/'bbeh').is_dir():
        raise SystemExit('Missing local checkout')
    with tempfile.TemporaryDirectory(prefix='.local-logic-',dir=HERE) as td:
        a, b, c = [Path(td)/name for name in ('pilot','extension','combined')]
        args = [root, '--data-root', data]
        with command(a,args):
            evaluate.main()
        with command(b,[*args,'--extension',HERE/'extension.json']):
            evaluate.main()
        with command(c,[root,a,b,'--data-root',data]):
            report.main()
        fresh=json.loads(c.read_text())
    compare(fresh,json.loads((HERE/'results.json').read_text()))
    print(json.dumps(fresh,indent=1))


if __name__ == '__main__':
    main()
