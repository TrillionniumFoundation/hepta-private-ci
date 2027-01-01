"""Read-only join of all 42 transport members and the frozen 37 scientific sources."""
import base64
import hashlib
import json
from pathlib import Path
import resource
import zlib

BASE = Path('/home/agent/ndu-r399-recovery/audit')
resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
checks = []


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def check(name, value):
    checks.append(dict(name=name, passed=bool(value)))
    if not value:
        raise AssertionError(name)


raw = (BASE/'training_context_transport_source_v1/SOURCE_PACKET.json').read_bytes()
check('whole original owner packet', pin(raw) == dict(bytes=677551, sha256='acf94f6c871cae16c856540d4445a78c9900d0e6a49e29ae0b0d3e40ece0c23a'))
rows = json.loads(raw)['files']
files = {}
check('18 members', len(rows) == 18)
for row in rows:
    name, data = row.get('name', row.get('filename')), row['content'].encode()
    check('member '+name, name not in files and pin(data) == {k: row[k] for k in ('bytes','sha256')})
    files[name] = data
template = json.loads(files['TRANSPORT_TEMPLATE.json'])
texts = json.loads(files['SOURCE_TEXTS_42.json'])
check('42 source declarations', len(template['sources']) == template['source_count'] == len(texts) == 42)
restored = {}
for name, item in template['sources'].items():
    decoder = zlib.decompressobj()
    data = decoder.decompress(base64.b85decode(item['compressed_b85']), 262145)
    check('source '+name, decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
          and len(data) <= 262144 and pin(data) == item['identity'] == texts[name]['identity']
          and data == texts[name]['content'].encode())
    restored[name] = data
check('300308 exact source bytes', sum(map(len, restored.values())) == 300308)
freeze_raw = files['FINAL_SOURCE_FREEZE.json']
check('original published scientific freeze', pin(freeze_raw) == dict(bytes=14334,
      sha256='7e6240b4cd4f12211c86135d2780493c093088e3555564c2fce58b339143d396')
      and restored[template['scientific_freeze_path']] == freeze_raw
      and template['scientific_freeze_identity'] == pin(freeze_raw))
science = json.loads(freeze_raw)['files']
check('exact37 scientific count', len(science) == template['scientific_source_count'] == 37)
for row in science:
    check('frozen scientific '+row['relative_path'],
          pin(restored['science_repo/'+row['relative_path']]) == {k: row[k] for k in ('bytes','sha256')})
for name in ('TRANSPORT_DRIVER.py','transport_io.py'):
    check('new transport '+name, restored['transport/'+name] == files['after/'+name])
for name in ('SCIENCE_CHILD.py','training_supervisor_540.py'):
    check('unchanged process contract '+name, restored['transport/'+name] == files['unchanged/'+name])
check('no invented environment success', template['environment_restore']['result'] is None
      and template['environment_restore']['job_id'] == '1a2d34e1e01-5600-2638')
check('fixed original14 inputs', len(template['private_inputs']) == 14
      and sum(row['bytes'] for row in template['private_inputs'].values()) == 3248049
      and template['input_manifest_sha256'] == 'c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b')
report = dict(schema='hepta.short-training.root-source-join.v1',status='PASS',
              check_count=len(checks),checks=checks,source_packet=pin(raw),
              mathematical_source_calls=0,model_calls=0,native_calls=0,
              physical_environment_admitted=False,normal_request_admitted=False)
out = json.dumps(report,sort_keys=True,separators=(',',':'))+'\n'
if json.loads(out)['check_count'] != 109:
    raise ValueError('serialized review completeness')
destination = BASE/'training_context_transport_source_v1/ROOT_SOURCE_JOIN.corrected.json'
with destination.open('x') as stream:
    stream.write(out)
print(json.dumps(dict(status='PASS',checks=len(checks),report=pin(out.encode()))))
