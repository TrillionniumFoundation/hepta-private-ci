from pathlib import Path
import json,zlib,base64
root=Path(__file__).resolve().parent; p=root.parent
allfiles={}
def add(n,f):
 b=f.read_bytes()
 if n in allfiles and allfiles[n]!=b:raise ValueError(n)
 allfiles[n]=b
for i in [189,190]:
 for k in ('delta','mains'):add(k+str(i)+'.json',p/(k+str(i)+'.json'))
 for t in json.loads(allfiles['delta'+str(i)+'.json'])['files']:add(t['filename'],p/('new'+str(i))/t['filename'])
for f in (p/'derivative186/tools/hcsn/direct_stem_20261227/upstream').glob('*.py'):add(f.relative_to(p/'derivative186').as_posix(),f)
n='research/ndu_portfolio_audit_20261228/GENERAL_NDU_SENSITIVITY_ZH.md'
add(n,p/'new183'/n)
raw=base64.b64encode(zlib.compress(json.dumps({k:base64.b64encode(v).decode()for k,v in allfiles.items()},sort_keys=True).encode(),9))
(root/'inputs.zb64').write_bytes(raw)
print(len(raw))
