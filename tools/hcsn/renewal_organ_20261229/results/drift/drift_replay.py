"""Exact local receipt replay. CPython 3.12, NumPy 1.26.4, no network."""
from pathlib import Path
from hashlib import sha256
import sys,subprocess,json
ROOT=Path(__file__).resolve().parent


def replay():
    manifest=ROOT/'SHA256SUMS'
    if manifest.exists():
        for row in manifest.read_text().splitlines():
            expected,name=row.split('  ')
            if Path(name).name!=name or sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
                raise ValueError('source changed '+name)
    spec=json.loads((ROOT/'drift_protocol.json').read_bytes())
    for k,v in spec['input_digests'].items():
        if not (ROOT/k).is_file() or sha256((ROOT/k).read_bytes()).hexdigest()!=v:
            raise ValueError('expected pinned public data file '+k)
    out={}
    for name,src,args in [('drift_protocol','drift_score',['--freeze']),
                          ('drift_score','drift_score',[]),
                          ('drift_bound','drift_bound',[]),
                          ('drift_matched','drift_matched',[]),
                          ('drift_policy','drift_policy',[])]:
        raw=subprocess.check_output([sys.executable,'-I','-B',src+'.py',*args],
                                    cwd=ROOT,timeout=400)
        if raw!=(ROOT/(name+'.json')).read_bytes():raise ValueError('receipt mismatch '+name)
        out[name]=sha256(raw).hexdigest()
    return out


if __name__=='__main__':print(json.dumps(replay(),sort_keys=True,indent=1))
