"""Frozen metadata-only successor map. No scientific or provider operation."""
import hashlib
import io
import json
from pathlib import Path
import stat
import zipfile
MAP_SHA = '5f2c87d1004f21de1b58ccb267e624cae31a4be5c6e53c71c850500721f9de3b'
ROOT = Path(__file__).resolve().parent
def need(ok, label):
    if not ok: raise ValueError(label)
def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def jb(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def read(path, cap, expected=None):
    path=Path(path)
    need(path.is_absolute() and not path.is_symlink(),'absolute regular resource input')
    for parent in path.parents: need(not parent.is_symlink(),'no resource parent symlink')
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=cap,'bounded resource file')
    raw=path.read_bytes(); after=path.lstat()
    keys=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink')
    need(len(raw)==before.st_size and all(getattr(before,k)==getattr(after,k) for k in keys),'stable resource read')
    if expected is not None: need(pin(raw)=={k:expected[k] for k in ('bytes','sha256')},'resource pin')
    return raw
def mapping():
    raw=read(ROOT/'RESOURCE_BATCH_MAP.json',1<<20)
    need(pin(raw)['sha256']==MAP_SHA,'exact frozen resource map')
    value=json.loads(raw)
    need(value['schema']=='fixed-c-resource-continuation-v5' and len(value['construct'])==20 and len(value['audit'])==20,'resource map shape')
    ids=[r['actual_request_id'] for phase in ('construct','audit') for r in value[phase]]
    need(len(ids)==len(set(ids))==40,'unique resource request axis')
    for phase in ('construct','audit'): need([r['batch_index'] for r in value[phase]]==list(range(20)),'fixed resource axis')
    return value
def task_id(phase,index):
    need(phase in ('construct','audit') and type(index) is int and 0<=index<20,'enumerated resource phase/index')
    return mapping()[phase][index]['actual_request_id']
def validate_prepared(prepared,phase):
    value=mapping(); index=prepared['batch_index']
    need(phase in ('construct','audit') and type(index) is int and 0<=index<20,'resource batch index')
    row=value[phase][index]
    need(prepared['request_id']==row['actual_request_id'],'explicit resource mapping')
    if phase=='audit': return row
    need(pin(jb(prepared))==row['prepared_row'],'complete frozen construction row')
    original=read(ROOT/row['scientific_batch_reference'],1<<20,row['scientific_batch'])
    actual=read(prepared['batch_path'],1<<20,prepared['batch']); before=json.loads(original)
    need(before['request_id']==row['original_scientific_request_id'] and before['batch_index']==index,'original scientific axis')
    if index<10: need(actual==original,'reused prefix BATCH unchanged')
    else:
        before['request_id']=row['actual_request_id']
        need(actual==jb(before),'only enumerated request field changed')
    inventory={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in prepared['private_inventory']}
    need(inventory['PAYLOAD.zip']==row['scientific_payload'] and inventory['CODE.zip']==value['scientific_code_zip'],'scientific payload and code unchanged')
    old=json.loads(read(ROOT/'C10_RETIREMENT.json',65536,value['c10_retirement']))['result']
    obs=old['receipts']['provision_observation']
    need(old['request_id']==value['retired_request_id'] and old['state']=='REJECTED' and
         obs['phase']=='allocation_absent' and obs['runtime_submit_attempts']==1 and obs['kernel_submit_attempts']==0 and
         not old.get('adapter_job_id') and set(old['effects'])=={'allocate'} and
         old['outcome']['compute_succeeded'] is False and old['outcome']['original_request_must_not_be_replayed'] is True,
         'retained allocation-only failure; no revival')
    second=json.loads(read(ROOT/'C17_RETIREMENT.json',65536,value['c17_retirement']))['result']
    observed=second['receipts']['provision_observation']
    need(second['request_id']==value['second_retired_request_id'] and second['state']=='REJECTED' and
         observed['phase']=='allocation_absent' and observed['runtime_submit_attempts']==1 and observed['kernel_submit_attempts']==0 and
         not second.get('adapter_job_id') and set(second['effects'])=={'allocate'} and
         second['outcome']['compute_succeeded'] is False and second['outcome']['original_request_must_not_be_replayed'] is True and
         second['request_id'] not in [r['actual_request_id'] for r in value['construct']],
         'second retained allocation-only retirement; no replay')
    return row
def validate_reused_receipts(prepared,raw):
    index=prepared['batch_index']
    if index>=17: return
    value=mapping(); manifest=json.loads(read(ROOT/'PREFIX272_REUSE_MANIFEST.json',1<<20,value['prefix_reuse_manifest']))
    row=manifest['batches'][index]
    need(row['batch_index']==index and row['request_id']==prepared['request_id'],'same retained prefix axis')
    need({k:pin(v) for k,v in raw.items()}==row['raw_formal_receipts'],'all nine prefix receipt bytes unchanged')
    need(pin(raw['result'])==row['artifact'],'prefix whole artifact unchanged')
    with zipfile.ZipFile(io.BytesIO(raw['result'])) as archive:
        infos=archive.infolist()
        need(len(infos)==len(row['members'])<=64 and len(infos)==len(set(archive.namelist())),'exact prefix member axis')
        expected={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in row['members']}
        need(set(archive.namelist())==set(expected),'exact prefix names')
        for info in infos:
            need(info.compress_type==zipfile.ZIP_STORED and info.file_size<=7<<19 and not info.is_dir() and not info.flag_bits&1,'stored prefix member')
            need(pin(archive.read(info))==expected[info.filename],'prefix member byte identity')
