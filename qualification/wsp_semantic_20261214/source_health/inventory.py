"""Read-only bounded inventory of the configured live feed and known source roots.

No network request, native tool call, service action, credential lookup, order,
permission change, production write or quote/label value publication.
"""
import hashlib,json,os,re,stat,subprocess,time
from pathlib import Path
from datetime import datetime,timezone
SHA=lambda b:hashlib.sha256(b).hexdigest()
def read(path,maximum=1024*1024):
    p=Path(path);s=p.stat();assert stat.S_ISREG(s.st_mode)and s.st_size<=maximum,str(p)
    return p.read_bytes()
def safe(v):
    denied={'bid','ask','mid','last','price','raw_probs','probs','payload','password','token','secret','authorization','api_key','state'}
    if isinstance(v,dict):return {k:safe(x)for k,x in v.items()if k.lower()not in denied}
    if isinstance(v,list):return [safe(x)for x in v[:64]]
    return v
def main():
    at=int(time.time()*1000);unit=Path.home()/'.config/systemd/user/heptatrader-laya-feed.service'
    uraw=read(unit);text=uraw.decode();match=re.search(r'--config (\S+)',text);assert match
    cp=Path(match.group(1));craw=read(cp);c=json.loads(craw)
    output=dict(schema='hepta.wsp.fresh-source-inventory.v1',at_ms=at,at_utc=datetime.fromtimestamp(at/1000,timezone.utc).isoformat(),
        read_only=True,network_requests=0,native_tool_calls=0,unit_sha256=SHA(uraw),config_path=str(cp),config_sha256=SHA(craw),
        current_runtime_directory=c['runtime_directory'],configured_paths={k:c[k]for k in ['feed_directory','period_path','control_directory','driver_state_directories','export_directory','export_directories','completed_history_sources','canonical_owner_state','canonical_owner_endpoint']if k in c})
    feed=Path(c['feed_directory']);status_raw=read(feed/'status.json')
    status=json.loads(status_raw);output['feed_status']={'sha256':SHA(status_raw),'value':safe(status)}
    paths=sorted(feed.glob('segment-*/quotes.jsonl'))
    output['segment_count']=len(paths);output['recent_failures']=[]
    # Tail reads publish failure diagnostics only, never bid/ask or quote payloads.
    for path in paths[-6:]:
        with path.open('rb')as f:f.seek(max(0,path.stat().st_size-32768));raw=f.read()
        events=[]
        for line in raw.splitlines():
            try:obj=json.loads(line)
            except ValueError:continue
            if obj.get('kind')=='FAILURE':events.append({'at_ms':obj['at_ms'],'sequence':obj['sequence'],'data':safe(obj.get('data',{})),'sha256':obj.get('sha256')})
        output['recent_failures'].append({'segment':path.parent.name,'last_failures':events[-3:]})
    roots=[]
    for name in ['driver_state_directories','export_directories','completed_history_sources']:
        for value in c.get(name,[]):
            if isinstance(value,str):roots.append((name,Path(value)))
            elif isinstance(value,dict):
                for key in ['path','directory','root']:
                    if isinstance(value.get(key),str):roots.append((name,Path(value[key])))
    for name in ['export_directory','canonical_owner_state']:
        if isinstance(c.get(name),str):roots.append((name,Path(c[name])))
    output['known_root_inventory']=[]
    for name,path in roots:
        record={'config_key':name,'path':str(path),'exists':path.exists()}
        if path.is_dir():
            entries=list(path.iterdir());record['entry_count']=len(entries)
            record['entries']=[{'name':p.name,'directory':p.is_dir(),'bytes':p.stat().st_size,'mtime_ms':round(p.stat().st_mtime*1000)}for p in sorted(entries)[:160]]
        elif path.is_file():record.update(bytes=path.stat().st_size,mtime_ms=round(path.stat().st_mtime*1000))
        output['known_root_inventory'].append(record)
    cli=Path.home()/'.local/bin/heptatrader';target=cli.resolve(strict=True);s=target.stat()
    output['configured_cli']={'path':str(cli),'resolved':str(target),'bytes':s.st_size,'mode':oct(s.st_mode&0o777),'symlink':cli.is_symlink()}
    if s.st_size<=1024*1024:
        b=read(target);output['configured_cli']['sha256']=SHA(b);output['configured_cli']['script_header']=b.splitlines()[0].decode(errors='replace')[:120]
    p=subprocess.run(['systemctl','--user','show','heptatrader-laya-feed.service','--property=ActiveState,SubState,MainPID,NRestarts,ExecMainStartTimestamp,ExecMainStatus'],capture_output=True,text=True,timeout=10)
    output['feed_unit_observation']={'exit_code':p.returncode,'properties':p.stdout.splitlines()}
    print(json.dumps(output,sort_keys=True),flush=True)
if __name__=='__main__':main()
