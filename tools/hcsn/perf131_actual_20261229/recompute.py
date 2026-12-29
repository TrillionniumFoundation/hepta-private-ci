"""Rebuild both numerical panels and reject modified intervals or clocks."""
import json,sys,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay import unpack,check,sha,wire
from audit import summarize
from pressure import report

def run(root):
    data=unpack((root/'CAPTURE.txt').read_bytes())
    check(sha(wire(data))=='0f4e02a4abee61e2e3e5bb6ce6fb0354e29fd77749e1da9e49b48030490db4ca','sealed source')
    actual=json.loads((root/'REPORT.json').read_bytes())
    deep=json.loads((root/'DEEP.json').read_bytes())
    receipts=json.loads((root/'BUILD.json').read_bytes())
    check(data['pin']==receipts['seal']['pin']==deep['package']['pin']==actual['package']['pin'],'binding')
    check(deep['deep_verified'] and deep['build']==actual['build'] and
          deep['checked_prefix']==0 and actual['checked_prefix']==10,'chronology')
    check(actual['build']['tests']==479 and actual['build']['skipped']==13,'inventory')
    check(not actual['qualification'] and not actual['original_accept_recovered'],'scope')
    check(actual['analysis']==summarize(data) and actual['pressure']==report(data),'analysis')
    for i,(rec,item) in enumerate(zip(receipts['observed'],data['rows'],strict=True)):
        check(rec['job']['exit']==0 and rec['job']['checked']==rec['job']['relays']==i+1,'trial')
        check(all(rec['diagnostic'][k]==v for k,v in item['costs'].items()),'measurements')
    n=sum(len(row['lane_segments_ns']) for row in data['rows'])
    check(n==132 and len(data['rows'])==10,'lanes')
    failures=0
    for slot in range(10):
        for index in (0,65,130):
            d=copy.deepcopy(data)
            d['rows'][slot]['lane_segments_ns'][0][index]=-1
            try:summarize(d)
            except ValueError:failures+=1
    check(failures==30,'altered durations')
    print(json.dumps(dict(rows=10,lanes=n,points=n*131,mutations=failures,qualified=False)))
if __name__=='__main__':
    run(Path(sys.argv[1]))
