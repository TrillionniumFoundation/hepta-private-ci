import sys,os,json
from pathlib import Path
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p))
import main_rebuild as b
import main_compare as c
d=Path('b01_desktop01').resolve()
d.mkdir(mode=0o700)
src=Path('versions-large/v2/0.1B').resolve()
r=b.replay(p,p/'results/version_probe_01.json',src,d,'0.1B')
k=c.compare_work(p,d,src,Path('vprobe_01b_a/v2').resolve(),'01',4)
print(json.dumps(dict(rebuild=r,trial=k,passes=r['passes'] and k['byte_exact']),sort_keys=True,indent=1))
