"""Bounded official public GET retention. Never imports or calls a model."""
import concurrent.futures
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def one(item):
    start=time.monotonic();r={'request':item,'attempts':1}
    body=b''
    try:
        req=urllib.request.Request(item['url'],headers={'User-Agent':'HeptaResearch provenance read/1.0'})
        with urllib.request.urlopen(req,timeout=item.get('socket_timeout_seconds',30)) as response:
            body=response.read(item['max_bytes']+1)
            r.update(status=response.status,final_url=response.url,headers=dict(response.headers))
            if len(body)>item['max_bytes']:raise ValueError('body ceiling exceeded')
        p=ROOT/'raw'/item['name']
        with p.open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
        r.update(complete=True,bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),path=str(p.relative_to(ROOT)))
    except Exception as e:
        r.update(complete=False,error_type=type(e).__name__,error=str(e),received_body_bytes=len(body))
    r['wall_seconds']=time.monotonic()-start
    return r

def main():
    p=Path(sys.argv[1]);items=json.loads(p.read_text());out=ROOT/(p.stem+'_RESULT.json')
    assert not out.exists() and len(items)<=4
    assert all(x['url'].startswith(('https://ungegn.un.org/','https://ungegn-api.azurewebsites.net/','https://unstats.un.org/','https://www.un.org/','https://www.guineaecuatorialpress.com/','https://55piflm.gov.pw/','https://mcia.gov.ki/','https://www.gov.sz/','https://www.parliament.gov.sz/','https://finance.gov.tv/','https://cove.army.gov.au/')) for x in items)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:r=list(pool.map(one,items))
    value={'schema':'official-primary-conflict-read-batch-v2','requests_identity':{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()},'results':r,'new_model_calls':0,'automatic_retries':0}
    with out.open('x') as f:json.dump(value,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(value,ensure_ascii=False))
if __name__=='__main__':main()
