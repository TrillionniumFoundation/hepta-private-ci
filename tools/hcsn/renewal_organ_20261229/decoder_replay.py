"""Rebuild and compare the receipts. Uses already local data, no downloads."""
from pathlib import Path
from hashlib import sha256
import subprocess,sys,json
ROOT=Path(__file__).resolve().parent


def replay():
    manifest=ROOT/'SHA256SUMS'
    if manifest.exists():
        for line in manifest.read_text().splitlines():
            value,path=line.split('  ')
            if not path.startswith('decoder_'):continue
            if Path(path).name!=path or sha256((ROOT/path).read_bytes()).hexdigest()!=value:
                raise ValueError('local content mismatch '+path)
    data=ROOT/'digits.csv.gz'
    if not data.is_file():raise ValueError('provide local digits.csv.gz as documented')
    receipts={}
    for stem in ('decoder_checks','decoder_score'):
        raw=subprocess.check_output([sys.executable,'-I','-B',stem+'.py'],cwd=ROOT,timeout=360)
        old=(ROOT/(stem+'.json')).read_bytes()
        if json.loads(raw)!=json.loads(old):raise ValueError(stem+' changed, check versions and CPU')
        receipts[stem]=sha256(raw).hexdigest()
    return receipts


if __name__=='__main__':print(json.dumps(replay(),sort_keys=True,indent=1))
