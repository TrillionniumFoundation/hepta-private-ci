"""Read configured socket metadata, service states and existing source inventories.

Does not open a socket, invoke a native client, read credential files, or modify
services, safety controls, live pointers, orders or market subscriptions.
"""
import hashlib,json,os,re,stat,subprocess,time,base64,zlib
from pathlib import Path
from datetime import datetime,timezone
SHA=lambda b:hashlib.sha256(b).hexdigest()
CONFIG='/home/alex/.config/heptatrader-laya-resident/b7ac48c539ce1962445c247a39b1c95ffb283d37ec4cb550df86c413f941187b.json'
CONFIG_SHA='4428063fc149344022ff55e33bfabedac98e7ef5324cd2ccc64a6b6003259bf9'
def limited(path,cap=1048576):
    p=Path(path);s=p.stat();assert stat.S_ISREG(s.st_mode)and s.st_size<=cap,str(p)
    return p.read_bytes()
def projection(v):
    allowed={'schema','status','state','reason','reason_code','source','instrument','source_health','data_health','quote_state','source_state','connected','authoritative','stale','last_error','error','failure_reasons','counts','latest_quote_ms','last_quote_at_ms','last_quote_ms','latest_source_ms','last_source_ms','last_event_ms','observed_at_ms','available_at_ms','at_ms','updated_at_ms','snapshot_at_ms','known_at_ms','started_at_ms','frozen_at_ms','training_end_ms','mature_rows','new_source_quotes','latest_label_ms','last_label_ms','quality','state_quality','health','unavailable_reason'}
    if isinstance(v,dict):return {k:projection(x)for k,x in v.items()if k in allowed and not isinstance(x,list)}
    if isinstance(v,(str,int,float,bool))or v is None:return v
    return None
def main():
    at=int(time.time()*1000);raw=limited(CONFIG);assert SHA(raw)==CONFIG_SHA;c=json.loads(raw)
    result=dict(schema='hepta.wsp.fresh-runtime-readonly.v1',at_ms=at,at_utc=datetime.fromtimestamp(at/1000,timezone.utc).isoformat(),read_only=True,network_requests=0,native_calls=0,config_sha256=SHA(raw))
    names=['heptatrader-gateway.service','heptatrader-execution.service','heptatrader-paper-driver.service','heptatrader-crypto-driver.service','heptatrader-laya-feed.service','heptatrader-laya-trainer.service','heptatrader-laya-evaluator.service']
    result['services']={}
    for name in names:
        p=subprocess.run(['systemctl','--user','show',name,'--property=LoadState,ActiveState,SubState,UnitFileState,MainPID,NRestarts,ExecMainStatus,FragmentPath'],capture_output=True,text=True,timeout=10)
        fields=dict(line.split('=',1)for line in p.stdout.splitlines()if '='in line)
        record={'exit_code':p.returncode,'fields':fields}
        source=fields.get('FragmentPath')
        if source and Path(source).is_file():
            b=limited(source);text=b.decode();record['unit_sha256']=SHA(b)
            record['unit_selected_lines']=[line for line in text.splitlines()if line.startswith(('ExecStart=','WorkingDirectory=','RestrictAddressFamilies=','ConditionPath','RefuseManualStop=','RefuseManualStart='))]
        result['services'][name]=record
    runtime=Path('/run/user')/str(os.getuid())/'heptatrader';sockets=[runtime/'tools.sock',runtime/'supervisor.sock']
    result['socket_metadata']=[]
    for path in sockets:
        row={'path':str(path),'lexists':os.path.lexists(path)}
        if os.path.lexists(path):
            s=path.lstat();row.update(is_socket=stat.S_ISSOCK(s.st_mode),is_symlink=stat.S_ISLNK(s.st_mode),uid=s.st_uid,mode=oct(s.st_mode&0o777),inode=s.st_ino,mtime_ms=round(s.st_mtime*1000))
        result['socket_metadata'].append(row)
    wanted={str(p)for p in sockets}
    result['proc_net_unix_matches']=[line.split()for line in Path('/proc/net/unix').read_text().splitlines()if line.split()and line.split()[-1]in wanted]
    roots={}
    for key in ['driver_state_directories','export_directories']:
        declared=c.get(key,{})
        assert isinstance(declared,dict)
        for instrument,path in declared.items():
            assert Path(path).is_absolute();roots[key+':'+instrument]=Path(path)
    roots['feed_archive']=Path(c['feed_directory'])/'source-archive-v1'
    roots['datasets']=Path(c['control_directory'])/'datasets'
    result['configured_roots']=[]
    for label,path in roots.items():
        row={'label':label,'path':str(path),'exists':path.exists()}
        if path.is_dir():
            entries=sorted(path.iterdir());row['entry_count']=len(entries)
            row['total_top_file_bytes']=sum(p.stat().st_size for p in entries if p.is_file())
            row['entries']=[dict(name=p.name,directory=p.is_dir(),bytes=p.stat().st_size,mtime_ms=round(p.stat().st_mtime*1000))for p in entries[:96]]
            small=[]
            for p in entries:
                if p.is_file()and p.suffix=='.json'and p.stat().st_size<=65536 and any(word in p.name for word in ['health','status','manifest','index']):
                    b=limited(p)
                    try:q=json.loads(b)
                    except ValueError:continue
                    small.append(dict(name=p.name,sha256=SHA(b),keys=sorted(q)if isinstance(q,dict)else None,projection=projection(q)))
            row['small_status_metadata']=small
        result['configured_roots'].append(row)
    control=Path(c['control_directory'])/'status.json'
    if control.is_file():
        b=limited(control);q=json.loads(b);result['control_status']={'sha256':SHA(b),'keys':sorted(q),'projection':projection(q)}
    cli=(Path.home()/'.local/bin/heptatrader').resolve(strict=True);root=cli.parent
    b=limited(root/'MANIFEST.json');manifest=json.loads(b)
    result['operator_manifest']={'sha256':SHA(b),'native_client_bindings':manifest.get('native_clients'),'native_startup_guard':manifest.get('native_startup_guard'),'source_commit':manifest.get('source_commit'),'schema':manifest.get('schema')}
    result['completed_history_sources']=c.get('completed_history_sources',[])
    result['canonical_owner_state']=c.get('canonical_owner_state');result['canonical_owner_endpoint_configured']=bool(c.get('canonical_owner_endpoint'))
    raw=(json.dumps(result,indent=2)+'\n').encode();print('RESULT',SHA(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)
if __name__=='__main__':main()
