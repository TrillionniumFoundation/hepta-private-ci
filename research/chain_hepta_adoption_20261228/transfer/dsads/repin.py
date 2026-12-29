"""Pin fresh local DSADS measurements explicitly while preserving the recorded scripts."""
from pathlib import Path
import hashlib
import sys

HERE=Path(__file__).resolve().parent
RECORDED = {
    'frozen': '6ff4780a327d79ca376055f23a647b057c0d9942f980f9a5b6e15dd180e55fbe',
    'evaluation': 'b1d29f952e859c96449f907c1a6b5334996848b2e2a5e97590b1b43c5ef5ef06',
    'selection': '16d0c6b9df1eb8a8de8a6dd4db2979d88d460940e2d9899d87d8b7c06d83481e',
}


def main(root, *pins):
    if len(pins)==2:
        files=[root/'study/frozen.json',root/'study/evaluation.json']
        labels=['frozen','evaluation']
        target='subsets.py'
    elif len(pins)==1:
        files=[root/'mix/results.json']
        labels=['selection']
        target='measure.py'
    else:
        raise ValueError('supply frozen and evaluation, or just results')
    source=(HERE/'mix'/target).read_text()
    for path,key,pin in zip(files,labels,pins):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=pin or source.count(RECORDED[key])!=1:
            raise ValueError(key)
        source=source.replace(RECORDED[key],pin)
    (root/'mix').mkdir(exist_ok=True)
    with (root/'mix'/target).open('x') as f:
        f.write(source)
    print(target,hashlib.sha256(source.encode()).hexdigest())


if __name__=='__main__':
    main(Path(sys.argv[1]),*sys.argv[2:])
