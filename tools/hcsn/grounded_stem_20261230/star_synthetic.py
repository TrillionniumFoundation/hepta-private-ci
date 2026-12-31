"""Exercise the prospective extraction and scoring without reading target dialogue text."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from star_source import need,refine,summarize,sortkey
g=(('customer','Thank you'),('agent','All set.'),('customer','Another'),('agent','Do you need help?'))
rows=list(refine(g))
need(rows[0][0]%2==rows[1][0]%2==1 and rows[0][1:]==(1,0) and rows[1][1:]==(0,0))
def fake():
    for k in range(6652):
        yield g+(('agent',str(k)),)
v=summarize(fake())
need(len(v['windows'])==8 and sum(x[0] for x in v['windows'][-1]['all'])==3*1020)
print(json.dumps(v,sort_keys=True,separators=(',',':')))
