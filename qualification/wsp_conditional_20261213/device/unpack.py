from pathlib import Path
import json,zlib,base64,hashlib,sys
tag,h,s=Path(sys.argv[1]).read_text().split()
b=zlib.decompress(base64.b64decode(s,validate=True))
assert tag=='BUNDLE' and hashlib.sha256(b).hexdigest()==h
a=json.loads(b);Path(sys.argv[2]).write_bytes(b)
if 'arms' not in a:sys.exit(0)
for i,v in enumerate(a['arms']):
 if i<10 or i>27 or i in a['choice'].values():
  print(i,v['name'],*[round(k,6)for k in a['raw'][2][i]],round(a['v8'][2][i][0],6),round(v.get('seconds',0),4))
print(a['choice'],a['counts'])
for i in a['choice'].values():print(i,*[k+':'+str(a['trades'][k][i][:3]+a['trades'][k][i][6:8])for k in ['v8_F','sym10_F','sym25_F','raw_F']])
print('pairs',a['pairs'].get('joint vs adam_ce'))
