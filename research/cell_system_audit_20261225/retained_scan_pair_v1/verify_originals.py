"""Read and verify the original collected archive; never execute its source."""
import hashlib
import io
import json
from pathlib import Path
import stat
import sys
import tarfile
import time

began = time.monotonic_ns()
request = json.load(sys.stdin)
def require(ok, message):
    if not ok:
        raise ValueError(message)
def read(p):
    path = Path(p['path'])
    require(all(not x.is_symlink() for x in (path, *path.parents)), 'unalias retained artifact')
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 16*1048576, 'bounded ordinary retained artifact')
    raw = path.read_bytes()
    stamp = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    require(stamp(path.lstat()) == stamp(before) and len(raw) == p['bytes'] and hashlib.sha256(raw).hexdigest() == p['sha256'], 'complete original artifact pin')
    return raw
pins = {p['name']: p for p in request['files']}
require(set(pins) == {'TASK_RESULT.json','TASK_TERMINAL.json','EVIDENCE.tar','EVIDENCE_INDEX.json'}, 'four actual collected files')
raws = {name: read(p) for name,p in pins.items()}
require(raws['TASK_RESULT.json'] == raws['TASK_TERMINAL.json'], 'original immutable and terminal task result agree')
task = json.loads(raws['TASK_RESULT.json'])
require(task['status'] == 'PASS' and not task['error'] and not task['archive_error'], 'original complete task outcome')
index = json.loads(raws['EVIDENCE_INDEX.json'])
require(not index['errors'] and index['named_file_whitelist_only'] and not index['fixture_special_nodes_opened'], 'original complete bounded archive index')
members = {}
with tarfile.open(fileobj=io.BytesIO(raws['EVIDENCE.tar']), mode='r:') as archive:
    for entry in archive.getmembers():
        name = entry.name
        require(entry.isfile() and not Path(name).is_absolute() and '..' not in Path(name).parts
                and not name.startswith('fixture_out/fixtures') and name not in members, 'regular unique archive member; no special fixture tree')
        members[name] = archive.extractfile(entry).read()
require(members['EVIDENCE_INDEX.json'] == raws['EVIDENCE_INDEX.json'], 'same original archive index')
expected = {p['path']: p for p in index['members']}
require(len(expected) == len(index['members']) and set(members) == set(expected)|{'EVIDENCE_INDEX.json'}, 'exact complete original inventory')
for name,p in expected.items():
    b = members[name]
    require(len(b) == p['bytes'] and hashlib.sha256(b).hexdigest() == p['sha256'], 'every original member byte hash: '+name)
require(hashlib.sha256(members['PORTABLE_SOURCE.py']).hexdigest() == '178a30f7ce329e8a1543b42a2bd26f69f5f3f0f7a3fdcf9417a93d0f57993cde', 'exact submitted portable source')
require(hashlib.sha256(members['PAIR_CHILD.py']).hexdigest() == 'aecfe030a945776c4bf60bb13a57bb6f97d3a33cbe941ba523a840ad494e6c35', 'exact reviewed benchmark child')
manifest = json.loads(members['BUNDLE/SOURCE_MANIFEST.json'])
require(hashlib.sha256(members['BUNDLE/SOURCE_MANIFEST.json']).hexdigest() == '989ee64712568f96c5261d20689550476c70310a4df4b5a2893d9c752bc66e73', 'frozen five-source closure')
for p in manifest['files']:
    b = members['BUNDLE/'+p['path']]
    require(len(b) == p['bytes'] and hashlib.sha256(b).hexdigest() == p['sha256'], 'original frozen source')
def obj(name):
    return json.loads(members[name])
require(obj('fixture_out/RESULT.json') == task['fixture_result'] and obj('paired_out/RESULT.json') == task['paired_result'], 'task refers to actual child outputs')
require(obj('FIXTURE_PROCESS_RESULT.json') == task['children'][0] and obj('PAIR_PROCESS_RESULT.json') == task['children'][1], 'actual distinct child process receipts')
require(task['children'][0]['pid'] != task['children'][1]['pid'] and all(c['returncode'] == 0 and c['original_child_exit_observed'] and not c['original_deadline_exceeded'] for c in task['children']), 'both original processes completed on time')
require(obj('fixture_out/FIXTURE_NODES_BEFORE.json') == obj('fixture_out/FIXTURE_NODES_AFTER.json'), 'no fixture mutation')
cases = obj('fixture_out/DIFFERENTIAL_CASES.json')
require(len(cases) == 16, 'all sixteen original differential cases')
for row in cases:
    observed = row['observations']
    require(observed['original']['outcome'] == observed['candidate']['outcome'] == row['case']['expected'], 'exact accepted/rejected result')
    require(all(v['probes']['payload_open_attempts'] == 0 for v in observed.values()), 'no special node opened by fixture')
    if row['case']['expected']['status'] == 'ACCEPT' and row['case']['entries']:
        require(observed['candidate']['probes']['entry_metadata_calls'] == len(row['case']['entries']) and observed['candidate']['probes']['entry_following_calls'] == 0, 'single nonfollowing stat per accepted file')
trace = [json.loads(line) for line in members['paired_out/SCAN_TRACE.jsonl'].splitlines()]
file_rows = [json.loads(line) for line in members['paired_out/FILE_PINS.jsonl'].splitlines()]
require(len(trace) == 15372 and len(file_rows) == 3072, 'all declared trace and payload rows')
totals = {n:{'wall_ns':0,'process_cpu_ns':0,'scans':0,'errors':0} for n in ('original','candidate')}
position = 0
checkpoints = []
source_hashes = {r['path'].split('/')[0]:r['sha256'] for r in manifest['files'] if r['path'].endswith('/runtime_measure.py')}
cloud_root = str(Path(task['task_begin']['path']).parent)
for replicate in range(3):
    subtotal = {n:{'wall_ns':0,'process_cpu_ns':0} for n in totals}
    for step in range(1,1025):
        name = f'paired_out/replicate.{replicate}/data/leaf.{step:04d}.bin'
        payload = step.to_bytes(8,'big')*4
        require(members[name] == payload, 'every actual named 32-byte generated file')
        row = file_rows[replicate*1024+step-1]
        require(row == {'replicate':replicate,'step':step,'path':cloud_root+'/'+name,'bytes':32,'sha256':hashlib.sha256(payload).hexdigest()}, 'every original payload pin')
        order = ['original','candidate'] if (replicate+step-1)%2 == 0 else ['candidate','original']
        for order_position, implementation in enumerate(order):
            start,end = trace[position:position+2];position += 2
            fixed = {'replicate':replicate,'step':step,'implementation':implementation,'order_position':order_position,'attempt':1}
            require(start['kind'] == 'SCAN_BEGIN' and end['kind'] == 'SCAN_END' and all(start[k] == end[k] == v for k,v in fixed.items()), 'exact original pair order and no missing scan')
            require(start['source_sha256'] == source_hashes[implementation] and start['expected_logical_bytes'] == end['logical_bytes'] == 32*step and end['status'] == 'RETURNED', 'actual source and return at every prefix')
            require(end['wall_ns'] == end['wall_finished_ns']-end['wall_started_ns'] >= 0 and end['process_cpu_ns'] == end['cpu_finished_ns']-end['cpu_started_ns'] >= 0, 'actual scan clock intervals')
            for metric in ('wall_ns','process_cpu_ns'):
                totals[implementation][metric] += end[metric]
                subtotal[implementation][metric] += end[metric]
            totals[implementation]['scans'] += 1
        require(trace[position] == {'kind':'PAIR_COMPLETE','replicate':replicate,'step':step,'order':order,'logical_bytes':32*step}, 'every complete pair retained');position += 1
        if step in (16,64,256,1024):
            cp = {'replicate':replicate,'step':step,'logical_bytes':32*step,'cumulative_cost_in_replicate':json.loads(json.dumps(subtotal))}
            require(trace[position] == {'kind':'CHECKPOINT',**cp}, 'original cumulative checkpoint');position += 1
            checkpoints.append(cp)
paired = task['paired_result']
require(position == len(trace) and totals == paired['totals'] and checkpoints == paired['checkpoints'] == obj('paired_out/CHECKPOINTS.json'), 'complete original trace reproduces every reported cost')
ratios = [{'replicate':c['replicate'],'original_wall_ns':c['cumulative_cost_in_replicate']['original']['wall_ns'],
           'candidate_wall_ns':c['cumulative_cost_in_replicate']['candidate']['wall_ns']} for c in checkpoints if c['step'] == 1024]
print(json.dumps({'schema':'hepta.retained-pair.original-archive-check.v1','status':'ALL_ORIGINAL_MEMBERS_AND_SCANS_VERIFIED',
                  'artifact_pins':list(pins.values()),'archive_members':len(members),'fixture_cases':16,'files':3072,
                  'paired_scans':6144,'trace_rows':len(trace),'totals':totals,'replicates':ratios,
                  'aggregate_wall_ratio':totals['original']['wall_ns']/totals['candidate']['wall_ns'],
                  'aggregate_wall_reduction_fraction':1-totals['candidate']['wall_ns']/totals['original']['wall_ns'],
                  'ratio_is_descriptive_not_an_IID_confidence_interval':True,'source_or_benchmark_reexecuted':False,
                  'originals_modified':False,'engineering_verification_wall_ns':time.monotonic_ns()-began},sort_keys=True))
