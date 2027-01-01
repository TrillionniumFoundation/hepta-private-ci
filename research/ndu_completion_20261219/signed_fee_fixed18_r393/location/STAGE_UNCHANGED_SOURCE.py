"""Create the unchanged finite source on a normal writable volume; no qualification."""
from pathlib import Path
import hashlib
import json
import os

SOURCE = Path('/workspace/scratch/282018167c22/r392_signed_fee_qualification_source_v1')
OUT = Path(__file__).parent
TARGET = Path('/home/agent/ndu-signed-fees-fixed18-282018-r392-v1')


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write_new(path, raw):
    fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd,view)
            assert 0<count<=len(view)
            view=view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    assert path.read_bytes()==raw


old_raw=(SOURCE/'RUN_FREEZE.json').read_bytes()
assert pin(old_raw)==dict(bytes=2681,sha256='2090fd27018ce3931ec8f0328f9e02d606a6b64ad2c24ec01de6e0a616c927cb')
old=json.loads(old_raw)
assert not Path(old['execution_root']).exists()
assert not TARGET.exists() and TARGET.parent.is_dir()
fs=os.statvfs(TARGET.parent)
free=fs.f_bavail*fs.f_frsize
assert free>=old['limits']['free_disk_floor']==268435456
new=dict(old,execution_root=str(TARGET))
assert {k for k in new if new[k]!=old[k]}=={'execution_root'}
new_raw=(json.dumps(new,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
buffers={}
for name,expected in old['files'].items():
    raw=(SOURCE/name).read_bytes()
    assert pin(raw)==expected
    buffers[name]=raw
os.mkdir(TARGET,0o700)
os.mkdir(TARGET/'source',0o700)
for name,raw in buffers.items():
    write_new(TARGET/name,raw)
write_new(TARGET/'RUN_FREEZE.json',new_raw)
for directory in (TARGET/'source',TARGET,TARGET.parent):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
request=dict(argv=[new['interpreter']['path'],'-I','-S','-B',
    str(TARGET/'RUN_ONCE.py'),pin(new_raw)['sha256']],cwd=str(TARGET),
    operation_key=new['operation_key'],launch_attempted=False,qualification_calls=0)
report=dict(schema='hepta.signed-fees.fixed18.location-admission.v2',status='STAGED_SOURCE_ONLY',
    old_freeze=pin(old_raw),new_freeze=pin(new_raw),only_changed_field='execution_root',
    old_execution_root=old['execution_root'],new_execution_root=str(TARGET),
    source_files_before_after_exact=old['files'],file_count=7,free_before_bytes=free,
    device=TARGET.stat().st_dev,free_floor_bytes=268435456,
    mathematical_entry_calls=0,model_calls=0,provider_calls=0,H_calls=0,
    prior_stage_exit=2,prior_stage_created_root=False,
    same_scientific_operation_not_previously_dispatched=True,
    scope='Only the unexecuted physical location changes; all code, inputs, limits and case counts are unchanged.')
for name,value in [('LOCATION_CHANGE.json',report),('LOCAL_REQUEST.json',request)]:
    write_new(OUT/name,(json.dumps(value,sort_keys=True,indent=2)+'\n').encode())
write_new(OUT/'RUN_FREEZE.json',new_raw)
print(json.dumps(report,sort_keys=True))

