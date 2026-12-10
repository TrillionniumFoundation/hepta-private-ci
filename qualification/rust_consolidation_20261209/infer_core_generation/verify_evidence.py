#!/usr/bin/env python3
"""Verify the sealed infer-core evidence without extraction or execution."""
from pathlib import Path
import gzip,hashlib,io,json,tarfile
root=Path(__file__).resolve().parent
def sha(data):return hashlib.sha256(data).hexdigest()
manifest=json.loads((root/'MANIFEST.json').read_text())
for item in manifest['physical_files']:
 data=(root/item['path']).read_bytes()
 assert len(data)==item['bytes'] and sha(data)==item['sha256'],item['path']
payload=b''.join((root/x['path']).read_bytes() for x in manifest['payload_chunks'])
assert len(payload)==manifest['payload_bytes'] and sha(payload)==manifest['payload_sha256']
assert manifest['tar_bytes']<=32*1024*1024
with gzip.GzipFile(fileobj=io.BytesIO(payload)) as stream:
 raw=stream.read(manifest['tar_bytes']+1)
assert len(raw)==manifest['tar_bytes'] and sha(raw)==manifest['tar_sha256']
expected={x['path']:x for x in json.loads((root/'MEMBERS.json').read_text())}
seen=set();content={}
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
 for item in archive:
  assert item.isfile() and item.name in expected and item.name not in seen,item.name
  assert '/' not in item.name and item.name not in ['.','..']
  data=archive.extractfile(item).read();want=expected[item.name]
  assert len(data)==want['bytes'] and sha(data)==want['sha256'],item.name
  seen.add(item.name);content[item.name]=data
assert seen==set(expected)
source=json.loads(content['FINAL_SOURCE_FILES.json'])
for row in source:
 data=row['content'].encode()
 assert len(data)==row['bytes'] and sha(data)==row['sha256']
 assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==row['sha']
native=json.loads(content['NATIVE_RESULT.json'])
assert native['exit_code']==0 and native['working_tree_status_after']==''
assert native['source_tree']==native['source_tree_after']==manifest['source_tree']
assert b'69 tests run: 69 passed, 1 skipped' in content['infer-core-all-tests.stderr']
provenance=json.loads(content['SOURCE_PROVENANCE.json'])
assert sum(x['exact_original_blob'] for x in provenance['source_blobs'])==2
assert provenance['origin_history_merged'] is False
print(json.dumps({'verified':True,'raw_members':len(seen),'raw_bytes':sum(x['bytes'] for x in expected.values()),'source':native['source'],'tests_passed':69,'tests_skipped':1,'exact_original_blobs':2,'physical_files':len(manifest['physical_files'])+1},sort_keys=True))
