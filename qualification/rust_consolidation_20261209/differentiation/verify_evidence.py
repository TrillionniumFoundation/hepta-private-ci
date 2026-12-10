#!/usr/bin/env python3
"""Verify immutable source and native evidence without executing archived code."""
import gzip,hashlib,io,json,re,tarfile,xml.etree.ElementTree as ET
from pathlib import Path,PurePosixPath
root=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
manifest=json.loads((root/'MANIFEST.json').read_text())
for row in manifest['files']:
 b=(root/row['path']).read_bytes()
 assert len(b)==row['bytes'] and sha(b)==row['sha256'] and blob(b)==row['git_blob']
idx=json.loads((root/'EVIDENCE_INDEX.json').read_text())
members_manifest=json.loads((root/'EVIDENCE_MANIFEST.json').read_text())
payload=(root/'evidence.tar.gz').read_bytes()
assert len(payload)==idx['archive_bytes'] and sha(payload)==idx['archive_sha256']
with gzip.GzipFile(fileobj=io.BytesIO(payload)) as stream:raw=stream.read(8*1024*1024+1)
assert len(raw)<=8*1024*1024
content={}
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
 for member in archive:
  p=PurePosixPath(member.name)
  assert member.isfile() and not p.is_absolute() and '..' not in p.parts
  assert member.name not in content and member.size<=2*1024*1024
  content[member.name]=archive.extractfile(member).read()
expected={x['path']:x for x in members_manifest['members']}
assert set(content)==set(expected)|{'EVIDENCE_MANIFEST.json'}
assert len(expected)==91 and sum(len(content[n]) for n in expected)==1101020
assert content['EVIDENCE_MANIFEST.json']==(root/'EVIDENCE_MANIFEST.json').read_bytes()
for n,row in expected.items():
 b=content[n]
 assert len(b)==row['bytes'] and sha(b)==row['sha256'] and blob(b)==row['git_blob'],n
v=json.loads((root/'VALIDATION.json').read_text())
j=ET.fromstring(content['native-evidence/junit.xml']);cases=list(j.iter('testcase'))
assert len(cases)==98 and all(not any(x.tag in ['failure','error','skipped'] for x in c) for c in cases)
names={c.attrib['name'] for c in cases}
log=content['native-evidence/package-test.stderr'].decode()
passed={s.strip().split()[-1] for s in log.splitlines() if re.search(r'\bPASS\s*\[',s)}
assert names==passed==set(v['all_passed_test_names'])
assert all(n in names for n in v['original_donor_tests_passed'].values())
assert len(v['original_donor_tests_passed'])==19
assert v['test_command_exit_code']==0 and v['outer_runner_exit_code']==1
assert j.attrib['uuid']==v['nextest_run_id']
objects={blob(b):b for b in content.values()}
for path,row in v['source_blobs'].items():
 b=objects[row['blob']]
 assert len(b)==row['bytes'] and sha(b)==row['sha256'],path
pack=(root/'differentiation.pack').read_bytes()
assert len(pack)==idx['pack']['bytes'] and sha(pack)==idx['pack']['sha256']
job=json.loads((root/'ROOT_NATIVE_TEST_JOB_STATUS.json').read_text())
collector=json.loads((root/'ROOT_COLLECTOR_JOB_STATUS.json').read_text())
assert job['state']=='failed' and job['exit_code']==1 and job['terminal_publication_confirmed']
assert collector['state']=='succeeded' and collector['exit_code']==0 and collector['terminal_publication_confirmed']
read=json.loads((root/'ROOT_NATIVE_TEST_JOB_READ.json').read_text())
assert json.loads(read['stdout']['text'])['exit_code']==0
assert 'AssertionError: []' in read['stderr']['text']
mapping=json.loads((root/'SOURCE_MERGE_MAPPING.json').read_text())
proof=json.loads((root/'ROOT_ACTUAL_MERGE.json').read_text())
assert proof['returncode']==0 and proof['stdout'].strip()==mapping['source_merge_tree']
assert proof['parents']==[mapping['integration_parent'],mapping['api_source']]
assert not mapping['original_donor_history_merged']
assert not mapping['production_training_inference_or_topology_mutation_qualified']
print(json.dumps(dict(verified=True,raw_members=91,source_paths=10,tests_passed=98,
 tests_skipped=0,original_donor_tests=19,outer_job_exit=1,collector_exit=0,
 source_tree=mapping['source_tree'],merge_tree=mapping['source_merge_tree']),sort_keys=True))
