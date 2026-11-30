"""Monitor the original, dataset-bound Kaggle execution and collect its declared outputs."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT=Path('/home/qian-qi/.local/state')
CONTROL=ROOT/'hcsn-037661-long-kaggle-watch'
KEY='hcsn-037661-kaggle-long-wall-3seed-v1'
PROVIDER_KEY='hc-0f63b86519bdf776fb0398d67ec6cfff8aea1368'
DIGEST='344c0c6cd662cd97aa292dd9bd6cb7252616a8b1585ab0a19b4f418c6f11c1cc'
ROUTER='/home/qian-qi/.local/bin/hepta-compute'
KAGGLE='/home/qian-qi/.local/bin/hepta-kaggle-account'
OUTPUTS={'progress.jsonl','result.json','weights.zip','resume.zip'}

def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def log(e,**kw):
    with (CONTROL/'events.jsonl').open('a') as f:f.write(json.dumps({'at':stamp(),'event':e,**kw})+'\n')
    if e!='observation':print(e,kw,flush=True)
def call(args):
    p=subprocess.run(args,capture_output=True,text=True)
    try: return json.loads(p.stdout)
    except ValueError:return {'ok':False,'error':{'code':'NON_JSON_CONTROLLER_RESPONSE'}}
def save(p,r):
    tmp=p.with_suffix('.writing');tmp.write_text(json.dumps(r)+'\n');tmp.replace(p)
def native_digest():
    r=call([KAGGLE,'qiqian','batch','inspect','--request-id',PROVIDER_KEY]).get('result',{})
    i=r.get('intent',{});measured=hashlib.sha256(json.dumps(i,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return (r.get('request_id')==PROVIDER_KEY and r.get('kernel_id')==148503775 and r.get('notebook_version')==1 and
            r.get('remote_effect_unknown') is False and r.get('identity_verified') is True and r.get('input_digest')==measured==DIGEST)
def main():
    os.umask(0o077);CONTROL.mkdir(mode=0o700,exist_ok=True)
    import fcntl
    lock=(CONTROL/'owner.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert native_digest(),'Initial authenticated original native identity mismatch'
    cursor=None;last=None;start=time.time()
    while True:
        r=call([ROUTER,'inspect','--request-id',KEY])
        if not r.get('ok'):
            log('inspection_delayed',reason=(r.get('error') or {}).get('code'));time.sleep(90);continue
        j=r['result'];obs=j.get('receipts',{}).get('observation',{})
        if (j.get('request_id')!=KEY or j.get('provider_request_id')!=PROVIDER_KEY or obs.get('input_digest')!=DIGEST or
            obs.get('kernel_id')!=148503775 or obs.get('notebook_version')!=1):
            raise RuntimeError('Original account, digest or pinned notebook identity changed')
        state=j.get('state');remote=obs.get('remote_state')
        save(CONTROL/'latest.json',{'at':stamp(),'router_state':state,'remote_state':remote,'origin':PROVIDER_KEY,'kernel_id':148503775,'version':1,'native_input_digest':DIGEST})
        log('observation',router=state,remote=remote)
        if (state,remote)!=last:log('transition',router=state,remote=remote);last=(state,remote)
        if state in ('REMOTE_TERMINAL','COLLECTED'):
            if not native_digest():raise RuntimeError('Native digest changed before collection')
            q=call([ROUTER,'collect','--request-id',KEY,'--max-bytes','1073741824'])
            if not q.get('ok'):
                log('collection_delayed',reason=(q.get('error') or {}).get('code'));time.sleep(90);continue
            full=q['result'];save(CONTROL/'collection.json',full)
            if full['state']=='COLLECTED':
                outputs=full.get('outputs',{});files=outputs.get('files',[]);missing=sorted(OUTPUTS-{f['name'] for f in files})
                log('collection',outcome=full['outcome'],missing=missing,files=[{k:f[k] for k in ('name','bytes','sha256')} for f in files])
                return
        elif state in ('REJECTED','EXPIRED','CLEANED_NOT_EXECUTED','RETIRED_REMOTE_ABSENT'):
            log('terminal_without_verified_compute',state=state);return
        # Read a bounded snapshot of the original stream only; a log is ancillary to the cloud state.
        args=[KAGGLE,'qiqian','batch','logs','--request-id',PROVIDER_KEY,'--limit','32768']
        if cursor:args+=['--cursor',cursor]
        logs=call(args)
        if logs.get('ok'):
            page=logs['result'];txt=page.get('text','');cursor=page.get('next_cursor',cursor)
            if txt:
                with (CONTROL/'provider.log').open('a') as f:f.write(txt)
        elif (logs.get('error') or {}).get('code')=='LOG_REPLACED':
            cursor=(logs.get('error') or {}).get('details',{}).get('next_cursor');log('log_generation_changed')
        if time.time()-start>18*3600:log('operator_review_due',elapsed=time.time()-start);return
        time.sleep(90)
if __name__=='__main__':main()
