"""Check the provider receipts against a local, independent replay of every assigned row."""
import csv,hashlib,json
from pathlib import Path
here=Path(__file__).resolve().parent
def digest(v):return hashlib.sha256(v).hexdigest()
with (here.parent/'circuit'/'hour193.credit.csv').open() as f:
    raw=list(csv.reader(f))[1:]
rows=[a[:2]+list(map(int,a[2:]))for a in raw]
assert len(rows)==1332
for source,name,part in [('colab','left',rows[:666]),('kaggle','right',rows[666:])]:
    ref={'n':len(part),'totals':[sum(v) for v in list(zip(*part))[3:]],
         'sha256':digest(json.dumps(part,separators=(',',':')).encode())}
    target=json.dumps(ref,sort_keys=True).encode()
    entries=(here/(name+'.log')).read_text().splitlines()
    assert entries[0]=='SOURCE '+digest((here/(name+'.job.py')).read_bytes())
    call=[json.loads(s)for s in entries if s.startswith('{')]
    assert len({(r['provider_request_id'],r['request_id'])for r in call})==1
    assert all(r['provider']==source for r in call)
    if call[-1]['state']=='COLLECTED':
        assert call[-1]['outcome']['compute_succeeded']
        assert entries[-1].encode()==b'ARTIFACT '+target
        assert entries[-2]=='HASH '+digest(target)+' '+str(len(target))
        print(name,source,'OK',digest(target))
    else:
        assert name=='right' and call[-1]['state']=='RECONCILIATION_REQUIRED'
        print(name,source,'unresolved. local only',digest(target))
