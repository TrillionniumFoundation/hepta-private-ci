"""Recompute the intervention lower bound without refitting or needing a corpus."""
from pathlib import Path
import hashlib,json
d=Path(__file__).resolve().parent
for row in (d/'novel.sha256').read_text().splitlines():
    sha,name=row.split()
    assert hashlib.sha256((d/name).read_bytes()).hexdigest()==sha
base=json.loads((d/'mixed.json').read_text())
other=json.loads((d/'novel.json').read_text())
assert set(base['policies'])==set(other)
for mode,rec in other.items():
    ref=base['policies'][mode]
    assert rec['history_labels']==ref['paid_history'] and rec['new_queries']==0
    assert len(rec['by_intent'])==10 and all(0<=j<=100 for j in rec['by_intent'].values())
    assert rec['missed']==sum(rec['by_intent'].values())
    assert rec['pass_empirical']==(rec['missed']<=248 and not ref['violations'])
    need=max(0,rec['missed']-248)
    print(mode,ref['missed'],rec['missed'],need,max(0,rec['missed']-549))
