"""Relate all frozen SQA readouts to the three complete CPU forward receipts."""
from pathlib import Path
from hashlib import sha256
import json
HERE=Path(__file__).resolve().parent
def h(b):return sha256(b).hexdigest()
def run():
    entries=['initial_weights.json']+['bounded/g%d_weights.json'%k for k in range(1,7)]
    entries+=['strict/g1_weights.json','typed1_typed_weights.json','typed2_weights.json','safe/v1_weights.json','cross/x1_weights.json']
    pins={n:t for t,n in (v.split('  ')for v in (HERE/'CONTEST_SHA256SUMS').read_text().splitlines())}
    memo={};ports=[];visit=[]
    for path in entries:
        raw=(HERE/path).read_bytes()
        assert h(raw)==pins['results/sqa/'+path]
        rows=json.loads(raw)['weights'];v=[]
        for k,w in rows.items():
            key=(k,tuple(w))
            if key not in memo:
                memo[key]=len(ports)
                a=[sum(v for b,v in enumerate(w)if i&(1<<b))for i in range(4096)]
                ports.append(h(json.dumps(a,separators=(',',':')).encode()))
            v.append(memo[key])
        visit.append(v)
    assert len(ports)==26
    for tag in ('01','05','1'):
        q=json.loads((HERE/('all_tap_'+tag+'.json')).read_bytes())
        a=json.loads((HERE/('stream_'+tag+'.json')).read_bytes())
        assert q['sha']==h((HERE.parent.parent/'sheet_all_tap.py').read_bytes())
        assert q['n']==4096 and q['columns']==ports and q['versions']==visit and q['nonzero']==336
        assert not any(q['errors']+q['resumed_errors'])and sum(q['erased_errors'])==1606
        assert not q['old_hidden_changes']and not q['old_av_changes']and q['undo']
        assert q['parent']==a['fingerprints']['parent']and q['restored']==a['fingerprints']['split']
        assert all(t[1]==0 for r in q['mixed_compare']for t in r.values())
        assert len(q['max_abs'])==26 and max(q['max_abs'])<.000106
        print(q['size'],len(ports)*4096,q['nonzero'],q['tap'])
if __name__=='__main__':run()
