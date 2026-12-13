# Mcompetitions/M4-methods at 6c1067e5a57161249b17289a565178dc7a3fb3ca, Dataset/Train/Hourly-train.csv
import csv,io,hashlib,sys,json,math
from pathlib import Path
b=Path(sys.argv[1]).read_bytes()
assert hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()=='8c30294d79ac2b2f4c71b2769b74057d86143fbf'
data={}
for name,*arr in list(csv.reader(io.StringIO(b.decode())))[1:49]:
    x={k:float(v) for k,v in enumerate(arr) if v not in ('','NA') and math.isfinite(float(v))}
    scale=max(abs(v) for k,v in x.items() if k<72)*3 or 1.
    data[name]=[[k,round(20000*v/scale)]for k,v in sorted(x.items())]
assert len(data)==48
Path(__file__).with_name('m4.json').write_text(json.dumps(data,separators=(',',':')))
