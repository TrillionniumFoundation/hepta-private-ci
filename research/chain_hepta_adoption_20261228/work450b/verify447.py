"""Check digests against both Colab captures and compare the per-stage envelopes."""
from pathlib import Path
from datetime import datetime
import base64,hashlib,json,zlib
p=Path(__file__).resolve().parent
def require(ok,why):
    if not ok:raise ValueError(why)
def sha(data):return hashlib.sha256(data).hexdigest()
def one(folder,n,plan,record,key):
    w=p.parent/folder
    src=(p.parent/('work'+n)/('control'+n+'.py')).read_bytes()
    capture=(w/('control'+n+'.b64')).read_bytes()
    report=json.loads((w/record).read_bytes())
    require(sha(src)==plan==report['script_sha256'] and sha(capture)==key,'pins')
    checks=report['checks']
    require([x['provider']for x in checks]==['kaggle','colab'] and all(x['rc']==0 for x in checks),'providers')
    ready=[[b for k,b in x['flags'] if k=='ready']for x in checks]
    require(all(ready) and not any(ready[0]) and any(ready[1]),'capacity')
    rows=report['phases']
    times=[datetime.fromisoformat(x['utc'])for x in checks+rows]
    require(all(u<v for u,v in zip(times,times[1:])),'ordered checks and phases')
    require([(x['command'],x['state'])for x in rows]==[('plan','PLANNED'),('execute','REMOTE_TERMINAL'),
        ('collect','COLLECTED'),('inspect','COLLECTED')],'phase order')
    require(len(set(x['digest'] for x in rows))==1 and all(x['exit']==0 and x['provider']=='colab' for x in rows),'same plan')
    require(all(x['success'] and x['artifact']==dict(sha256=key,size=len(capture)) for x in rows[1:]),'artifact')
    data=json.loads(zlib.decompress(base64.b64decode(capture,validate=True)))
    require(data['phase']=='complete' and data['retrieval']=='official','capture')
    return data,dict(plan=plan,script_id=n,receipt=key,bytes=len(capture),terminal=rows[1]['utc'],
              provider='colab',kaggle_ready=any(ready[0]),quantitative_runs=len(data['runs']))
def main():
    x,a=one('work437','435','a8a801d855aa2dbb0056b32c6941e7b32e12ac4394d329dfec35d3b8f47c793c','route437.json',
          'dce5cda807cf03b970d650bf5c64b75a40e2fa6915bfcb8c87191e7ab5762491')
    y,b=one('work450b','447','37a5bf511785b1140156e46fe7ee0ed22daee31bd383364bba10e2941047bda5','route447.json',
          '7df95f8aada0988ad28e6c2dcc49e7609f8952bfa241b7c13cfbf18f96a3ef9b')
    for k in ['source','source_bytes','chapters','bigram']:require(x[k]==y[k],k)
    require(len(x['runs'])==4 and len(y['runs'])==7,'arm count')
    fx=x['runs'][1]
    fy=y['runs'][0]
    same=[k for k in fx if k not in ['spec','seconds'] and fx[k]==fy[k]]
    return dict(records=[a,b],earlier_main_exact=sorted(same),book=x['source'],distinct_chapters=len(set(x['chapters'])),
        total_run_records=11,overlap_configs=1,distinct_scheduled_configs=10)
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
