from pathlib import Path
import struct,hashlib,json,math
base=Path('/home/qq/hepta-razr-final-e20-20261229')
fp=base/'hcsn-renewal-phone-port-r1/reference-r1/sequences-f64.bin'
pp=base/'leased-qnn-fp16-math-r5-r1/numeric-probe-r1/reference-r1/phone-reference-f64.bin'
r={'files':[],'analysis':'read-only float16 output lattice lower bound; no device commands'}
for p in [fp,pp]:
 b=p.read_bytes();r['files'].append({'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
b=fp.read_bytes();ph=pp.read_bytes()
assert hashlib.sha256(b).hexdigest()=='2bba29ef17c67a2fba447ca0aed60e1fcb83743cafc0d4771af1b375cb49c3ac'
assert hashlib.sha256(ph).hexdigest()=='e0bd1c5a0c24baf881408a2e6ae26f3bc1c6cf02a894f7cf7002492eac439a5e'
assert b[:8]==b'HCSNREF1' and ph[:8]==b'LSQPHN01'
def nearest(x):
 return struct.unpack('<e',struct.pack('<e',x))[0]
def metric(a):
 items=[]
 for i,x in enumerate(a):
  h=nearest(x);er=abs(h-x);tol=3e-5+3e-5*abs(x)
  if er>tol: items.append((er/tol,i,x,h,er,tol))
 items.sort(reverse=True)
 return {'elements':len(a),'unavoidable_violations_if_single_fp16_output':len(items),'max_abs_rounding':max(abs(nearest(x)-x) for x in a),'largest_violation_examples':items[:5]}
at=28;global_id=0;og=[];pg=[]
r['cases']=[]
for c in range(6):
 n=struct.unpack_from('<I',b,at)[0];at+=4;name=b[at:at+n].decode();at+=n
 count=struct.unpack_from('<I',b,at)[0];at+=4
 co=[];cp=[]
 for e in range(count):
  vals=struct.unpack_from('<28d',b,at+33*8)
  phone=struct.unpack_from('<28d',ph,144+global_id*224)
  co.extend(vals);cp.extend(phone)
  at+=3612;global_id+=1
 og.extend(co);pg.extend(cp);r['cases'].append({'name':name,'original':metric(co),'phone':metric(cp)})
assert at==len(b) and global_id==1344
r['original_total']=metric(og);r['phone_total']=metric(pg)
tracebase=base/'leased-qnn-r5-device-root-r1'
r['trace_paths']=[str(x) for x in tracebase.glob('*/**/*') if x.is_file() and any(y in x.name for y in ['TRAJECTORY','PUBLIC-SUMMARY','RESULT'])]
print(json.dumps(r,separators=(',',':')))
