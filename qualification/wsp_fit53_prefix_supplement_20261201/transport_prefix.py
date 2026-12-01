#!/usr/bin/env python3
"""Recover the frozen103 originals through the unchanged official Library helper.

This orchestrates transport and authentication only. It never computes statistics,
model output or DP, and stops at any missing or failed item without retrying it.
The complete original listing is passed unchanged to the helper for every item.
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time

COLLECTOR_SHA = 'ab916b5240dee588ae112e4d7d478e036f4762b243007c02f6d9bddc96bb7365'
CONTEXT_SHA = 'b2899fe1a909cdcbbc36f051641fa474583f95890ac10220fa6afb27a9e3786d'
HELPERS = {
    'library_download.py': 'e0104eb77766427729b3fe8b2bf7526fbe657072076a414b4f09e4113f7557cb',
    'library_file_transfer.py': 'beea79b7ae838ff9b9a190121c17d912fd31a1ef44463d8ee64546f5ee273e1c',
    'library_hosted_apps.py': '147358d64f2d2c3da4cb48189b2f4090de2a424ed3694e27952803383d2e17e6',
}

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def put(path, raw):
    with path.open('xb') as out:
        out.write(raw); out.flush(); os.fsync(out.fileno())
    return pin(raw)

def record(path, data):
    return put(path,(json.dumps(data,sort_keys=True,indent=2)+'\n').encode())

def bounded(args, stdin_path, outdir, name, cwd, cpu, wall):
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu+2))
        resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024*1024,64*1024*1024))
    start=time.monotonic(); expired=False
    with open(stdin_path,'rb') as inp,(outdir/(name+'.stdout')).open('xb') as out,(outdir/(name+'.stderr')).open('xb') as err:
        process=subprocess.Popen(args,stdin=inp,stdout=out,stderr=err,cwd=cwd,
                                 start_new_session=True,preexec_fn=limits)
        while True:
            pid,status,usage=os.wait4(process.pid,os.WNOHANG)
            if pid: break
            if time.monotonic()-start>wall:
                os.killpg(process.pid,signal.SIGKILL); expired=True
                pid,status,usage=os.wait4(process.pid,0); break
            time.sleep(.02)
        process.returncode=os.waitstatus_to_exitcode(status)
    # Normal helpers own and reap their transfer workers. Adopted survivors never
    # authorize continuing or reading a partially materialized file.
    orphan_count=0; orphan_cpu=0.0; all_reaped=False
    until=time.monotonic()+2
    while time.monotonic()<until:
        try: child,child_status,child_usage=os.wait4(-1,os.WNOHANG)
        except ChildProcessError: all_reaped=True; break
        if not child: time.sleep(.02); continue
        orphan_count+=1; orphan_cpu+=child_usage.ru_utime+child_usage.ru_stime
    result={'exit_code':process.returncode,'leader_reaped':pid==process.pid,
            'deadline_exceeded':expired,'all_children_reaped':all_reaped,
            'adopted_children':orphan_count,'adopted_cpu_seconds':orphan_cpu,
            'leader_inclusive_cpu_seconds':usage.ru_utime+usage.ru_stime,
            'wall_seconds':time.monotonic()-start}
    record(outdir/(name+'.external.json'),result)
    if process.returncode or expired or not all_reaped:
        raise RuntimeError(name+' did not finish completely; original prefix preserved, no retry')
    return result

def main():
    root=Path(sys.argv[1]).resolve(); work=Path(sys.argv[2]).resolve()
    source=root/'source/collector.py'; context=root/'DRAW_CONTEXT.json'
    if pin(source.read_bytes())['sha256']!=COLLECTOR_SHA or pin(context.read_bytes())['sha256']!=CONTEXT_SHA:
        raise ValueError('frozen source/context')
    for name,sha in HELPERS.items():
        if pin((root/'library_helpers'/name).read_bytes())['sha256']!=sha:
            raise ValueError('unchanged official helper')
    metadata_raw=(root/'LIBRARY_METADATA.original.json').read_bytes()
    metadata=json.loads(metadata_raw); mapping={}
    for index,item in enumerate(metadata['items']):
        name=item.get('name','')
        if name=='Hepta_fit53_primary64_batch_000_originals_20261130.zip': batch=0
        elif name=='Hepta_primary64_batch027_recovery_20261130.zip': batch=27
        elif re.fullmatch(r'ORIGINAL_batches_\d{3}\.zip',name): batch=int(name[17:20])
        else: continue
        if batch in mapping: raise ValueError('ambiguous original')
        mapping[batch]={'selection':f'{index:03d}','metadata':item}
    if set(mapping)!=set(range(103)): raise ValueError('exact complete103 metadata coverage')
    if ctypes.CDLL(None,use_errno=True).prctl(36,1,0,0,0): raise OSError('subreaper unavailable')
    try: os.wait4(-1,os.WNOHANG)
    except ChildProcessError: pass
    else: raise RuntimeError('fresh transport owner required')
    work.mkdir(parents=True,exist_ok=False)
    (work/'transport').mkdir(); (work/'collected').mkdir()
    mapping_pin=record(work/'ORIGINAL_MAP.private.json',mapping)
    record(work/'INTENT.json',{'schema':'hepta-prefix103-transport-intent-v1',
        'source':pin(Path(__file__).read_bytes()),'metadata':pin(metadata_raw),
        'mapping':mapping_pin,'collector_sha256':COLLECTOR_SHA,'context_sha256':CONTEXT_SHA,
        'frozen_statistical_protocol':pin((root/'source/STATISTICAL_PROTOCOL.json').read_bytes()),
        'first':0,'last':102,'new_statistics':0,'new_model_calls':0,'new_DP_calls':0,
        'download_per_item_cpu_seconds':20,'download_per_item_wall_seconds':120,
        'collector_per_item_cpu_seconds':10,'collector_per_item_wall_seconds':30,
        'source_commit':'86292f80f723525948a7382f1807fcc8b180abb4',
        'on_failure':'STOP_PRESERVE_PREFIX_NO_RETRY',
        'delete_only':'new helper materialization after complete authentic collection and immutable original Library version retention'})
    t0=time.monotonic(); completed=[]
    for batch in range(103):
        item=mapping[batch]; folder=work/'transport'/f'{batch:03d}';folder.mkdir()
        meta_path=folder/'METADATA.private.json';record(meta_path,item['metadata'])
        helper_input=folder/'DOWNLOAD_INPUT.private.json'
        record(helper_input,{'result':metadata,'selection':item['selection'],'destination':f'transport/{batch:03d}/download'})
        download=bounded([sys.executable,str(root/'library_helpers/library_download.py')],helper_input,folder,'DOWNLOAD',work,20,120)
        response=json.loads((folder/'DOWNLOAD.stdout').read_bytes())
        if set(response)!=set(('directory','files')) or len(response['files'])!=1:
            raise ValueError('one complete helper publication')
        archive=Path(response['files'][0]).resolve()
        if archive.parent!=folder/'download' or archive.name!=item['metadata']['name']:
            raise ValueError('original helper target')
        collected=work/'collected'/f'{batch:03d}'
        result=bounded([sys.executable,str(source),'batch',str(archive),str(batch),str(meta_path),str(context),CONTEXT_SHA,str(collected)],'/dev/null',folder,'COLLECT',work,10,30)
        receipt_raw=(collected/'COLLECTED.json').read_bytes(); receipt=json.loads(receipt_raw)
        raw=archive.read_bytes()
        if (receipt['status']!='COMPLETE' or receipt['index']!=batch
                or pin(raw)!=receipt['archive'] or receipt['original_library_version']!=item['metadata']):
            raise ValueError('complete original identity before cache release')
        release={'archive':pin(raw),'collection':pin(receipt_raw),'original_library_version':item['metadata'],
                 'reason':'byte-authenticated downloaded duplicate; original Library object and verified retained receipts preserved'}
        record(folder/'CACHE_RELEASE_INTENT.private.json',release)
        del raw
        archive.unlink()
        record(folder/'CACHE_RELEASE_RESULT.json',{'released':True,'archive':release['archive'],'collection':release['collection']})
        completed.append({'index':batch,'collection':release['collection'],'download':download,'collection_wait':result})
        print(json.dumps({'index':batch,'status':'COMPLETE','completed':len(completed),'new_model_or_DP_or_statistics':0}),flush=True)
    record(work/'TRANSPORT_COMPLETE.json',{'schema':'hepta-prefix103-transport-complete-v1',
        'status':'COMPLETE','count':103,'batches':completed,'wall_seconds':time.monotonic()-t0,
        'new_model_calls':0,'new_DP_calls':0,'new_statistics':0})

if __name__=='__main__':
    main()
