"""Restore the exact public original artifact; no ELF or controls are executed."""
import base64,hashlib,json,os,re,sys
from pathlib import Path
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
here=Path(__file__).resolve().parent
raw=(here/'ARTIFACT.json').read_bytes()
if pin(raw)!=dict(bytes=11685,sha256='337fa07ec55a4e15505c864b16027462df60dac790a2fe9135f283773ef6712e'):
 raise ValueError('fixed complete chunk catalog')
m=json.loads(raw)
expected=dict(bytes=2038458,sha256='5138d653319c37f5baa75a825e9308356dfafb639a03045aa592878e306ed7d1')
if m['archive']!=expected or len(m['chunks'])!=32:raise ValueError('fixed original identity')
whole=bytearray()
for index,c in enumerate(m['chunks']):
 if c['file']!=f'chunk_{index:03}.b64' or c['offset']!=len(whole):raise ValueError('ordered gap-free chunks')
 enc=(here/c['file']).read_bytes()
 if pin(enc)!=c['encoded']:raise ValueError('whole encoded chunk')
 b=base64.b64decode(enc.strip(),validate=True)
 if pin(b)!=c['decoded'] or not 0<len(b)<=65536:raise ValueError('whole decoded chunk')
 whole.extend(b)
 if len(whole)>expected['bytes']:raise ValueError('size cap')
if pin(whole)!=expected:raise ValueError('complete original ZIP SHA')
out=Path(sys.argv[1]) if len(sys.argv)==2 else here/'RESTORED_ARTIFACT.zip'
if len(sys.argv)>2:raise ValueError('at most one output path')
with out.open('xb') as f:
 if f.write(whole)!=len(whole):raise OSError('complete original output')
 f.flush();os.fsync(f.fileno())
if pin(out.read_bytes())!=expected:raise ValueError('published byte readback')
print(json.dumps(dict(status='RESTORED_ORIGINAL_BYTES',artifact=expected,scientific_executions=0),sort_keys=True))
