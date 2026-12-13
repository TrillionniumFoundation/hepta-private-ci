"""Uniform-rate approximation calibrated solely on warm burst runs."""
from pathlib import Path
import math,statistics,csv,json,sys
HERE=Path(__file__).resolve().parent
HELD=[100000,1000000]
def estimates(path):
    first=list(csv.DictReader((path/'pool.csv').read_text().splitlines()))
    out=[]
    for task in ['wiki','ins']:
        for n in [1,2,4,8]:
            t=[r for r in first if r['task']==task and int(r['workers'])==n and r['gap_ns']=='0']
            count=int(t[0]['n']);assert len(t)==5
            rate=statistics.median(int(r['wall_ns'])for r in t)/count
            for gap in HELD:
                length=rate+(count-1)*max(rate,gap)
                tail=rate+(math.ceil(count*.95)-1)*max(0,rate-gap)
                out.append(dict(task=task,workers=n,gap_ns=gap,service_equivalent_ns=round(rate),
                                span_prediction_ns=round(length),p95_prediction_ns=round(tail)))
    return out
if __name__=='__main__':
    path=Path(sys.argv[1]);report=json.dumps(estimates(path),indent=2,sort_keys=True)+'\n'
    f=path/'forecast.json'
    if not f.exists():
        f.write_text(report)
    else:
        assert f.read_text()==report
