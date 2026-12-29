"""Local byte/CRC/manifest validation only; no scientific code import."""
from pathlib import Path
import base64,gzip,hashlib,io,json,zipfile
ROOT=Path(__file__).resolve().parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
chunks=[];cursor=0;version=None;records=[]
for f in sorted((ROOT/'transport_chunks').glob('*.tool.json')):
    v=json.loads(json.loads(f.read_text())['content'][0]['text'])
    if version is None:version=v['version']
    b=base64.b64decode(v['data_base64'],validate=True)
    assert v['offset']==cursor and v['version']==version and v['size']==1861370 and v['chunk_sha256']==hashlib.sha256(b).hexdigest()
    cursor+=len(b);assert cursor==v['next_offset']
    records.append({'tool_file':str(f.relative_to(ROOT)),'offset':v['offset'],'bytes':len(b),'sha256':v['chunk_sha256'],'eof':v['eof']})
    chunks.append(b)
assert len(chunks)==29 and cursor==1861370 and v['eof']
wrapper=b''.join(chunks);assert pin(wrapper)=={'bytes':1861370,'sha256':'273e32931520dc46668e2bf5ef89ad8d9cf1a95c2524fb21c9587b610aca022f'}
(ROOT/'first_readback_v2.original.zip.gz').open('xb').write(wrapper)
raw=gzip.decompress(wrapper);assert pin(raw)=={'bytes':10068504,'sha256':'8d4f6d0c9b773c3eb58df3b2ed81ce890fef668415baef6d1aea27ec10efd170'}
out=ROOT/'actual_readback';out.mkdir(exist_ok=False)
checks=[];members={}
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    mfraw=z.read('FILE_MANIFEST.json');mf=json.loads(mfraw)
    assert mf['inventory_errors']==[] and len(z.infolist())==69 and len(set(z.namelist()))==69
    assert set(z.namelist())==set(mf['files'])|{'FILE_MANIFEST.json'}
    for row in z.infolist():
        name=row.filename;p=Path(name)
        assert not p.is_absolute() and '..' not in p.parts and p.as_posix()==name and not row.is_dir()
        assert ((row.external_attr>>16)&0o170000)!=0o120000
        b=z.read(row);expected=mf['files'].get(name,pin(mfraw));assert pin(b)==expected
        target=out/p;target.parent.mkdir(parents=True,exist_ok=True);target.open('xb').write(b)
        members[name]=pin(b);checks.append({'check':'archive complete member SHA and EOF CRC '+name,'passed':True})
expected=json.loads((ROOT/'supplement_v1/TRANSPORT_REPORT.original.json').read_text())['member_identities'];assert members==expected
result=json.loads((out/'READBACK_RESULT.json').read_text());process=json.loads((out/'PROCESS.json').read_text());allchecks=json.loads((out/'CHECKS.json').read_text())
assert result['passed'] is True and result['checks']==len(allchecks['checks'])==10166 and allchecks['passed'] is True and all(c['passed'] is True for c in allchecks['checks'])
assert process['status']=='PASSED' and process['error'] is None and process['finalization_errors']==[] and result['original_status']=='FAILED'
assert (out/'READBACK_RESULT.json').read_bytes()==(ROOT/'READBACK_RESULT.original.json').read_bytes()
for n in ('SOURCE_AFTER.json','PROCESS.json','FILE_MANIFEST.json'):
    checks.append({'check':'saved '+n+' complete','passed':True})
report={'schema':'ndu.T.local-complete-transport.v1','passed':True,'wrapper':pin(wrapper),'original_audit_archive':pin(raw),'original_members':members,'download_chunks':records,'version':version,'normal_review':'LOCAL_NORMAL_AND_RESULT_REVIEW.json','original_science_status':'FAILED','complete_scientific_returns_independently_verified':True,'readonly_checks':10166,'checks':checks,'actual_audit_process':process,'no_scientific_replay':True,'new_target_source_reads':0}
(ROOT/'LOCAL_COMPLETE_TRANSPORT_REVIEW.json').open('x').write(json.dumps(report,sort_keys=True,indent=2)+'\n')
print(json.dumps({'passed':True,'members':69,'checks':10166,'wrapper':pin(wrapper),'audit_process':process,'files':list(members)},ensure_ascii=False))
