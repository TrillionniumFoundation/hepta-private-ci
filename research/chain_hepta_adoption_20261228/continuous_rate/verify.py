from pathlib import Path
import json,runpy,base64,zlib,hashlib
from decimal import localcontext
P=Path(__file__).resolve().parent
def j(f):return json.loads((P/f).read_bytes())
def check(x):
    if not x:raise ValueError('numeric comparison')
cloud=j('compute.json')
check(cloud['submission']['state']=='REJECTED' and cloud['submission']['outcome']['compute_succeeded']==False)
local=json.loads(zlib.decompress(base64.b64decode((P/'rog.b64').read_bytes(),validate=True)))
check(runpy.run_path(str(P/'euler377.py'))['execute']()==local)
native=j("native.json")
c,y,h=runpy.run_path(str(P/'compare.py'))['generate']()
check(hashlib.sha256(c).hexdigest()==native['input'] and hashlib.sha256(y).hexdigest()==native['exact']==native['native'])
check(h==local['output_sha']==native['coeff'] and native['cases']==c.count(b'\n')==20748)
with localcontext() as ctx:
    ctx.prec=76
    scores=runpy.run_path(str(P/'spectrum.py'))['audit']()
    check(scores==j('metrics.json'))
print('PASS',local['rows'],native['cases'],len(scores['grid']))
