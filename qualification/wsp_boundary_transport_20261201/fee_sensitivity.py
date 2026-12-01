"""Post-result numerical-scope audit of the same 24 frozen cases; no new solve."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,os,struct,sys,time

def sha(b):return hashlib.sha256(b).hexdigest()
class Reader:
 def __init__(self,b):self.b=b;self.at=0
 def take(self,n):
  out=self.b[self.at:self.at+n];assert len(out)==n;self.at+=n;return out
 def nums(self,n):return list(struct.unpack('<'+'d'*n,self.take(8*n)))
 def bands(self,n):
  a=self.nums(n*2);return list(zip(a[::2],a[1::2]))
def bound(x,upper):
 f=float(x)
 if (F(f)<x if upper else F(f)>x):f=math.nextafter(f,math.inf if upper else -math.inf)
 assert (F(f)>=x if upper else F(f)<=x)
 return f
def run(source,destination):
 started=time.process_time()
 raw=(source/'OUTPUT.bin').read_bytes();result=(source/'RESULT.json').read_bytes()
 assert sha(raw)=='74e97862d06ebdb5627bbce9a1177e9e0bd5090aee54011542f3e760000bafd2'
 assert sha(result)=='df0584fc38f69f6c944bf100b713b6abc0aba1e1c5fc56a78171a15149b4470c'
 rows=json.loads(result)['rows'];r=Reader(raw)
 assert r.take(8)==b'HTDOv001' and struct.unpack('<I',r.take(4))[0]==len(rows)==24
 out=[];checks=0
 for row in rows:
  flags=r.take(2)
  systems=[]
  for _ in range(2):
   p=r.nums(4);r.nums(100+10+10);r.bands(10);r.bands(10);systems.append(p)
  k=r.nums(100);charge=r.nums(10);r.nums(10)
  bands=[r.bands(10) for _ in range(4)];joint=bands[-1]
  represented_delta=list(map(F,row['exact_delta']))
  exact_charge=[F(systems[1][2])*F(k[i*10+6]) if i<6 else F(0) for i in range(10)]
  error=[x-F(y) for x,y in zip(exact_charge,charge)]
  actual_delta=[x-e for x,e in zip(represented_delta,error)]
  certified=[(bound(F(lo)-e,False),bound(F(hi)-e,True)) for (lo,hi),e in zip(joint,error)]
  for truth,(lo,hi) in zip(actual_delta,certified):
   assert F(lo)<=truth<=F(hi);checks+=1
  accepted=all(lo>=0 for lo,hi in certified)
  assert not accepted or all(x>=0 for x in actual_delta)
  out.append(dict(name=row['name'],represented_native_noninferior=bool(flags[0]),
   exact_product_noninferior=all(x>=0 for x in actual_delta),exact_product_corrected_certificate=accepted,
   represented_accept_but_exact_product_loss=bool(flags[0]) and any(x<0 for x in actual_delta),
   charge_rounding_difference=list(map(str,error)),exact_product_delta=list(map(str,actual_delta)),
   corrected_interval=certified,maximum_absolute_charge_rounding_difference=float(max(map(abs,error)))))
 assert r.at==len(raw)
 value=dict(schema='hepta.boundary-switch-exact-product-fee-audit.v1',
  source_commit='8ee959657dd2403c5bf5b7ddc26b4c2cd2b7f425',
  native_output_sha256=sha(raw),result_sha256=sha(result),
  scope='same stored F64 matrices and transport; exact product cost*K for immediate fee only',
  post_result_numerical_scope_audit=True,case_selection='all 24 original frozen cases',
  native_executions=0,new_worlds=0,new_training_steps=0,new_linear_solves=0,
  zero_tolerance_translated_interval_checks=checks,
  original_native_noninferior=sum(x['represented_native_noninferior'] for x in out),
  exact_product_noninferior=sum(x['exact_product_noninferior'] for x in out),
  corrected_certificate_noninferior=sum(x['exact_product_corrected_certificate'] for x in out),
  represented_accept_but_exact_product_loss=sum(x['represented_accept_but_exact_product_loss'] for x in out),
  maximum_absolute_charge_rounding_difference=max(x['maximum_absolute_charge_rounding_difference'] for x in out),
  exact_audit_cpu_seconds=time.process_time()-started,rows=out)
 with destination.open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 print(json.dumps({k:v for k,v in value.items() if k!='rows'},indent=2))
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
