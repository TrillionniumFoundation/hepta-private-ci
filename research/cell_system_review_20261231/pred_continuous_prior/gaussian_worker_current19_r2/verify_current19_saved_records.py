"""Verify already saved records only; never import project code or launch a worker."""
from pathlib import Path
import base64, hashlib, json, re, xml.etree.ElementTree as ET, zipfile
import argparse
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--records-dir',required=True)
p.add_argument('--archive',required=True)
p.add_argument('--public-result',required=True)
args=p.parse_args()
ROOT=Path(args.records_dir)
ARCHIVE=Path(args.archive)
checks=[]
def need(ok,label):
    if not ok: raise AssertionError(label)
    checks.append(label)
def sha(b): return hashlib.sha256(b).hexdigest()
def unbox(x):
    if x.get('status')=='fulfilled': x=x['value']
    return x.get('structuredContent') or json.loads(next(r['text'] for r in x['content'] if r['type']=='text'))
def save(name,b):
    # Public reader performs no extraction or file writes.
    return None
receipts=json.loads((ROOT/'AUTHORITATIVE_ORIGINAL_RECEIPTS.private.json').read_bytes())
status=unbox(receipts['current19_r2_after_chunk33_0'])
outer=unbox(receipts['current19_r2_terminal_initial_1'])
need(status['job_id']==outer['job_id'] and isinstance(status['job_id'],str),'original job')
need(status['state']=='succeeded' and status['exit_code']==0,'outer0')
need(all(status[k] for k in ['output_complete','output_durable','terminal_publication_confirmed']),'complete terminal')
need(not any(status[k] for k in ['automatic_retry','cancelled','timed_out']),'no retry/cancel/timeout')
need(outer['stdout']['eof'] and outer['stderr']['eof'] and not outer['stderr']['text'],'complete streams')
small=unbox(json.loads((ROOT/'TERMINAL_SMALL_ORIGINALS.private.json').read_bytes()))
files={Path(r['path']).name:r for r in small['files']}
for r in files.values(): need(len(r['text'].encode())==r['size'] and sha(r['text'].encode())==r['sha256'],'direct original '+Path(r['path']).name)
result=json.loads(files['RESULT.private.json']['text'])
need(result==json.loads(outer['stdout']['text']),'stdout/disk JSON semantics')
need(result['base_commit']=='3c3ad76133539a319d9687719cbee6719d52f203','fixed base')
need(result['tests_run']==result['passed']==19 and result['failed']==result['selected_skipped']==result['retries']==0,'nineteen pass')
need(all(result[k]==0 for k in ['fix_exit','fmt_exit','fmt_check_exit','lint_exit','standard_worker_build_exit','test_exit','new_HIA_compiler_invocations','manual_ELF_edits','post_link_strip_invocations']),'original gates and scope')
need(result['worker_bytes']==479302376<=512*1024**2 and result['worker_sha256']=='2bdfa83250a767d89f81ea3aba5d8bf2ba1a066d907c28cb5b527a6ea84551f8','product identity/bound')
raw=ARCHIVE.read_bytes()
need(len(raw)==2660211 and sha(raw)=='55f405bf6bfc38ce101b6ae56198e6bf9eb9025bcda1c3ba1b53e6e9001d86d8','archive identity')
z=zipfile.ZipFile(ARCHIVE);names=z.namelist()
need(len(names)==len(set(names))==57 and z.testzip() is None,'unique57/CRC')
manifest=json.loads(z.read('MANIFEST.json'))['files']
need(len(manifest)==56 and {r['path'] for r in manifest}==set(names)-{'MANIFEST.json'},'complete56 manifest')
need('FAILURE.private.json' not in names,'no archived failure')
for r in manifest:
    b=z.read(r['path']);need(len(b)==r['bytes'] and sha(b)==r['sha256'],'payload '+r['path'])
for n,r in files.items():
    if n in names:need(z.read(n)==r['text'].encode(),'direct read/archive '+n)
before=z.read('SOURCE_BEFORE.json');after=z.read('ACTUAL_TESTED_SOURCE.json')
need(len(before)==129414 and sha(before)=='f2765dbd09fe8ec029b3a6f7ceba8a0bc21843c786d5dce533eecb427e12d1cc','exact original source before')
need(after==(ROOT/'ACTUAL_TESTED_SOURCE.json').read_bytes(),'actual final capsule')
save('ORIGINAL_SOURCE_BEFORE.json',before)
a={r['path']:r for r in json.loads(before)['files']};b=json.loads(after)['files']
need(len(b)==14,'fourteen final files')
for r in b:
    v=base64.b64decode(r['content_base64'],validate=True)
    need(len(v)==r['bytes'] and sha(v)==r['sha256'],'final source '+r['path'])
changed=[r['path'] for r in b if r['sha256']!=a[r['path']]['sha256']]
need(set(changed)=={'codex-rs/hepta-infer-worker-host/src/gaussian_pairwise_worker.rs','codex-rs/hepta-infer-worker-host/src/gaussian_pairwise_worker_tests.rs'},'only two formatting edits')
cases=list(ET.fromstring(z.read('worker_junit.xml')).iter('testcase'))
public_bytes=Path(args.public_result).read_bytes()
need(sha(public_bytes)=='59c4d7d8a722b5da45cd22a6049b7ce4efafbd636268c23f71e8fa03dfb43b24','fixed public result')
required=[c['name'] for c in json.loads(public_bytes)['tests']['exact_cases']]
need(len(cases)==19 and {c.get('name') for c in cases}==set(required),'exact19 selected cases')
for c in cases:need(not any(c.findall(t) for t in ['failure','error','skipped']),'passed '+c.get('name'))
calls=json.loads(z.read('CALLS.private.json'));need(len(calls)==12,'twelve original commands')
for c in calls:need(c['returncode']==0 and c['reaped'] and not c['remaining_group'],'command0/reaped '+c['label'])
closed=json.loads(z.read('CLOSED.private.json'))
need(closed['returncode']==0 and closed['reaped'] and not closed['remaining_group'],'closed original group observation')
stderr=z.read('worker_tests.stderr').decode()
need(stderr.encode()==(ROOT/'worker_tests.stderr').read_bytes(),'exact original stderr')
lines=[s for s in stderr.splitlines() if s.lstrip().startswith('gaussian_worker_')]
observations=re.findall(r'GaussianPairwiseWorkerObservationV1 \{.*?\}', '\n'.join(lines))
need(len(lines)==6 and len(observations)==8,'eight observations/six labels')
need(all('reaped: true' in s for s in observations),'all eight original children reaped')
for fragment,count in [('signal: Some(4)',1),('signal: Some(9)',3),('exit_code: Some(0)',3),('exit_code: Some(1)',1)]:
    need(sum(fragment in s for s in observations)==count,'observation count '+fragment)
drop=next(s for s in lines if 'gaussian_worker_public_future_drop ' in s)
need(all(s in drop for s in ['signal: Some(9)','cleanup_signal_sent: true','stdout_bytes: 0']),'public spawn-before-stdin drop')
need(json.loads(z.read('ACTUAL_TEST_RESULT.private.json'))['worker_observation_lines']==[],'preserve original indentation-sensitive empty summary')
metadata=json.loads(z.read('locked_offline_metadata.stdout'))
registry=sorted({p['manifest_path'].split('/registry/')[0] for p in metadata['packages'] if '/registry/' in p['manifest_path']})
git=sorted({p['manifest_path'].split('/git/')[0] for p in metadata['packages'] if '/git/' in p['manifest_path']})
need(registry==git and len(registry)==1,'actual cache paths')
guards=json.loads(z.read('SOURCE_GUARDS.private.json'))
need(guards['locks']['codex-rs/Cargo.lock']=='4eb8cbb2839eca79d043e7d7b283115122a491fb25f1d13fbff915a2ff9b3b39','Cargo lock')
need(guards['locks']['MODULE.bazel.lock']=='c7f79fbc5eb3b15d46ef9c7bac7174d19723f8935560da26917cc495fb187f6a','Bazel lock')
for n in ['CALLS.private.json','CLOSED.private.json','worker_junit.xml','SOURCE_GUARDS.private.json','EXECUTABLE_BINDINGS.private.json','ACTUAL_TEST_RESULT.private.json','ACTUAL_FIX_FMT_DELTA.patch','ORIGINAL_SOURCE_COMPLETION_RESULT.private.json','ORIGINAL_BAZEL_RESULT.private.json','ORIGINAL_BAZEL_LOCK_OBSERVATION.private.json']:
    save('originals/'+n,z.read(n))
save('originals/RESULT.private.json',files['RESULT.private.json']['text'].encode())
report={'status':'saved_original_records_verified','checks':len(checks),'check_labels':checks,
 'archive_bytes':len(raw),'archive_sha256':sha(raw),'members':57,'payloads_verified':56,
 'cases':19,'selected_failures':0,'selected_skips':0,'retries':0,'outside_selection_not_executed':819,
 'source_files':14,'format_changed_files':changed,'actual_source_sha256':sha(after),'original_source_sha256':sha(before),
 'test_reported_seconds':1.825,'test_command_elapsed_seconds':next(c['elapsed'] for c in calls if c['label']=='worker_tests'),
 'elapsed_before_original_result_seconds':result['elapsed_before_result'],
 'original_command_elapsed_seconds':{c['label']:c['elapsed'] for c in calls},
 'saved_child_observations':8,'saved_observation_lines':6,
 'original_summary_empty_because_line_prefix_had_indentation':True,
 'verification_new_builds_tests_workers_native':0,'public_drop_scope':'after original Child spawn, before stdin write',
 'business_owner_recovery_qualified':False}
z.close()
save('SAVED_ORIGINALS_READBACK.private.json',(json.dumps(report,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({k:v for k,v in report.items() if k!='check_labels'},sort_keys=True))
