"""Compare the count identities to explicit voting on all 19^3 prediction triples."""
import itertools, runpy, base64, struct
from pathlib import Path

compare=runpy.run_path(str(Path(__file__).with_name('directions.py')))['replay']
tables={}
counts=[[[0]*19 for _ in range(3)]for _ in range(8)]
actual={(t,m):0 for t in 'FRX' for m in range(8)}
ledgers=[{} for _ in range(8)]
distinct=[0]*8
for i,(f,r,x) in enumerate(itertools.product(range(19),repeat=3)):
    p=i%8
    label=(i*7+i//11)%19
    for j,v in enumerate([f,r,x]):
        counts[p][j][label]+=int(v==label)
    if f==r==x: mode=-1
    elif r==x: mode=0
    elif f==x: mode=1
    elif f==r: mode=2
    else:
        mode=-2
        distinct[p]+=1
    if mode>=0:
        b=x if mode==2 else r
        key=(mode*19+f)*19+b
        item=ledgers[p].setdefault(key,[0,0,0])
        item[0]+=1;item[1]+=int(b==label);item[2]+=int(f==label)
    for tie,mask in actual:
        pick=f
        if mode==-2:pick=dict(F=f,R=r,X=x)[tie]
        if mode>=0 and mask>>mode&1:pick=b
        actual[tie,mask]+=int(label==pick)
def encode(values):
    return base64.b64encode(struct.pack('<19Q',*[(1<<n)-1 for n in values])).decode()
rows=[dict(masks=[encode(a) for a in counts[j]],risk=dict(distinct=distinct[j],
      directions=[[key]+item for key,item in ledgers[j].items()]))for j in range(8)]
data=dict(protocol='P335-v1',stage='complete',outer=[dict(rows=rows[i:i+2])for i in range(0,8,2)],
          locked=[dict(select=2)for i in range(4)])
result=compare(data)
if actual!={(r['tie'],r['mask']):r['hits']for r in result['rows']}:raise ValueError('vote comparison')
print('PASS',19**3,len(actual))
