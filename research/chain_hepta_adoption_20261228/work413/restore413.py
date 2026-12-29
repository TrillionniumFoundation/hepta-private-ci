"""Expand the synthetic fixture once and check both routes from the sibling folders."""
import base64,sys,hashlib,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent
W=P.parent
b=base64.b64decode((P/'packet413.b64').read_text().strip(),validate=True)
if hashlib.sha256(b).hexdigest()!='380bed78e8a35ff75a8915fc188402c329f5417f3b1f643d004f78bd2280e983':raise ValueError('packet')
q=P/'packet413.gz'
if not q.exists():
    with q.open('xb') as out:out.write(b)
if q.read_bytes()!=b:raise ValueError('materialized packet')
for s,args in [('work413/check413.py work410 typed_trace work413/handoff413.json','work413/results413.json'),
               ('work416/verify416.py work414 work413 typed_trace','work416/results416.json')]:
    got=subprocess.run([sys.executable,'-ISBO',*s.split()],cwd=W,capture_output=True)
    if got.returncode:raise RuntimeError(got.stderr.decode())
    if got.stdout!=(W/args).read_bytes():raise ValueError(args)
print("PASS native restore, fifth event, two delivery layouts")
