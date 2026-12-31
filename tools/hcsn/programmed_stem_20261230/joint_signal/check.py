"""Compare an isolated reproduction against the recorded data. No media publication."""
from pathlib import Path
from hashlib import sha256
import json
import sys
HERE=Path(__file__).resolve().parent


def run(kind):
    for file in ('RUNTIME.sha256','LOCK.sha256'):
        for line in (HERE/file).read_text().splitlines():
            pin,name=line.split()
            if sha256((HERE/name).read_bytes()).hexdigest()!=pin:
                raise ValueError('manifest')
    if kind=='controls':
        import fault_test
        report=fault_test.run()
    elif kind=='dev':
        import score
        report=score.run(False)
    elif kind in ('parent','linked'):
        import validate
        report=validate.check(kind)
    else:
        raise ValueError('use dev, parent, linked or controls')
    result=(json.dumps(report,indent=1,sort_keys=True)+'\n').encode()
    if result!=(HERE/(kind.upper()+'.json')).read_bytes():
        raise RuntimeError('reproduction mismatch')
    print(kind,sha256(result).hexdigest())


if __name__=='__main__':
    run(sys.argv[1])
