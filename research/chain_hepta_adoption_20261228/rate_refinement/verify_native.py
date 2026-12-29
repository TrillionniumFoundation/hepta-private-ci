from pathlib import Path
import json,hashlib,sys,subprocess
P=Path(__file__).resolve().parent
def must(x):
    if not x:raise ValueError('receipt mismatch')
def run(*k):
    return subprocess.check_output([sys.executable,'-ISBO',str(P/'oracle.py'),*k])
r=json.loads((P/'native380.json').read_bytes())
for kind,field,opts in [('q102','input',['--cases']),('q102','answer',['--answers']),('typed','input',['--spectrum-cases']),('typed','q62',['--spectrum-answers','--q62']),('typed','q102',['--spectrum-answers'])]:
    x=run(*opts)
    must(r[kind]['rows']==x.count(b'\n') and hashlib.sha256(x).hexdigest()==r[kind][field])
print("PASS",r['q102']['rows'],r['typed']['rows'])
