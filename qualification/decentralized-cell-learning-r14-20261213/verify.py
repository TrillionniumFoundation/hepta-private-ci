"""Check the archived results. Optional --chain and --tau load trusted, pinned upstream files."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

D = Path(__file__).resolve().parent
OLD = D.parent/'decentralized-cell-learning-r13-20261212'


def execute(path,*args,expect=None):
    print(path,flush=True)
    got=subprocess.check_output([sys.executable,'-B',str(D/path),*map(str,args)],cwd=D)
    if expect:
        if got != (D/expect).read_bytes():
            raise RuntimeError('different replay output: '+str(path))
    else:
        print(got.decode()[:500])


def validate():
    for repo in ['hepta','chain']:
        with (D/'audit'/(repo+'_tips.csv')).open() as f:
            rows=list(csv.DictReader(f))
        z=json.loads((D/'audit'/(repo+'.json')).read_text())
        assert z['refs']==len(rows)==len(set(x['ref'] for x in rows))
        assert z['commits']==len(set(x['commit'] for x in rows))
        assert z['roots']==len(set(x['tree'] for x in rows))
        assert z['file_occurrences']==sum(int(x['blobs']) for x in rows)
        assert sum(z['counts'].values())==z['objects_read']
        assert sum(z['sizes'].values())==z['bytes_read']
        assert z['head']==next(r['commit'] for r in rows if r['ref']=='refs/heads/main')
    if (D/'SHA256SUMS').exists():
        for line in (D/'SHA256SUMS').read_text().splitlines():
            key,filename=line.split('  ',1)
            assert hashlib.sha256((D/filename).read_bytes()).hexdigest()==key,filename
    assert len(list(csv.DictReader((D/'audit'/'obligations.csv').open())))==57


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--chain',type=Path)
    p.add_argument('--tau',type=Path)
    p.add_argument('--train-circuit',action='store_true')
    args=p.parse_args()
    for x in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS']:
        os.environ[x]='1'
    for x in ['R13','R14']:
        os.environ.pop(x,None)
    validate()
    with TemporaryDirectory() as folder:
        out=Path(folder)
        execute('outcome/replay.py',out,*([args.tau.resolve()] if args.tau else []))
        for key in ['paired.csv','result.json']+(['panel.json'] if args.tau else []):
            assert (out/key).read_bytes()==(D/'outcome'/key).read_bytes()
        if args.tau:
            execute('shadow/anchors.py',args.tau.resolve(),expect='shadow/terminal.csv')
        execute('outcome/sparse.py',expect='outcome/sensitivity.json')
        execute('outcome/single_arm.py',expect='outcome/one.json')
        execute('outcome/allocate.py',expect='outcome/allocation.json')
        execute('shadow/test_node.py')
        execute('shadow/demo.py',expect='shadow/result.json')
        execute('distill/run.py',out/'distill.json')
        assert (out/'distill.json').read_bytes()==(D/'distill/result.json').read_bytes()
        execute('edit/check.py')
        execute('circuit/check.py',*(['--train'] if args.train_circuit else []))
        if args.chain:
            execute('chain/verify_chain.py',args.chain.resolve())
            execute('chain/outcome_join.py',args.chain.resolve(),expect='chain/results.json')
    print('PASS',dict(archive_reextract=bool(args.tau),chain=bool(args.chain),
                      circuit_retrained=args.train_circuit))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    main()
