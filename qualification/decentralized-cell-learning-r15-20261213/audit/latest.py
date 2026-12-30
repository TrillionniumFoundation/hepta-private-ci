"""Replay the original R14 source filters over a new immutable reference list."""
from pathlib import Path
import csv, gzip, json, sys, tempfile
ROOT = Path(__file__).resolve().parent
OLD = ROOT.parents[1] / 'decentralized-cell-learning-r14-20261213' / 'audit'
sys.path.insert(0, str(OLD))
import scan
sys.path.insert(0, str(scan.BASE))
import walk

def main(repo, live=None):
    assert repo in ('chain','hepta')
    with tempfile.TemporaryDirectory(dir='.') as tmp:
        walk.D=Path(tmp)
        target=ROOT/'updated'
        scan.HERE=target
        scan.BASE=walk.D/"prior"
        scan.BASE.mkdir()
        base=repo+'_tips.csv'
        dest=walk.D/(repo+'.refs')
        if live:
            dest.write_bytes(Path(live).read_bytes())
        else:
            rows=csv.DictReader((target/base).open())
            dest.write_text(''.join(r['commit']+'\t'+r['ref']+'\n' for r in rows))
        walk.paths(repo, repo)
        data=gzip.decompress((walk.D/(base+'.gz')).read_bytes())
        (target/base).write_bytes(data.replace(b'\r\n',b'\n'))
        with gzip.open(scan.BASE/(base+'.gz'),'wb') as f:
            f.write((ROOT/base).read_bytes())
        scan.scan(repo, walk.D, download=True)

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with assertions enabled')
    main(*sys.argv[1:])
