"""Frozen calendar transfer. Same weights; now each event is one month."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
from datetime import date
import event_alt_affine as net

SOURCE="https://raw.githubusercontent.com/datasets/co2-ppm/deb7492c838cefb4e1c8c13f546c61f811e22f16/data/co2-mm-gl.csv"
BLOB="20a5c99a46adb0eebcced1ebd5207c3373fca6d1"
NET_SHA="3b3ae9ef9ede79f03734a6ee332496a1a1313eddc1732de718c46da7e2c5854d"

def month(t):
    return date(2002+t//12,t%12+1,1)

def issue(x):
    """Calendar conversion only. No interpolated labels or trend columns."""
    heads={k:net.Filter(k) for k in net.GATES}
    fixed={}
    growth=[]
    forecasts=[]
    stream=[]
    for t,y in enumerate(x):
        stream.append(y)
        if t<48:
            continue
        def phase(at):
            return net.statistics.mean(stream[at-12*j] for j in range(1,5))
        age=2.5
        g=(y-phase(t))/age
        growth.append(g)
        for h in heads.values():
            h.advance((g,age))
        for k in net.HALF:
            fixed[k]=net.smooth(fixed.get(k,g),g,k)
        if t<60:
            continue
        rates={k:h.growth for k,h in heads.items()}
        rates.update({'ema_'+str(k):v for k,v in fixed.items()})
        rates.update(no_memory=g,mean_13=net.statistics.mean(growth[-13:]),
                     median_13=net.statistics.median(growth[-13:]),
                     ensemble=net.statistics.mean(fixed.values()))
        for horizon in (4,1,6):
            level=phase(t+horizon)
            row={k:level+age*v for k,v in rates.items()}
            row.update(persist=y,seasonal=stream[t+horizon-12],
                       seasonal_anchor=level+y-phase(t))
            forecasts.append((t,horizon,row))
    return forecasts

def run(path,dest):
    raw=Path(path).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==BLOB
    assert net.sha(Path(net.__file__).read_bytes())==NET_SHA
    filtered=[(row['Date'],float(row['Average'])) for row in
            csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
            if '2002-01'<=row['Date']<='2025-12']
    assert len(filtered)==288
    assert all(month(t).isoformat()[:7]==k and 0<v<1000 for t,(k,v) in enumerate(filtered))
    x=[v for _,v in filtered]
    forecasts=issue(iter(x))
    issued=net.sha(json.dumps(forecasts,separators=(',',':'),allow_nan=False).encode())
    for stop in (120,240):
        assert issue(iter(x[:stop]))==[r for r in forecasts if r[0]<stop]
    per_h={}
    net.label=month
    for h in (4,1,6):
        rows=[(t+h,x[t+h],v) for t,k,v in forecasts if k==h and t+h<len(x)]
        per_h[h]=net.aggregate(rows)
        print(h,len(rows),{k:round(v['mae'],6) for k,v in per_h[h]['metrics'].items()})
    artifact=dict(dataset=SOURCE,git_blob=BLOB,raw_sha256=net.sha(raw),
        source_sha256=net.sha(Path(__file__).read_bytes()),frozen_network=NET_SHA,
        forecast_sha256=issued,calendar='2002-01..2025-12',
        first_origin='2007-01',row_count=len(x),issued_before_join=len(forecasts),
        prefix_checks=[120,240],primary={'horizon_months':4,'score':'mae','arm':'renewal'},
        results=per_h)
    with Path(dest).open('x') as f:
        json.dump(artifact,f,indent=2,allow_nan=False)
        f.write('\n')

if __name__=='__main__':
    run(*sys.argv[1:])
