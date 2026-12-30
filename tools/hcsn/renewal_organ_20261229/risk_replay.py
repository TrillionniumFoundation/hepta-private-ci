"""Offline reproduction. CPython 3.10+ with standard library only."""
from hashlib import sha256
from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parent


def main():
    hashes=ROOT/'SHA256SUMS'
    if hashes.exists():
        for line in hashes.read_text().splitlines():
            digest,name=line.split('  ')
            if Path(name).name!=name or sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
                raise ValueError('bad checksum '+name)
    checks={}
    for out,source,flags in [('risk_protocol','risk_cases',[]),
                             ('risk_reserve_protocol','risk_reserve',['--freeze']),
                             ('risk_bounds','risk_bounds',[]),
                             ('risk_gate','risk_gate',[]),
                             ('risk_score','risk_score',[]),
                             ('risk_reserve','risk_reserve',[])]:
        raw=subprocess.check_output([sys.executable,'-I','-B',source+'.py',*flags],
                                    cwd=ROOT,timeout=420)
        old=(ROOT/(out+'.json')).read_bytes()
        if json.loads(raw)!=json.loads(old):raise ValueError('mismatch '+out)
        checks[out]=sha256(old).hexdigest()
    return checks


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
