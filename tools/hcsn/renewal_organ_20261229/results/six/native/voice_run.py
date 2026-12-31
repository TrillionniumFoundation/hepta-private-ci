"""Run against pinned resources, write one compact JSON to stdout."""
from pathlib import Path
import os,json,sys,tempfile
os.umask(0o077)
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from voice_derive import start
def main(base):
    with tempfile.TemporaryDirectory(dir=HERE)as temp:
        r,c,k,f=start(base,Path(temp))
        from voice_decode import all_tests
        r['decoder']=all_tests(c,k,f)
        r['counters']=k.stats
        r['native_scalar_calls']=r['affine_exports']+sum(k.stats[n]for n in ('mac_calls','bias_adds','path_adds','hdiff_adds'))
        return r
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2,allow_nan=False))
