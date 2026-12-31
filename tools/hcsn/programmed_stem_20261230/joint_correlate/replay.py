"""Full application replay with fresh displays and source checks."""
from pathlib import Path
import hashlib,json,sys

HERE=Path(__file__).resolve().parent


def checked():
    for p,h in json.loads((HERE/'INPUTS.json').read_text())['source'].items():
        if hashlib.sha256((HERE.parent/p).read_bytes()).hexdigest()!=h:
            raise ValueError('changed source '+p)


if __name__=='__main__':
    sys.path.insert(0,str(HERE))
    checked()
    from check import inspect
    from trial import run
    result,rows=run(Path(sys.argv[1]))
    verified=inspect(result,rows)
    print(json.dumps(dict(report_matches=result==json.loads((HERE/'REPORT.json').read_text()),
                          records_match=rows==json.loads((HERE/'TRACES.json').read_text()),
                          summary=verified),indent=1,sort_keys=True))
