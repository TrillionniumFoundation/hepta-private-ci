"""Offline comparison. Embedded model program is parsed as text only."""
import json,hashlib,zlib,base64,re
from pathlib import Path
d=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,k):
    if not v:raise ValueError(k)
def load(n):return json.loads((d/n).read_bytes())
def facts():
    raw=(d/'blind173.py').read_bytes()
    need(sha(raw)=='0286ee4fe94687d0410b8769a5b3eaf6756cb5e8a7fff2f1c7bff820b0d00399','program')
    packed=re.findall(rb"base64.b64decode\('([a-zA-Z0-9+/=]+)'\)",raw)
    need(len(packed)==1,'one input pack')
    data=zlib.decompress(base64.b64decode(packed[0],validate=True))
    files={k:base64.b64decode(v,validate=True)for k,v in json.loads(data).items()}
    names={'features.i8'}|{str(i)+'.'+k for i in range(3)for k in ('body','manifest','offset','i16le')}
    need(set(files)==names and len(files['features.i8'])==257*271,'input inventory')
    job=load('desktop-s173ref-succeeded.json')
    ref=(d/'desktop.json').read_bytes()
    need(sha(ref)=='9a4cc120113b1da45c5f750ba45d6ed43ac919967c0a74d22da4659cef8b0ea5'
         and job['output'].count('OK '+sha(ref))==2 and job['exit']==0,'reference')
    need(sha((d/'proof.json').read_bytes())=='efca2d159a4cdb4152c8630415a52706947847e296907d06bb91e7fcb0eec819','Rust')
    pay=json.loads(ref)
    need(sha(data)==pay['material'] and pay['expected_included']is False and not pay['production'],'input binding')
    y=load('proof.json')
    result=y['report']['receipt']
    need(result==json.loads(base64.b64decode(y['records']['receipt.json'])),'Rust receipt')
    need('NO_READY_ACCOUNT'in load('rog-s173blind-succeeded.json')['output'] and
         'COLAB_RUNTIME_NOT_TASK_OWNED'in load('rog-s173why-succeeded.json')['output'] and
         'REJECTED not_dispatched'in load('rog-s173receipt-succeeded.json')['output'],'cloud boundary')
    return files,pay,result,y['records']
def check(files,ref,res,records):
    need(len(ref['rows'])==3 and len(res['calls'])==6,'matrix inventory')
    compared=0
    for i,r in enumerate(ref['rows']):
        for k,f in [('body','body'),('manifest','manifest'),('offset','offset'),('matrix','i16le')]:
            need(sha(files[f'{i}.{f}'])==r[k],'payload')
        need(sha(files['features.i8'])==r['features'],'vectors')
        need(base64.b64decode(records[f'{i}.restored'])==files[f'{i}.i16le'],'restored bytes')
    for n,item in enumerate(res['calls']):
        i=n%3
        full=n>=3
        mode='RESTORE' if full else 'TOP1'
        need((item['mode'],item['index'],item['rc'])==(mode,i,0),'ordered modes')
        name,*pairs=item['stdout'].strip().split()
        actual=dict(pair.split('=',1)for pair in pairs)
        need(name=='G17A' and len(actual)==len(pairs),'complete line')
        expected={k:str(v)for k,v in ref['rows'][i].items()}
        need(len(expected)==13 and expected['observations']=='271','expected columns')
        if not full:expected.update(scores='none',matrix='none')
        need(actual==dict(expected,mode=mode,production='false',original_verified=str(full).lower()),'output equality')
        compared+=len(expected)
    return dict(references=3,vectors=271,combinations=813,modes=2,fields_compared=compared,
      unavailable_field_checks=6,rank_only_discloses_scores=False,restored_bytes=4626,external_labels=0,
      fresh_quality_observations=0,cloud_runs=0,accepted_production=False)
if __name__=='__main__':print(json.dumps(check(*facts()),sort_keys=True,indent=2))
