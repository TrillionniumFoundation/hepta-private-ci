"""Recover the private split under the content lock. No label extraction."""
import os,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from sheet_split import write,perform,check
from sheet_run import SPLIT
if __name__=='__main__':
    os.umask(0o077)
    folder=Path(sys.argv[1])
    mapping,manifest=perform(folder/'verified400.tar.gz')
    check(manifest['split_sha']==SPLIT and manifest==json.loads((ROOT/'sheet_division.json').read_bytes()),'partition changed')
    out=folder/'work';out.mkdir(exist_ok=True,mode=0o700)
    check(write(out/'split.json',mapping)==SPLIT,'split order')
    print(json.dumps(manifest,sort_keys=True))