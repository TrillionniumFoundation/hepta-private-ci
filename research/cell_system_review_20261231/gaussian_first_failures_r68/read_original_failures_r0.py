"""Read original R66 failure artifacts without importing or executing their code."""
import hashlib
import json
import resource
import signal
import time
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path('/tmp/hepta-a77714-r33')
INPUT = Path('/tmp/hepta-a77714-r32')
CHECKS = 0

def need(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(message)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def git(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def strict(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'duplicate JSON key')
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs)

def read_zip(path, size, sha, count):
    need(pin(path.read_bytes()) == {'bytes':size,'sha256':sha}, 'original whole artifact identity')
    z = zipfile.ZipFile(path)
    need(len(z.namelist()) == len(set(z.namelist())) == count, 'unique complete member count')
    members = {}
    for info in z.infolist():
        n = PurePosixPath(info.filename)
        need(not n.is_absolute() and '..' not in n.parts and '\\' not in str(n), 'canonical member')
        need(not info.is_dir(), 'file member')
        b = z.read(info)
        need(len(b) == info.file_size, 'full member and ZipFile CRC')
        members[str(n)] = pin(b)
    return z, members

def validate_rows(rows):
    result = {}
    for row in rows:
        b = row['content'].encode()
        need(row['path'] not in result, 'unique full source row')
        need(pin(b) == {k:row[k] for k in ('bytes','sha256')} and git(b)==row['git_blob'], 'full source identity')
        result[row['path']] = row
    return result

def save(name, value):
    raw = (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with (ROOT/name).open('xb') as f:
        f.write(raw)
    return pin(raw)

def native():
    before=CHECKS
    digest='0a04c4e99a698e9a0f7eee2724f99a78811fc0a816a439d7d438229d3e6fa817'
    z,members=read_zip(INPUT/'native78_original/Hepta_Gaussian_Prior_Native78_R3_Original.zip',31660167,digest,830)
    p='hepta-gaussian-prior-native-r3-53306869636-1-artifact/'
    manifest=strict(z.read(p+'ARTIFACT_MANIFEST.json'))
    a=manifest['actions']
    need(a['sha']=='1123f069fb3cdad4713ba4300fa17ca32bd7518b' and a['run_id']=='53306869636' and a['run_attempt']=='1','original native identity')
    need(len(manifest['files'])==827,'complete declared manifest')
    for n,wanted in manifest['files'].items():
        need(members[p+n]==wanted,'declared full artifact member')
    control_raw=z.read(p+'published_capsule/CONTROL_MANIFEST_R1.json')
    need(pin(control_raw)=={'bytes':7548,'sha256':'d0cc3b5d476de6a682d431bb6940feb52e12339af28e9ff8975de7e285dce911'},'R66 original control manifest')
    control=strict(control_raw)
    need(len(control['files'])==50,'fifty payloads plus manifest')
    for n,wanted in control['files'].items():
        a=z.read(p+'published_capsule/'+n)
        need(a==z.read(p+'frozen/'+n) and pin(a)==wanted,'published/executed control complete bytes')
    need(z.read(p+'frozen/CONTROL_MANIFEST_R1.json')==control_raw,'original frozen manifest')
    failure=strict(z.read(p+'stages/compile/FAILURE.json'))
    need(failure['message']=='only explicit borrowed export' and failure['type']=='ValueError','first actual failure')
    calls=strict(z.read(p+'stages/compile/partial_raw/COMPILER_CALLS.json'))
    need(calls['assemble_program_entered']==calls['assemble_program_return_event']==1,'single actual assembler')
    need(calls['verify_program_entered']==calls['verify_program_return_event']==1,'single actual verifier')
    need(all(v==0 for k,v in calls.items() if not k.startswith(('assemble_program_','verify_program_'))),'no machine compiler, emitter, VM, loader')
    need(strict(z.read(p+'stages/compile/partial_raw/LINK_COMMANDS.private.json'))==[],'no link')
    need(not any(n.startswith(p+'stages/native/') for n in members),'native stage not entered')
    c=strict(z.read(p+'services/compile/ORIGINAL_CONTROL.private.json'))
    need(c['main_pidfd_exited'] and c['cgroup_observed_empty'] and c['systemd_scope_closed'] and c['stop_returncode']==0,'original failed service closed')
    need(c['stop_terminal_class']=='retained_failure' and c['failed_terminal_cleanup_identity']['ExecMainStatus']=='1','retained failure never success')
    custody=strict(z.read(p+'ARTIFACT_CUSTODY.json'))
    need(custody['new_native_calls']==0 and custody['in_job_closure_observed'] is False,'original qualification false')
    need(set(custody['retained_failure_paths'])=={'stages/compile/FAILURE.json','CONTROLLER_FAILURE.json'},'two failure layers retained')
    result={'schema':'hepta.prior-native78.original-failure-review.r0','status':'original-failure-verified',
        'run_id':53306869636,'job_id':165085002050,'attempt':1,'artifact_id':18470455336,
        'artifact':{'bytes':31660167,'sha256':digest},'full_original_members_read':830,
        'declared_artifact_members':827,'published_and_executed_control_paths':51,
        'first_error':failure['message'],'stage_wall_seconds':failure['wall_seconds'],'compiler_calls':calls,
        'link_commands':0,'native_calls':0,'original_service_closed_and_empty':True,
        'original_collector_qualification_accepted':False,'new_candidate_executions':0,'checks':CHECKS-before}
    z.close()
    return result

def migration():
    before=CHECKS
    digest='b36f3f10fcec2391dcb787b4bb5274a875de1f7720782d82bd0fd7ad73bd6d8a'
    z,members=read_zip(INPUT/'migration48_original/Hepta_Gaussian_Migration48_R0_Original.zip',18261577,digest,76)
    p='gaussian-migration-featureless48-53306869735-1/evidence/'
    plan=strict(z.read(p+'PROTOCOL.json'))
    need(plan['qualification_key']=='a77714-gaussian-migration-featureless48-github-r0','original migration key')
    raw=z.read(p+'INPUT_SOURCE_CAPSULE.json')
    need(pin(raw)['sha256']==plan['source_capsule_sha256']=='d04d64bb340b2411b9faf3a8e300024f3d69c1f367a7eebd8f68ece2e06ec22b','original source input')
    capsule=strict(raw)
    inputs=validate_rows(capsule['files'])
    parents=validate_rows(capsule['before_files'])
    need(len(inputs)==48 and len(parents)==26,'full48 and26 parents')
    expected={x['path']:x for x in strict(z.read(p+'SOURCE_EXPECTED.json'))}
    need(len(expected)==58654,'complete saved inventory')
    immutable=set(plan['immutable_context_paths'])
    mutable=set(plan['source_mutations']['allowed'])
    need(len(immutable)==11 and len(mutable)==37 and immutable.isdisjoint(mutable),'original mutation scope')
    before_rows=inputs
    phase_counts={}
    for phase in ['fmt_initial','scoped_fix']:
        raw=z.read(p+'gate/'+phase+'.source-capsule.json')
        meta=strict(z.read(p+'gate/'+phase+'.mutation.json'))
        need(pin(raw)=={'bytes':meta['capsule_bytes'],'sha256':meta['capsule_sha256']},'original phase capsule')
        patch=z.read(p+'gate/'+phase+'.source.patch')
        need(pin(patch)=={'bytes':meta['patch_bytes'],'sha256':meta['patch_sha256']},'original phase diff')
        cap=strict(raw)
        need(cap['original_twenty_six_before_files']==capsule['before_files'],'original parents unchanged')
        rows=validate_rows(cap['files'])
        need(set(rows)==set(inputs),'full48 after each phase')
        after={x['path']:x for x in strict(z.read(p+'gate/'+phase+'.complete-source.json'))}
        need(set(after)==set(expected),'complete namespace')
        for n,v in after.items():
            if n not in mutable:
                need(v==expected[n],'every unlisted/context identity retained')
        for n,row in rows.items():
            need(all(row[k]==after[n][k] for k in ('bytes','sha256','git_blob','mode')),'captured source equals inventory')
        changed={n for n in rows if rows[n]['content']!=before_rows[n]['content']}
        need(changed=={x['path'] for x in meta['changed_paths']},'exact mutation path set')
        need(all(rows[n]['content']==inputs[n]['content'] for n in immutable),'eleven complete immutable bodies')
        phase_counts[phase]=len(changed)
        before_rows,expected=rows,after
    calls=strict(z.read(p+'gate/CALLS.json'))
    need([x['label'] for x in calls]==['rustc_version','cargo_version','just_version','nextest_version','fmt_initial','metadata','scoped_fix'],'seven exact commands')
    need([x['returncode'] for x in calls]==[0,0,0,0,0,0,101],'original command exits')
    for x in calls:
        need(x['held_original_leader'] and x['reaped'] and x['complete_original_group_closed'],'original child/group closed')
        for side in ('stdout','stderr'):
            need(pin(z.read(p+'gate/'+x['label']+'.'+side))==x[side],'full original command stream')
    err=z.read(p+'gate/scoped_fix.stderr').decode()
    need('error[E0432]' in err and 'GaussianPredecessorObservationV2' in err,'original test import failure')
    patch=z.read(p+'gate/scoped_fix.source.patch').decode()
    need('-pub(crate) use view::GaussianPredecessorObservationV2;' in patch,'observed reexport removal')
    failure=strict(z.read(p+'gate/FAILURE.json'))
    need(failure['tests_observed_before_failure']==[] and failure['new_HIA_calls']==0 and failure['complete_test_archive_available'] is False,'no test or HIA qualification')
    outer=strict(z.read(p+'OUTER_RESULT.json'))
    need(outer['returncode']==1 and outer['accepted'] is False and outer['cgroup_closed'] and outer['cgroup_observed_empty'],'original outer failure/closure')
    result={'schema':'hepta.migration48.original-failure-review.r0','status':'original-failure-verified',
        'run_id':53306869735,'job_id':165085002842,'attempt':1,'artifact_id':18471100916,
        'artifact':{'bytes':18261577,'sha256':digest},'full_original_members_read':76,
        'full_source_bodies_per_phase':48,'source_inventory_rows_per_phase':58654,'original_parent_bodies':26,
        'unchanged_context_bodies':11,'actual_changed_paths':phase_counts,
        'actual_command_exits':[{'label':x['label'],'returncode':x['returncode']} for x in calls],
        'first_error':'Clippy lib fix removed test-only reexport; lib test E0432','tests_executed':0,
        'HIA_calls':0,'original_service_closed_and_empty':True,'partial_post_fix_source_complete':True,
        'stage_wall_seconds':failure['elapsed_seconds'],'outer_wall_seconds':outer['elapsed_before_publication_seconds'],
        'new_candidate_executions':0,'checks':CHECKS-before}
    z.close()
    return result

if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_CPU,(45,50))
    resource.setrlimit(resource.RLIMIT_AS,(1536<<20,1536<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20))
    signal.alarm(60)
    started=time.monotonic()
    a=native()
    b=migration()
    outputs={'NATIVE78_ORIGINAL_FAILURE_REVIEW_R0.json':save('NATIVE78_ORIGINAL_FAILURE_REVIEW_R0.json',a),
             'MIGRATION48_ORIGINAL_FAILURE_REVIEW_R0.json':save('MIGRATION48_ORIGINAL_FAILURE_REVIEW_R0.json',b)}
    print(json.dumps({'status':'original-saved-failures-verified','checks':CHECKS,
        'elapsed_seconds':time.monotonic()-started,'outputs':outputs,'new_candidate_execution':0}))
