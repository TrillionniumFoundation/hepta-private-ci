"""An independent fixed-string pass supplements the original token query."""
import gzip,csv,sys,json,hashlib
from audit import Git,read_csv
from pathlib import Path
from collections import defaultdict
d=Path(sys.argv[1])
repo=Git(sys.argv[2])
keys=[b'CellFunctionalRoleV1',b'AgentdTerminalHostV4',b'AgentdIntelligenceInvocationProviderV1',b'CanonicalOwnerPortsV1',b'CellCircuitRoute',b'CellDefinitionV1',b'CellStateOwnerV1']
hits=defaultdict(dict)
for rec in read_csv(d/'sources.csv.gz'):
    h=rec['oid']
    b=repo.read(h,'blob')
    assert hashlib.sha256(b).hexdigest()==rec['sha256']
    for k in keys:
        if k in b:hits[k.decode()][h]=b.count(k)
repo.close()
records={h for key in hits for h in hits[key]}
paths=defaultdict(list)
for row in gzip.open(d/'data/pairs.jsonl.gz'):
    path,mode,h,n=json.loads(row)
    if h in records: paths[h].append([path,n])
with open('identifiers.csv','w')as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['token','blob','occurrences','path','path_mode_heads'])
    for k in sorted(hits):
        print(k,len(hits[k]))
        for h,n in sorted(hits[k].items()):
            for path,a in paths[h]:w.writerow([k,h,n,path,a])
