"""Rebuild from an existing local 97-source tree and the checked HIA v9 compiler. No source retrieval."""
from pathlib import Path
import argparse,sys,tempfile,json,hashlib,subprocess
from build_local import D,prepare,build,sha

def packed(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def rebuild(source,deps):
    assert __debug__ and source.is_dir() and deps.is_dir()
    from experiment import exercise
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        root=Path(tmp)
        idx=prepare(root/'rust',source)
        assert json.loads((D/'INDEX.json').read_bytes())==json.loads(packed(idx))
        binary=build(root/'rust')
        print('offline compile',len(idx['entries']),'sources',binary.stat().st_size,'executable bytes',flush=True)
        return exercise(root,deps)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--deps',type=Path,required=True)
    v=p.parse_args()
    for n,h in json.loads((D/'MANIFEST.json').read_text()).items():
        assert sha((D/n).read_bytes())==h,n
    data,times=rebuild(v.source.resolve(),v.deps.resolve())
    assert data==json.loads((D/'RESULTS.json').read_bytes())
    print('All static receipts, fault checks and byte comparisons matched')
    print(json.dumps(times,sort_keys=True))
if __name__=='__main__':main()
