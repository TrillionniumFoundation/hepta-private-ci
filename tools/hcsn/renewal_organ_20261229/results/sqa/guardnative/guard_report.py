"""Commit whole candidate digests and work statistics without raw questions or traces."""
from pathlib import Path
import json,sys
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from guard_cert import FULL,read,need,sha
def report(full,filtered,dynamic):
    rows=json.loads(read(full,FULL))
    raw=filtered.read_bytes();data=json.loads(raw)
    all_records=data.pop('details')
    trace=sha(json.dumps(all_records,sort_keys=True,separators=(',',':')).encode())
    other=json.loads(dynamic.read_bytes())
    need(other['full_sha256']==data['full_sha256']==FULL and other['native_trace']==trace,'trace receipt')
    need(other['totals']==data['summary'],'aggregate')
    groups=Counter()
    for (op,s,h),(baseOp,b,h0)in zip(all_records,rows['details'],strict=True):
        need(op==baseOp and h0==h,'SHA')
        if not s['newCalls']:groups[op[0]]+=1
    return dict(arms=len(all_records),comparisons=rows['comparisons'],no_recompute=groups,
                full_sha256=FULL,cert_sha256=sha(raw),dynamic_sha256=sha(dynamic.read_bytes()),
                trace_sha256=trace,diagnostics=data)
if __name__=='__main__':
    print(json.dumps(report(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
