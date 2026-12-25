"""Create-only final metadata transport; never open model/world payloads."""
from pathlib import Path
import base64
import hashlib
import json
import os
import resource
import stat
import sys

ROOT=Path('/home/qian-qi/wsp0b80-q147-filtered-teacher-box-lp-v3')
NAMES={'REAL_PROTOCOL_FROZEN.json','SELECTED_INPUTS_DRAFT.json','QUALIFIED_SOLVER_PROFILE.json',
    'FILTER_H_LOGS.json','FILTER_H_STATUS.json','PARENT_PRODUCER_H_TERMINAL.json',
    'PARENT_PRODUCER_RESULT.json','REWARD_H_LOGS.json','REWARD_H_STATUS.json',
    'SYNTHETIC_H_STATUS.json','SYNTHETIC_H_LOGS.json',
    'PRIOR_LP_H_START.json','PRIOR_LP_H_STATUS.json','PRIOR_LP_H_LOGS.json'}
def need(value,message):
    if not value:raise ValueError(message)
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def jb(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
def read(path,expected):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==expected['bytes']<=768<<10,'regular bounded frozen input')
        parts=[];left=a.st_size
        while left:
            chunk=os.read(fd,min(left,65536));need(chunk,'complete source/control input')
            parts.append(chunk);left-=len(chunk)
        b=os.fstat(fd)
        need(all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable same descriptor')
    finally:os.close(fd)
    raw=b''.join(parts);need(pin(raw)==expected,'whole original byte identity');return raw
def write(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);need(n>0,'complete create-only control write');view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    need(read(path,pin(raw))==raw,'whole create-only control readback')

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.umask(0o077)
    incoming=sys.stdin.buffer.read((1<<20)+1);need(len(incoming)<=1<<20,'bounded transport')
    data=json.loads(incoming);need(data['root']==str(ROOT),'fixed reviewed source root')
    need(ROOT.is_dir() and not ROOT.is_symlink() and not (ROOT/'real_once').exists(),'original real event not started at destination')
    rows=data['files'];need(type(rows) is list and len(rows)==14,'exact fourteen metadata controls')
    decoded={};total=0
    for row in rows:
        name=row['name'];need(name in NAMES and name not in decoded,'fixed unique control basename')
        raw=base64.b64decode(row['base64'],validate=True)
        need(pin(raw)=={k:row[k] for k in ('bytes','sha256')},'whole incoming control identity')
        total+=len(raw);need(total<=768<<10,'whole metadata transport cap');decoded[name]=raw
    need(set(decoded)==NAMES,'complete metadata axis')
    protocol=json.loads(decoded['REAL_PROTOCOL_FROZEN.json'])
    need(protocol['status']=='FROZEN_REVIEWED_ONCE' and protocol['remote_root']==str(ROOT) and
        protocol['event']=='wsp0b80-q147-teacher-box-sealed-matrix-threads1-once-v1','fixed actual scientific identity')
    sources=[]
    for name,identity in protocol['source_files'].items():
        need(Path(name).name==name,'source basename');read(ROOT/name,identity)
        sources.append(dict(name=name,**identity))
    need(len(sources)==30,'complete reviewed continuation source axis')
    need(pin(decoded['SELECTED_INPUTS_DRAFT.json'])==protocol['selected_inputs'],'selected metadata original word identity')
    need(pin(decoded['QUALIFIED_SOLVER_PROFILE.json'])==protocol['qualified_solver_profile'],'qualified profile exact copy')
    q=protocol['synthetic_qualification']
    need(read(Path(q['profile']['path']),{k:q['profile'][k] for k in ('bytes','sha256')})==decoded['QUALIFIED_SOLVER_PROFILE.json'],
        'copy comes from original successful synthetic profile')
    read(Path(q['result']['path']),{k:q['result'][k] for k in ('bytes','sha256')})
    for name,raw in decoded.items():write(ROOT/name,raw)
    record=dict(complete=True,transport_only=True,scientific_execution=0,actual_payload_reads=0,
        original_sources_verified=sources,new_files=[dict(name=n,**pin(b)) for n,b in decoded.items()],
        source_and_control_full_readback=True,stdin_identity=pin(incoming))
    receipt=jb(record);write(ROOT/'REAL_CONTROL_STAGE_READBACK.json',receipt)
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(jb(dict(complete=True,new_files=14,source_files=30,control_bytes=total,
        receipt=pin(receipt),scientific_execution=0)).decode(),end='',flush=True)

if __name__=='__main__':main()
