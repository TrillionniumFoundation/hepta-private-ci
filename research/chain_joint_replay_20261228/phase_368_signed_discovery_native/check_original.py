"""Optional offline check against the untouched run directories."""
from pathlib import Path
from runpy import run_path
import sys,json,re
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
d=v['load']()
v['review'](d)
check=v['check']
sha=v['sha']
prior=Path(sys.argv[1]).resolve(strict=True)
current=Path(sys.argv[2]).resolve(strict=True)
def cleaned(b):
    return re.sub(r"(thread '[^\n']*' )\(\d+\)",r'\1(thread)',b.decode())
for k,h in d['anchors'].items():
    check(sha((current/k).read_bytes())==h,'368 unmodified '+k)
check(cleaned((current/'run.log').read_bytes())==d['log'],'368 normalization')
check(sha((prior/'packet.zb64').read_bytes())=='0d34bff1318189d4e42a46e82a5f4117faf91d737ce3b915199b1b6ab1e50332','243 packet')
lines=(prior/'attempts.jsonl').read_bytes()
check(sha(lines)=='c3f333ef6405544c9ab924f649119dbdeb45b4af0af2d0cdf2c8a6fbac0622af','243 ledger')
for row,log in zip(d['old']['calls'],d['old']['logs']):
    n=row['index']
    b=(prior/(str(n)+'.log')).read_bytes()
    check(json.loads(lines.splitlines()[n])=={k:v for k,v in row.items()if k!='clean'},'old entry')
    check(sha(b)==row['sha256']and len(b)==row['bytes']and cleaned(b)==log,'old transcript')
print('Verified both archived runs, old ledger, original packet and current attempt.')
