"""Re-evaluate just the numeric receipts without fetching the two full source deltas."""
import base64,hashlib,json,zlib,sys,io,csv
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from verify import validate_curve,need,sha,blob
def read():
 b=json.loads(zlib.decompress(base64.b64decode((here/'numeric.zb64').read_bytes(),validate=True)))
 a={k.split('/')[-1]:base64.b64decode(v,validate=True)for k,v in b.items()}
 m=a['ARTIFACTS_SHA256.json']
 need(blob(m)=='3b9da278994388b20c7715decf19378d3bd388b7','manifest')
 sig=json.loads(m)['files']
 for n in ('QUALIFICATION.json','analytic_service_portfolio.csv'):
  need(sig[n]==dict(bytes=len(a[n]),sha256=sha(a[n])),'file '+n)
 return json.loads(a['QUALIFICATION.json']),list(csv.DictReader(io.StringIO(a['analytic_service_portfolio.csv'].decode()))),sig['THEORY_ZH.md']['sha256']
def compare():
 q,rows,h=read()
 a=json.loads((here/'result.json').read_bytes())
 need(validate_curve(rows,h)==a['curve'],'curve')
 cnt=0
 for r in q['gradient']['finite_difference']:
  for t in r['directions']:
   need(abs(t['directional_autograd']-t['five_point_difference'])==t['absolute_error'],'direction')
   cnt+=1
 need(cnt==a['events']==87,'directions')
 runs=q['finite_input_training']['runs']
 need([[x['seed'],x['history'][0]['root_cost'],x['history'][-1]['root_cost']] for x in runs]==a['training_only'],'training')
 need(all([y['step']for y in x['history']]==list(range(26)) and x['uniform_input_count']==15 and x['gradient_tensor_counts']==[29]*25 for x in runs),'trace')
 return a['curve']
if __name__=='__main__':print(json.dumps(compare(),sort_keys=True))
