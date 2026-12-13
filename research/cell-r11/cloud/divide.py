import gzip,json,hashlib,sys,base64
from pathlib import Path
p=Path(__file__).resolve().parent
c=p.parent/'circuit'
b=json.loads(gzip.decompress((c/'hour193.json.gz').read_bytes()))
assert len(b)==222
for n,items in [('left',b[:111]),('right',b[111:])]:
    compressed=gzip.compress(json.dumps(items,separators=(',',':')).encode(),mtime=0)
    body=(c/'credit.py').read_text().split('def report(name):')[0]
    body+="import base64\nblob=base64.b64decode("+repr(base64.b64encode(compressed))+")\n"
    body+="assert hashlib.sha256(blob).hexdigest()=="+repr(hashlib.sha256(compressed).hexdigest())+"\n"
    body+="Path('result.json').write_text(run(blob))\n"
    (p/(n+'.job.py')).write_text(body)
