"""Check all row outputs of the standalone executable against big integer arithmetic."""
from pathlib import Path
import json,runpy,subprocess,sys


def run(binary):
    o=runpy.run_path(str(Path(__file__).with_name('oracle.py')))
    rows=list(o['cases']())
    pairs=subprocess.run([binary],check=True,timeout=45,capture_output=True,
        input=''.join(' '.join(map(str,v))+'\n' for v in rows).encode())
    for i,(row,out) in enumerate(zip(rows,pairs.stdout.splitlines(),strict=True)):
        if tuple(map(int,out.split()))!=o['step'](*row):
            raise ValueError(i)
    ref=o['summary']()
    if pairs.stderr or o['sha256'](pairs.stdout).hexdigest()!=ref['output_sha']:
        raise ValueError("stream")
    return ref


if __name__=='__main__':
    print(json.dumps(run(str(Path(sys.argv[1]).resolve())),sort_keys=True))
