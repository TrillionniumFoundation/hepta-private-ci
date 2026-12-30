"""Byte-exact reconstruction from frozen source dependencies. No archived score used for decisions."""
from pathlib import Path
from hashlib import sha256
import json,os,sys,subprocess
ROOT=Path(__file__).resolve().parent


def main():
    env=os.environ.copy()
    if len(sys.argv)==2:env['AV_PERIOD_DEPS']=str(Path(sys.argv[1]).resolve())
    elif len(sys.argv)>2:raise ValueError('expected [path_to_renewal_organ_20261229]')
    meta=ROOT/'av_period_manifest.json'
    if meta.is_file():
        for file,expected in json.loads(meta.read_bytes()).items():
            if sha256((ROOT/file).read_bytes()).hexdigest()!=expected:raise ValueError(file)
    checked={}
    for module in ('av_period_proof','av_period_score','av_posterior_score','av_period_lemmas'):
        out=subprocess.check_output([sys.executable,'-I','-B',module+'.py'],env=env,cwd=ROOT,timeout=360)
        if (ROOT/(module+'.json')).read_bytes()!=out:raise ValueError('mismatch '+module)
        checked[module]=sha256(out).hexdigest()
    return checked


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
