"""Assemble complete version-bound official collection without re-running science."""
import hashlib
import json
from pathlib import Path

base = Path(__file__).resolve().parent
record = json.loads((base/'COLLECT_RESULT.private.json').read_text())['result']
assert record['state']=='COLLECTED'
assert record['receipts']['release']['phase']=='released'
assert record['receipts']['observation']['submit_attempts']==1
work = Path('/tmp/wsp-factored33-collected-7b12-v2')
output = work/'artifacts'
output.mkdir(exist_ok=True)
files=[]
for manifest_name,pin in record['artifact_manifest'].items():
    name=manifest_name+'.log' if manifest_name in ('stdout','stderr') else manifest_name
    items=[]
    for source in (work/'chunks').glob(name+'.*.json'):
        metadata=json.loads(source.read_text())
        items.append((metadata['offset'],source,metadata))
    assert items
    position=0
    version=items[0][2]['version']
    body=bytearray()
    for offset,source,metadata in sorted(items):
        assert offset==position and metadata['version']==version
        chunk=source.with_suffix('').read_bytes()
        assert hashlib.sha256(chunk).hexdigest()==metadata['chunk_sha256']
        assert metadata['next_offset']==offset+len(chunk)
        assert metadata['size']==pin['size']
        body.extend(chunk)
        position+=len(chunk)
    assert sorted(items)[-1][2]['eof'] is True
    assert len(body)==pin['size'] and hashlib.sha256(body).hexdigest()==pin['sha256']
    with (output/name).open('xb') as stream:stream.write(body)
    files.append(dict(file=name,bytes=len(body),sha256=pin['sha256'],chunks=len(items),version=version))
assert len(files)==9
receipt=dict(schema='hepta-factored33-collection-transfer-v1',files=files,
    all_official_files_present=True,source_versions_pinned=True,
    original_request='wsp25-7b12-factored33-full-horizon-v2',
    official_state='COLLECTED',owned_runtime_release='released',
    science_submissions=1,transport_chunk_count=sum(x['chunks'] for x in files),
    total_bytes=sum(x['bytes'] for x in files),new_scientific_executions=0)
body=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
with (base/'TRANSFER_RECEIPT.json').open('xb') as stream:stream.write(body)
print(json.dumps(dict(files=len(files),bytes=receipt['total_bytes'],receipt_sha256=hashlib.sha256(body).hexdigest(),directory=str(output))))
