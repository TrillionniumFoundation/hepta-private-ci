"""Verify one preserved archive transfer; no scientific evaluation."""
from pathlib import Path
import base64,hashlib,io,json,zipfile

ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def write_new(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
receipt=json.loads((ROOT/'ORIGINAL_ARCHIVE_RECEIPT.json').read_text())
chunks=[];ledger=[]
for offset in range(0,receipt['bytes'],65536):
    path=ROOT/'archive_transfer'/('chunk_'+str(offset)+'_attempt1.json')
    tool=json.loads(path.read_text());assert not tool.get('isError')
    part=json.loads(tool['content'][0]['text'])
    b=base64.b64decode(part['data_base64'],validate=True)
    assert part['path']==receipt['path'] and part['version']==receipt['version']
    assert part['offset']==offset and part['next_offset']==offset+len(b)
    assert part['size']==receipt['bytes'] and part['eof']==(offset+len(b)==receipt['bytes'])
    assert len(b)==min(65536,receipt['bytes']-offset) and sha(b)==part['chunk_sha256']
    ledger.append({'offset':offset,'bytes':len(b),'sha256':sha(b),'tool_receipt_sha256':sha(path.read_bytes())})
    chunks.append(b)
raw=b''.join(chunks)
assert (len(raw),sha(raw))==(receipt['bytes'],receipt['sha256'])
archive=ROOT/'Hepta_Exposed17_Viability_All_Originals_20261218.private.zip'
write_new(archive,raw)
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    members=z.namelist();assert len(members)==len(set(members))==receipt['files']
    m=z.read('FULL_EVIDENCE_MANIFEST.json');assert sha(m)==receipt['manifest_sha256']
    manifest=json.loads(m);pins=manifest['files']
    assert len(pins)+1==len(members) and {x['path'] for x in pins}|{'FULL_EVIDENCE_MANIFEST.json'}==set(members)
    assert sum(x['bytes'] for x in pins)==receipt['content_bytes']
    for pin in pins:
        rel=Path(pin['path']);assert not rel.is_absolute() and '..' not in rel.parts
        b=z.read(pin['path']);assert (len(b),sha(b))==(pin['bytes'],pin['sha256'])
        write_new(ROOT/'verified_originals'/rel,b)
    write_new(ROOT/'verified_originals/FULL_EVIDENCE_MANIFEST.json',m)
for rel in ('EXECUTION_RECEIPT.json','output/RESULT.json','output/ALL_POLICIES_FROZEN.json'):
    assert (ROOT/'verified_originals'/rel).read_bytes()==(ROOT/'critical_originals'/rel).read_bytes()
summary={'schema':'viability17-archive-readback-verification.v1','archive_path':str(archive),
    'archive_bytes':len(raw),'archive_sha256':sha(raw),'content_files_verified':len(pins),
    'content_bytes':receipt['content_bytes'],'manifest_sha256':sha(m),'chunks':ledger,
    'binary_read_attempts':len(ledger),'binary_read_failures':0,'archive_terminal_read_attempts':2,
    'archive_terminal_read_failures':1,'scientific_reruns':0,'new_Actor_DP_optimizer_native_entropy':0}
write_new(ROOT/'ARCHIVE_READBACK_VERIFICATION.json',(json.dumps(summary,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({k:v for k,v in summary.items() if k!='chunks'},sort_keys=True))
