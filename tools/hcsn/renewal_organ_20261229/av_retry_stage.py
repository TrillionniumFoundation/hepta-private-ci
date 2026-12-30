"""Create a NEW offline test workspace. Do not modify the pinned input tree."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE=Path(__file__).resolve().parent


def stage(base,target):
    if base.resolve()==target.resolve() or target.exists():
        raise ValueError('choose a new destination')
    pins=json.loads((HERE/'av_retry_pins.json').read_text())
    sources={}
    for root,records in ((base,pins['base']),(HERE,pins['overlay'])):
        for name,want in records.items():
            path=root/name
            if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
                raise ValueError('unexpected path')
            data=path.read_bytes()
            if sha256(data).hexdigest()!=want:
                raise ValueError('source mismatch '+name)
            sources[name]=data
    target.mkdir()
    for name,data in sources.items():
        p=target/name
        p.parent.mkdir(exist_ok=True,parents=True)
        with p.open('xb') as out:
            out.write(data)
    print('staged',len(sources),'source and test files')


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('usage: python3 av_retry_stage.py BASE NEW_DIRECTORY')
    stage(Path(sys.argv[1]),Path(sys.argv[2]))
