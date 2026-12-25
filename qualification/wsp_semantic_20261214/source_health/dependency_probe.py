"""Bounded read-only existing logs/cache metadata for the unavailable quote path."""
import base64,hashlib,json,re,subprocess,time,zlib
from collections import Counter
from pathlib import Path
from datetime import datetime,timezone
SHA=lambda b:hashlib.sha256(b).hexdigest()
CONFIG=Path('/home/alex/.config/heptatrader-laya-resident/b7ac48c539ce1962445c247a39b1c95ffb283d37ec4cb550df86c413f941187b.json')
def utc(t):return datetime.fromtimestamp(t/1000,timezone.utc).isoformat()
def read(p,limit=1048576):
    p=Path(p);assert p.is_file()and p.stat().st_size<=limit;return p.read_bytes()
def projection(v):
    keys={'schema','status','state','reason','reason_code','error','last_error','source','instrument','connected','authoritative','stale','at_ms','observed_at_ms','available_at_ms','known_at_ms','last_quote_ms','updated_at_ms','observed','quote_error','market_error','source_health','data_health','runtime_status','canonical_owner','canonical_owner_state','canonical_owner_endpoint'}
    if isinstance(v,dict):return {k:projection(x)for k,x in v.items()if k in keys and not isinstance(x,list)}
    if isinstance(v,(str,int,float,bool))or v is None:return v
    return None
def quote_metadata(obj):
    records=[];count=0
    def visit(v,path):
        nonlocal count
        count+=1
        if count>20000:return
        if isinstance(v,dict):
            if 'bid'in v and 'ask'in v:
                fields={k:v[k]for k in ['instrument','source','authoritative','stale','observed_at_ms','stale_after_ms','t','known_at_ms','at_ms']if k in v and isinstance(v[k],(str,int,float,bool))}
                records.append(dict(object_path=path,metadata=fields,object_sha256=SHA(json.dumps(v,sort_keys=True,separators=(',',':')).encode())))
            for k,x in v.items():
                if k.lower()not in {'orders','positions','outbox','fills','executions'}:visit(x,path+'/'+k)
        elif isinstance(v,list):
            for i,x in enumerate(v):visit(x,path+'/'+str(i))
    visit(obj,'');return records,count>20000
def main():
    now=int(time.time()*1000);c=json.loads(read(CONFIG));result=dict(schema='hepta.wsp.quote-dependency-readonly.v1',at_ms=now,at_utc=utc(now),read_only=True,network_requests=0,native_calls=0,credentials_read=False)
    p=subprocess.run(['journalctl','--user','-u','heptatrader-execution.service','-u','heptatrader-gateway.service','--since','2026-12-14 14:45:00 UTC','-n','160','-o','json','--no-pager'],capture_output=True,text=True,timeout=15)
    messages=[]
    for line in p.stdout.splitlines():
        try:q=json.loads(line)
        except ValueError:continue
        message=q.get('MESSAGE','')
        if not isinstance(message,str):continue
        # No authentication material is needed to diagnose process failure.
        if re.search(r'(?i)(password|authorization|bearer|token)\s*[:=]',message):continue
        if any(word in message.lower()for word in ['failed','error','invalid','denied','unsupported','namespace','socket','exit','status=','guard','sandbox','owner','runtime','abort','unavailable']):
            messages.append(dict(at_utc=utc(int(q.get('__REALTIME_TIMESTAMP','0'))//1000),unit=q.get('_SYSTEMD_USER_UNIT')or q.get('USER_UNIT'),message=message[:1000]))
    result['recent_failure_journal']={'command_exit_code':p.returncode,'parsed_records':len(p.stdout.splitlines()),'selected':messages[-48:]}
    result['driver_cache']=[]
    for instrument,root in c['driver_state_directories'].items():
        for filename in ['state.json','state.observation.json']:
            path=Path(root)/filename
            if not path.is_file():continue
            raw=read(path);q=json.loads(raw);quotes,bounded=quote_metadata(q)
            result['driver_cache'].append(dict(instrument=instrument,file=filename,sha256=SHA(raw),bytes=len(raw),mtime_ms=round(path.stat().st_mtime*1000),keys=sorted(q),projection=projection(q),quote_metadata=quotes[-32:],quote_walk_limit_reached=bounded))
    result['configured_export_caches']=[]
    for instrument,root in c['export_directories'].items():
        for path in sorted(Path(root).glob('*.jsonl')):
            raw=read(path,4*1024**2);kinds=Counter();times={};quotes=[];errors=0;keys=set()
            for line in raw.splitlines():
                try:q=json.loads(line)
                except ValueError:errors+=1;continue
                if not isinstance(q,dict):errors+=1;continue
                keys.update(q);kinds[str(q.get('kind',q.get('type',q.get('event','UNSPECIFIED'))))]+=1
                for k in ['at_ms','t','observed_at_ms','known_at_ms','anchor_ms','event_ms']:
                    if type(q.get(k))is int:times[k]=max(times.get(k,0),q[k])
                values,_=quote_metadata(q);quotes.extend(values)
            newest=sorted(quotes,key=lambda r:max([v for k,v in r['metadata'].items()if k in ['at_ms','t','observed_at_ms','known_at_ms']and type(v)is int]or [0]),reverse=True)[:2]
            result['configured_export_caches'].append(dict(instrument=instrument,file=path.name,sha256=SHA(raw),bytes=len(raw),records=sum(kinds.values()),parse_errors=errors,top_keys=sorted(keys),event_kinds=dict(kinds),max_top_timestamps=times,newest_quote_metadata=newest))
    trainer=Path('/home/alex/.config/heptatrader-laya-resident/3cc984bce6b81906810ff84bfdd33d4e8b756b7dbb750b49c5d754cf80fb2325.json')
    raw=read(trainer);t=json.loads(raw)
    result['actual_trainer_configuration']={'sha256':SHA(raw),'keys':sorted(t),'paths':{k:t[k]for k in ['runtime_directory','feed_directory','control_directory','seed_dataset','completed_history_sources','driver_state_directories','export_directories']if k in t},'objective_schema':t.get('objective',{}).get('schema'),'canonical_owner_state':t.get('canonical_owner_state'),'canonical_owner_endpoint_configured':bool(t.get('canonical_owner_endpoint'))}
    current=Path.home()/'.local/share/heptatrader/current'
    result['execution_current_path']={'selected':str(current),'resolved':str(current.resolve(strict=True))}
    result['completed_history_sources']=c.get('completed_history_sources',[])
    raw=(json.dumps(result,indent=2)+'\n').encode();print('RESULT',SHA(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)
if __name__=='__main__':main()
