"""Freeze authored Rust text and diffs; no compiler, imports or scientific calls."""
import difflib
import hashlib
import json
from pathlib import Path

R = Path('/tmp/ndu-root-ca8ebade3ce1/moment_history_adapter_source_v1')
P = 'codex-rs/hepta-bellman-operator/src/'
basis = json.loads((R/'SOURCE_BASIS_V1.json').read_bytes())
def metadata(path):
    data = path.read_bytes()
    return {'path':str(path.relative_to(R)), 'bytes':len(data),
            'sha256':hashlib.sha256(data).hexdigest(), 'lines':data.count(b'\n')}
for pin in basis['existing_file_pins']:
    path = R/'basis'/pin['path']; data = path.read_bytes()
    git = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    if (len(data),hashlib.sha256(data).hexdigest(),git) != (pin['bytes'],pin['sha256'],pin['git_blob_sha1']):
        raise ValueError('base pin mismatch: '+pin['path'])
def diff(name, old, new):
    return ''.join(difflib.unified_diff(old.splitlines(keepends=True),new.splitlines(keepends=True),
                   fromfile='a/'+name if old else '/dev/null',tofile='b/'+name))
def get(folder, name):
    return (R/folder/(P+name)).read_text()
last = '\n#[cfg(test)]\n#[path = "research_moment_graph_tests.rs"]\nmod tests;\n'
complete = get('proposed','research_moment_graph.rs')
if not complete.endswith(last): raise ValueError('test block anchor')
intermediate = complete[:-len(last)]+'\n'
g1 = diff(P+'stochastic_finite_ndu.rs',get('basis','stochastic_finite_ndu.rs'),get('proposed','stochastic_finite_ndu.rs'))
g2 = diff(P+'lib.rs',get('basis','lib.rs'),get('proposed','lib.rs'))
for name in ['research_moment_history_types.rs','research_moment_graph_input.rs']:
    g2 += diff(P+name,'',get('proposed',name))
g2 += diff(P+'research_moment_graph.rs','',intermediate)
g3 = diff(P+'research_moment_graph.rs',intermediate,complete)
g3 += diff(P+'research_moment_graph_tests.rs','',get('proposed','research_moment_graph_tests.rs'))
(R/'patches').mkdir(exist_ok=True)
groups = []
for name, body in [('01_shared_counter.patch',g1),('02_typed_history_adapter.patch',g2),('03_history_regressions.patch',g3)]:
    path = R/'patches'/name
    with path.open('xb') as output: output.write(body.encode('utf-8'))
    added = sum(line.startswith('+') and not line.startswith('+++') for line in body.splitlines())
    if added > 500: raise ValueError('group line bound')
    groups.append({**metadata(path),'added_lines':added})
paths = sorted([x for folder in ['basis','proposed','patches'] for x in (R/folder).rglob('*') if x.is_file()])
paths += [R/'SOURCE_METHOD_V1.md',R/'SOURCE_BASIS_V1.json',R/'FREEZE_SOURCE_V1.py']
files = [metadata(x) for x in paths]
freeze = {'schema':'hepta.research-moment-history.source-freeze.v1',
          'status':'SOURCE_ONLY_UNFORMATTED_NOT_COMPILED','base_commit':basis['base_commit'],
          'files':files,'payload_count':len(files),'payload_bytes':sum(x['bytes'] for x in files),
          'patch_groups':groups,'planned':basis['planned'],'actual':basis['actual'],
          'execution_authority':'DENY_ALL'}
data=(json.dumps(freeze,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
with (R/'SOURCE_FREEZE_V1.json').open('xb') as output: output.write(data)
freeze_pin=metadata(R/'SOURCE_FREEZE_V1.json')
candidate={'schema':'hepta.research-moment-history.source-candidate.v1',
           'status':freeze['status'],'root':str(R),'source_freeze':freeze_pin,
           'base_commit':basis['base_commit'],'existing_file_pins':basis['existing_file_pins'],
           'proposed_files':[x for x in files if x['path'].startswith('proposed/')],
           'patch_groups':groups,'pending':basis['pending'],'actual':basis['actual'],
           'execution_authority':'DENY_ALL'}
with (R/'SOURCE_CANDIDATE_V1.json').open('xb') as output:
    output.write((json.dumps(candidate,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'freeze':freeze_pin,'candidate':metadata(R/'SOURCE_CANDIDATE_V1.json'),
                  'files':len(files),'bytes':freeze['payload_bytes'],'groups':groups,
                  'compiler':0,'tests':0,'scientific_calls':0},ensure_ascii=False))
