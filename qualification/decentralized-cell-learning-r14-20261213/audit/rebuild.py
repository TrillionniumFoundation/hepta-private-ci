"""Regenerate compact object inventories from the two frozen ref sets."""
import csv
import gzip
from pathlib import Path
import sys
import tempfile

from scan import BASE, HERE, scan

sys.path.insert(0,str(BASE))
import walk


def main():
    # CWD has two directories called hepta and chain. Only fetched objects are read.
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)
        walk.D=work
        for repo in ('chain','hepta'):
            with (HERE/(repo+'_tips.csv')).open() as fd:
                rows=list(csv.DictReader(fd))
            (work/(repo+'.refs')).write_text(''.join(r['commit']+'\t'+r['ref']+'\n' for r in rows))
            walk.paths(repo,repo)
            with gzip.open(work/(repo+'_tips.csv.gz'),'rt') as fd:
                assert rows==list(csv.DictReader(fd))
            saved=(HERE/(repo+'.json')).read_bytes()
            scan(repo,work,'--fetch' in sys.argv)
            assert saved==(HERE/(repo+'.json')).read_bytes(),repo
        print('checked')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    main()
