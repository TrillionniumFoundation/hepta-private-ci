from pathlib import Path
import json,hashlib,subprocess,tempfile,sys
root=Path(__file__).resolve().parent
def check(x):
 if not x:raise ValueError("evidence mismatch")
def digest(x):return hashlib.sha256(x).hexdigest()
c=json.loads((root/'receipt330.json').read_bytes())
b=(root/'remote330.json').read_bytes()
check(len(b)==787 and digest(b)=='c710398f1e55ec5042fab6b3bda12b7040e926aa266ceda0adcbd0315dcf34bb')
check(c['provider']=='colab' and c['outcome']['compute_succeeded'] is True and c['outcome']['provider_terminal_state']=='succeeded')
check(c['artifact_manifest']['modulus330.json']==dict(size=len(b),sha256=digest(b)))
check(c['source_sha256']==digest((root/'modulus330.py').read_bytes()))
check(c['equal'] is True and c['bytes_compared']==len(b) and c['kaggle']=='NO_READY_ACCOUNT')
s=json.loads(b)
def unequal(k):
 return s['buckets'][str(k)][1]!=s['distinct_only'][str(k)][1]
check([k for k in range(13) if unequal(k)]==[7,8,9,10,11])
check(sum(d[0]for d in s['distinct_only'].values())==82810)
check(s['pairs']==91091 and s['grid']==442422 and s['slope_profiles']==54)
for mode in ('-IB','-IBO'):
 with tempfile.TemporaryDirectory()as td:
  for v in (329,330):
   a=subprocess.run([sys.executable,mode,str(root/f'modulus{v}.py')],cwd=td,capture_output=True,timeout=180)
   if v==329:
    check(a.returncode!=0 and b'ValueError: arithmetic' in a.stderr and not(Path(td)/'modulus329.json').exists())
   else:
    check(a.returncode==0 and (Path(td)/'modulus330.json').read_bytes()==b)
    check(digest(a.stdout)==c['artifact_manifest']['stdout']['sha256'] and digest(a.stderr)==c['artifact_manifest']['stderr']['sha256'])
print('OK',s['pairs'],s['grid'],digest(b))
