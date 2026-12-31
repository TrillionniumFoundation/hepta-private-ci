"""Compare a fresh run with the sealed summaries. No data files are written."""
import json
from pathlib import Path
from hashlib import sha256
import sys

HERE=Path(__file__).resolve().parent


def check(mode):
    if mode=='window':
        import rehearse as program
        name='WINDOW.json'
    elif mode=='local':
        import evaluate as program
        name='SUMMARY.json'
    else:
        raise ValueError('choose local or window')
    data=(json.dumps(program.run(),sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if data!=(HERE/name).read_bytes():
        raise RuntimeError('summary mismatch')
    print(name,sha256(data).hexdigest())


if __name__=='__main__':
    check(sys.argv[1])
