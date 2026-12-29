"""Build only public data for static, independent content reads."""
from pathlib import Path
import json,runpy
D=Path(__file__).resolve().parent
m=runpy.run_path(str(D/'model.py'))
a,x,w=m['sources']()
n=a['windows'][-1]
cuts=n['chosen']
m['need'](n['width']==271 and cuts==[13,16],'selection')
parts=[]
for i,t in enumerate(w):
    P=m['matrix_parts'](t,int(i>0),cuts)
    m['need'](m['sha'](P[0])==n['receipts'][i]['manifest'],'header')
    parts.append([q.hex()for q in P])
print(json.dumps(dict(roots=[m['sha'](bytes.fromhex(piece[0]))for piece in parts],features=x,parts=parts),separators=(',',':'),sort_keys=True))
