"""Freeze complete private inputs and the portable entry; no model or DP execution."""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile

ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'source'

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()

def save(name,raw):
    with (ROOT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.chmod(ROOT/name,0o600)

def change(body,a,b):
    if body.count(a)!=1:raise ValueError('ENTRY_PATCH_NOT_UNIQUE:'+a[:80])
    return body.replace(a,b)

def write_zip(path,members):
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(members.items()):
            i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o600<<16
            z.writestr(i,raw)
    os.chmod(path,0o600)
    fd=os.open(path,os.O_RDONLY);os.fsync(fd);os.close(fd)
    with zipfile.ZipFile(path) as z:
        if set(z.namelist())!=set(members):raise ValueError('ZIP_INVENTORY')
        for name,raw in members.items():
            if z.read(name)!=raw:raise ValueError('ZIP_READBACK')

def main():
    oldfreeze=(OLD/'SOURCE_FREEZE.json').read_bytes()
    assert hashlib.sha256(oldfreeze).hexdigest()=='f750382884872b80bea78183010b29fc46d833b6e4b1dabbb9c396ce1e564c4b'
    for row in json.loads(oldfreeze)['files']:
        assert pin((OLD/row['file']).read_bytes())=={k:row[k] for k in ('bytes','sha256')}
    with zipfile.ZipFile(OLD/'ACTIVE_INPUTS.private.zip') as z:
        names=z.namelist();assert len(names)==len(set(names))==52
        oldmanifest=json.loads(z.read('INNER_MANIFEST.json'))['files']
        assert set(oldmanifest)==set(names)-{'INNER_MANIFEST.json'}
        members={name:z.read(name) for name in oldmanifest}
        for name,expected in oldmanifest.items():assert pin(members[name])==expected
    for name in ('evidence_io.py','bellman_driver.py','qualification_initial.py','PROTOCOL.json'):
        members[name]=(ROOT/name).read_bytes()
    for name in ('graph_core.py','risk_core.py','input_loader.py','qualification.py','INPUT_PINS.json'):
        assert members[name]==(ROOT/name).read_bytes()
    input_rows=[name for name in members if name.startswith('inputs/')]
    assert len(input_rows)==38
    for name in input_rows:assert pin(members[name])==oldmanifest[name]
    for name,raw in members.items():
        if name.endswith('.py'):ast.parse(raw,filename=name)
    inner=encode({'schema':'hepta-bellman-support-private-input-manifest-v1','files':{name:pin(raw) for name,raw in sorted(members.items())}})
    payload=dict(members,**{'INNER_MANIFEST.json':inner})
    assert len(payload)<=96 and sum(map(len,payload.values()))<=8*1024**2
    assert all(len(x)<=4*1024**2 for x in payload.values())
    bundle=ROOT/'BELL_INPUTS.private.zip';write_zip(bundle,payload);bundle_pin=pin(bundle.read_bytes())
    assert bundle_pin['bytes']<=4*1024**2
    source=(OLD/'SOURCE.py').read_text()
    source,n=re.subn(r"ARCHIVE_SHA256 = '[0-9a-f]{64}'","ARCHIVE_SHA256 = '"+bundle_pin['sha256']+"'",source);assert n==1
    source,n=re.subn(r"ARCHIVE_BYTES = [0-9]+","ARCHIVE_BYTES = "+str(bundle_pin['bytes']),source);assert n==1
    source,n=re.subn(r"INNER_SHA256 = '[0-9a-f]{64}'","INNER_SHA256 = '"+hashlib.sha256(inner).hexdigest()+"'",source);assert n==1
    source=change(source,"REQUEST = 'wsp25-7b12-known-law-active-support-v1'","REQUEST = 'wsp25-7b12-known-law-bellman-support-v1'")
    source=change(source,"['PROPOSAL.policy', 'PRICE.policy', 'DECISIONS.private.bin']","['PROPOSAL.policy', 'PRICE.policy', 'INITIAL.policy', 'DECISIONS.private.bin']")
    source=change(source,"+['VALUES_PART%d.private.bin'%i for i in range(2)]","+['VALUES_PART%d.private.bin'%i for i in range(2)]+['INITIAL_VALUES_PART%d.private.bin'%i for i in range(2)]")
    source=change(source,"'ACTIVE_INPUTS.private.zip'","'BELL_INPUTS.private.zip'")
    source=change(source,"'hepta-active-support-preparation-v1'","'hepta-bellman-support-preparation-v1'")
    source=change(source,"new_DP_bound=[0,1]","new_DP_bound=[0,2]")
    source=change(source,"        import driver\n","        import bellman_driver as driver\n")
    ast.parse(source);save('SOURCE.py',source.encode())
    total_bound=(2*(4*8216+1188*8238)+4*3245834+8*2322480+1060000+2*1048576+65536+131072+3*396+4127216+4*65536)
    assert total_bound<64*1024**2
    report={'schema':'hepta-bellman-support-build-receipt-v1','private_input':bundle_pin,
        'inner_manifest':pin(inner),'members':len(payload),'uncompressed_bytes':sum(map(len,payload.values())),
        'original_raw_input_count_unchanged':38,'all_raw_inputs_byte_identical':True,
        'source':pin(source.encode()),'fixed_artifact_files':28,'body_slots':26,
        'worst_total_bytes_with_pending_and_logs':total_bound,'new_scientific_operations':0}
    save('BUILD_RECEIPT.json',encode(report))
    rows=[]
    for path in sorted(ROOT.rglob('*')):
        if path.is_file():
            name=str(path.relative_to(ROOT))
            if '__pycache__' in path.parts:raise ValueError('UNEXPECTED_BYTECODE')
            raw=path.read_bytes()
            if name.endswith('.py'):ast.parse(raw,filename=name)
            rows.append(dict(file=name,**pin(raw)))
    freeze={'schema':'hepta-bellman-support-source-freeze-v1','request_id':'wsp25-7b12-known-law-bellman-support-v1',
        'files':rows,'scientific_executions_before_freeze':0}
    save('SOURCE_FREEZE.json',encode(freeze))
    original_names=[r['file'] for r in rows]+['SOURCE_FREEZE.json']
    archive=ROOT/'Hepta_Bellman_Support_v1_Frozen_Source_20261225_7b12.private.zip'
    write_zip(archive,{name:(ROOT/name).read_bytes() for name in original_names})
    prefix='research/wsp_weight_space_20261225_7b12/neuron/bellman_support_v1'
    entries=[dict(path=prefix+'/'+name,encoding='base64',content=base64.b64encode((ROOT/name).read_bytes()).decode(),**pin((ROOT/name).read_bytes())) for name in original_names if name!='BELL_INPUTS.private.zip']
    save('PREPARATION_PUBLIC_ENTRIES.json',(json.dumps({'schema':'hepta-public-git-entries-v1','entries':entries},sort_keys=True,separators=(',',':'))+'\n').encode())
    receipt=dict(report,source_freeze=pin((ROOT/'SOURCE_FREEZE.json').read_bytes()),
        frozen_files=len(rows),frozen_archive=pin(archive.read_bytes()),
        public_entries=pin((ROOT/'PREPARATION_PUBLIC_ENTRIES.json').read_bytes()))
    save('SOURCE_ARCHIVE_RECEIPT.json',encode(receipt))
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print(json.dumps(receipt,sort_keys=True),flush=True)

if __name__=='__main__':main()
