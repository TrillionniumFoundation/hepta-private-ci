#!/usr/bin/env python3
"""Verify evidence hashes without extracting or executing archived content."""
import gzip,hashlib,io,json,tarfile
from pathlib import Path
root=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
manifest=json.loads((root/'MANIFEST.json').read_text())
for row in manifest['files']:
 b=(root/row['path']).read_bytes()
 assert len(b)==row['bytes'] and sha(b)==row['sha256'],row['path']
native=json.loads((root/'PACKAGE.json').read_text());v=native['validation']
assert native['failed'] is None and v['test_summary']=='248 tests run: 248 passed, 0 skipped'
assert v['source_unchanged_after_validation']
job=json.loads((root/'JOB_STATUS.json').read_text())
assert job['state']=='succeeded' and job['exit_code']==0
assert job['output_complete'] and job['output_durable'] and job['terminal_publication_confirmed']
payload=(root/'complete-evidence.tar.gz').read_bytes()
assert len(payload)==native['archive']['size'] and sha(payload)==native['archive']['sha256']
with gzip.GzipFile(fileobj=io.BytesIO(payload)) as g:raw=g.read(4*1024*1024+1)
assert len(raw)<=4*1024*1024
members={}
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
 for item in archive:
  assert item.isfile() and '/' not in item.name and item.name not in ['.','..']
  assert item.name not in members and item.size<=2*1024*1024
  members[item.name]=archive.extractfile(item).read()
assert len(members)==native['archive']['members']
rows=json.loads(members['MANIFEST.json'])['files']
assert set(members)=={'MANIFEST.json'}|{x['name'] for x in rows}
for row in rows:
 b=members[row['name']]
 assert len(b)==row['size'] and sha(b)==row['sha256'],row['name']
assert b'248 tests run: 248 passed, 0 skipped' in members['full-package.stderr']
source=json.loads((root/'FINAL_SOURCE_FILES.json').read_text());assert len(source)==14
for row in source:
 b=row['content'].encode()
 assert len(b)==row['bytes'] and sha(b)==row['sha256']
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==row['sha']
 assert v['blobs'][row['path']]==row['sha']
history=(root/'history.pack').read_bytes()
assert len(history)==v['history_pack']['size'] and sha(history)==v['history_pack']['sha256']
mapping=json.loads((root/'SOURCE_MAPPING.json').read_text())
proof=json.loads((root/'ACTUAL_MERGE.json').read_text())
assert proof['returncode']==0 and proof['stdout'].strip()==mapping['source_merge_tree']
assert proof['parents']==[mapping['prior_integration'],mapping['api_source']]
assert mapping['native_source_tree']==v['final_tree']
assert not mapping['production_owner_adapter_qualified'] and not mapping['original_red_observed']
assert mapping['original_red_historical_outcome']=='unknown'
assert not mapping['original_red_current_quiescence_verified']
print(json.dumps(dict(verified=True,tests_passed=248,tests_skipped=0,source_files=14,
 raw_members=len(members),physical_files=len(manifest['files'])+1,
 source_tree=mapping['native_source_tree'],actual_merge_tree=mapping['source_merge_tree']),sort_keys=True))
