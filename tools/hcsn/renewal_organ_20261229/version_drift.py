"""Offline source isolation checks. Every changed source must fail before importing it."""
from pathlib import Path
import json,sys,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from version_stage import stage,check,LEGACY,STEM

def perform(current,legacy):
    pins=json.loads((ROOT/'version_sources.json').read_text())
    normal=0
    denied=0
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        copy=folder/'source'
        base=copy/'tools/hcsn'
        for name in pins:
            dest=base/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            original=legacy if name.startswith(LEGACY) else current
            dest.write_bytes((original/'tools/hcsn'/name).read_bytes())
        for version in ('v1','v2','mismatch'):
            orig=folder/version
            stage(copy,orig,version,copy)
            normal+=1
            try:
                stage(copy,orig,version,copy)
            except ValueError as e:
                check(str(e)=='expected a new directory','repeated build')
            else:
                raise AssertionError('overwrote existing target')
            for name in pins:
                if name.startswith(LEGACY) and version!='v1':
                    continue
                p=base/name
                raw=p.read_bytes()
                # Flip one bit, including in inputs that will be replaced by the overlay.
                p.write_bytes(bytes([raw[0]^1])+raw[1:])
                destination=folder/'denied'
                try:
                    stage(copy,destination,version,copy)
                except ValueError as e:
                    check(str(e)==name and not destination.exists(),'source error')
                    denied+=1
                else:
                    raise AssertionError('accepted changed source')
                finally:
                    p.write_bytes(raw)
    return dict(normal=normal,reuse_rejections=normal,bit_flips_denied=denied)

if __name__=='__main__':
    print(json.dumps(perform(*(Path(p) for p in sys.argv[1:])),sort_keys=True,indent=2))
