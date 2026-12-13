"""One full TRAIN64 artifact -> fixed-reference guard -> inverse roundtrip.

No source checkpoint, controller, live pointer, policy target or model fit is
modified. All owner effects occur in this invocation's new private fixture/store.
"""
from datetime import datetime,timezone
from fractions import Fraction as Q
from pathlib import Path
import gzip
import hashlib
import json
import os
import re
import resource
import signal
import shutil
import struct
import time
import traceback

from mcp_transport import Client,encoded
from owned_cleanup import cleanup_owned

HERE=Path(__file__).resolve().parent
OWNER=Path('/home/qian-qi/work/wsp-fit53-reference-owner-20261204-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
COMPILED=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')
NATIVE=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-native-20261204-v1')
TOOL='weight_policy_semantic_roundtrip'
PROFILE='hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1'
MODEL_SHA='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
CANDIDATE_SHA='325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'
REFERENCE_SHA='776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
IMPLEMENTATION='c0051b335239e7066629622f60a479b48025c2d32a44da639d9688385c6ad3f8'
PINS={}


def sha(raw):return hashlib.sha256(raw).hexdigest()


def file_digest(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024**2),b''):digest.update(block)
    return digest.hexdigest()


def read(path):
    key=str(path);assert key in PINS
    expected=PINS[key];before=Path(path).stat();assert Path(path).is_file() and not Path(path).is_symlink()
    raw=Path(path).read_bytes();after=Path(path).stat()
    assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
    assert len(raw)==expected['bytes'] and sha(raw)==expected['sha256'],key
    return raw


def pin(path):return {'path':str(path),'bytes':path.stat().st_size,'sha256':file_digest(path)}


def save(path,value):
    raw=encoded(value)
    with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return pin(path)


def network(raw):
    n=json.loads(raw)['network']
    values=[x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']
    assert len(values)==4324
    return struct.pack('<4324d',*values)


def overlay(raw):
    body=network(raw)
    header=encoded({'__metadata__':{'schema':'hepta.fit53.lossless-network-overlay.v1',
        'original_checkpoint_json':raw.decode(),'original_checkpoint_sha256':sha(raw)},
        'network.f64':{'dtype':'F64','shape':[4324],'data_offsets':[0,len(body)]}})
    header+=b' '*((-len(header))%8)
    return struct.pack('<Q',len(header))+header+body


def inventory(root):
    out={}
    for path in sorted(root.rglob('*')):
        if path.is_file():
            assert not path.is_symlink()
            out[str(path.relative_to(root))]={'bytes':path.stat().st_size,'sha256':file_digest(path)}
    return out


def main():
    start=time.monotonic();os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(600,602));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def expired(signum,frame):raise TimeoutError('fixed full-owner qualification budget')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.setitimer(signal.ITIMER_REAL,600)
    plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
    PINS.update({p['path']:p for p in plan['inputs']+plan['sources']});assert len(PINS)==len(plan['inputs'])+len(plan['sources'])
    output=HERE/'output';output.mkdir(mode=0o700,exist_ok=False)
    save(output/'OWNER_STARTED.json',{'utc':datetime.now(timezone.utc).isoformat(),'plan_sha256':sha(plan_raw)})
    transcript=[];client=None;source=None;before_owner=None
    report={'schema':'hepta.train64.safe-action-full-reference-owner.v1','status':'RUNNING',
            'started_utc':datetime.now(timezone.utc).isoformat(),'plan_sha256':sha(plan_raw),
            'owner_tool_calls':0,'worlds_requested':64,'expected_states':29215,'model_refits':0,'new_draws':0,
            'fresh64_accessed':False,'active_model_modified':False,'production_adoption':False,
            'restore_scope':'new inverse artifact; private source and live pointer unchanged','checks':[]}
    def check(name,value):
        report['checks'].append({'name':name,'passed':bool(value)})
        assert value,name
    try:
        for path in PINS:read(path)
        old_plan=json.loads(read(OWNER/'STDIO_PLAN_V1.json'))
        binary=Path(old_plan['binary_path']);source_root=OWNER/old_plan['source_directory']
        manifest_raw=read(OWNER/'SOURCE_MANIFEST_V2.json');manifest=json.loads(manifest_raw)
        check('actual_full_owner_source_inventory',inventory(source_root)==manifest)
        check('actual_owner_source_manifest',sha(manifest_raw)=='ebe8db8e4504f2381b867ef46381e92de52f88c77710d30dc79b3dfc57b590fb')
        check('actual_binary_identity',pin(binary)=={'path':str(binary),'bytes':125488912,'sha256':'fcf24060558f8bd5b4b9d299c6ad69b0971cc8990a4e712d5702d05b616f83a0'})
        build=json.loads(read(OWNER/'BUILD_V7.json'))
        check('qualified_actual_build',build['status']=='PASS' and build['source_unchanged'] and build['binary']['sha256']==old_plan['binary_sha256'] and build['preserved_binary_path']==str(binary))
        code=(source_root/'src/mcp/weight_policy.rs').read_text()
        block=code.split('const SOURCES:')[1].split('\n];')[0]
        names=re.findall(r'\(\s*"([^\"]+)",\s*include_bytes!\(',block)
        check('ordered_owner_source_domain',len(names)==24)
        digest=hashlib.sha256(b'hepta.policy-delta-guard-source.v1\0')
        for name in names:
            raw=(source_root/name).read_bytes();digest.update(len(name.encode()).to_bytes(8,'little'));digest.update(name.encode());digest.update(len(raw).to_bytes(8,'little'));digest.update(raw)
        check('ordered_implementation_identity',digest.hexdigest()==IMPLEMENTATION==old_plan['implementation_sha256'])
        b49=(source_root/'src/mcp/weight_semantic/b49.rs').read_text()
        limits={name:int(re.search(r'const\s+'+name+r':\s*usize\s*=\s*([\d_]+)\s*;',b49).group(1).replace('_','')) for name in ('MAX_WORLD_STATES','MAX_TOTAL_STATES')}
        policy=(source_root/'src/mcp/weight_semantic/policy.rs').read_text()
        check('actual_owner_64_world_admission',re.search(r'worlds\.len\(\)\s*<=\s*128',code) is not None and re.search(r'worlds\.len\(\)\s*<=\s*128',policy) is not None)
        check('actual_owner_request_and_math_budget',re.search(r'MAX_REQUEST_BYTES:\s*usize\s*=\s*3\s*\*\s*1024\s*\*\s*1024',code) is not None and 'Duration::from_secs(30)' in code)
        base=read(FEATURE/'artifacts/TRAINED_MODEL.json');candidate=read(COMPILED/'output/PROPOSAL_MODEL.json');packet=read(FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json')
        check('frozen_model_and_environment',sha(base)==MODEL_SHA and sha(candidate)==CANDIDATE_SHA and sha(packet)==REFERENCE_SHA)
        prior=json.loads(read(NATIVE/'output/RESULT.json'))
        check('completed_native_all64',prior['status']=='COMPARISON_COMPLETED' and prior['native_quality_qualified'] is True and len(prior['worlds'])==64)
        check('actual_native_state_budgets',sum(w['states'] for w in prior['worlds'])==29215<=limits['MAX_TOTAL_STATES'] and max(w['states'] for w in prior['worlds'])<=limits['MAX_WORLD_STATES'])
        worlds=[]
        for ordinal in range(64):
            raw=read(FEATURE/f'artifacts/TRAIN64_PUBLIC/train_fit53_{ordinal:04d}_PUBLIC.json')
            check('world_'+str(ordinal)+'_prior_native_identity',sha(raw)==prior['worlds'][ordinal]['public_sha256'])
            worlds.append({'public_json':raw.decode(),'expected_public_sha256':sha(raw)})
        fixture=output/'fixtures';state=output/'state';fixture.mkdir(mode=0o700);state.mkdir(mode=0o700)
        source=fixture/'trained.safetensors';source_raw=overlay(base)
        with source.open('xb') as stream:stream.write(source_raw);stream.flush();os.fsync(stream.fileno())
        source.chmod(0o600)
        report['overlay']={'bytes':len(source_raw),'sha256':sha(source_raw),'checkpoint_sha256':MODEL_SHA}
        config=output/'runtime.json';save(config,{'state_dir':str(state),'controller_workspace_roots':[str(fixture)],
             'hosts':{'disabled_fixture':{'ssh_target':'never-connect.invalid','platform':'linux','remote_state_dir':str(output/'never-launch'),
                 'allow_execute':False,'allow_pty':False,'allow_write':False,'allow_job_network':False,'allow_detached_fallback':False}},'weight_workers':{}});config.chmod(0o600)
        env={'RUST_MIN_STACK':'16777216','TOKIO_WORKER_THREADS':'2'}
        check('qualified_runtime_environment',old_plan['runtime_env']==env);os.environ.update(env)
        report['runtime_environment']=env
        params={'operation':'roundtrip','profile':PROFILE,'expected_implementation_sha256':IMPLEMENTATION,
                'environment_reference':{'packet_json':packet.decode(),'expected_packet_sha256':REFERENCE_SHA},
                'path':str(source),'expected_sha256':sha(source_raw),'checkpoint_json':base.decode(),'expected_checkpoint_sha256':MODEL_SHA,
                'candidate_checkpoint_json':candidate.decode(),'expected_candidate_checkpoint_sha256':CANDIDATE_SHA,
                'worlds':worlds,'maximum_update_l2_norm':128.,'declared_edit_cost':0.,'minimum_net_gain':0.}
        check('actual_complete_typed_request_budget',len(encoded(params))<=3*1024**2 and len(base)<=1024**2 and len(candidate)<=1024**2)
        report['request_bytes']=len(encoded(params));report['declared_state_limits']=limits
        save(output/'ROUNDTRIP_ARGUMENTS.json',params)
        client=Client(binary,config,fixture,output,1,transcript,tool_timeout_seconds=420)
        registry=client.rpc('tools/list',{})['result'];tools={t['name']:t for t in registry['tools']}
        check('actual_typed_reference_tool_present',TOOL in tools and 'environment_reference' in tools[TOOL]['inputSchema']['properties'])
        save(output/'TOOL_SCHEMA.json',tools[TOOL]);report['tool_schema_sha256']=sha(encoded(tools[TOOL]))
        before_owner=inventory(state)
        check('pre_effect_compensation_window_remaining',time.monotonic()-start<=120)
        check('pre_effect_private_store_disk_headroom',shutil.disk_usage(output).free>=64*1024**2)
        report['owner_tool_calls']=1
        result=client.call(TOOL,params)
        report['owner_receipt']=save(output/'OWNER_RECEIPT.json',result)
        report['accepted']=result['accepted']
        check('durable_owner_completion',result['current_durable_completion'] is True)
        check('owner_inverse_reported',result['restored_original_bytes'] is True)
        check('source_never_mutated',source.read_bytes()==source_raw)
        restored=Path(result['restoration']['artifact_path']);patched=Path(result['candidate']['artifact_path'])
        check('private_owner_paths',restored.resolve().is_relative_to(state.resolve()) and patched.resolve().is_relative_to(state.resolve()) and not restored.is_symlink() and not patched.is_symlink())
        check('full_inverse_artifact_bytes',restored.read_bytes()==source_raw)
        check('actual_79_word_payload',patched.read_bytes()==source_raw[:-34592]+network(candidate))
        check('no_live_adoption',result['production_eligible'] is False and result['incumbent_adoption'] is False)
        quality=result['quality'];report['quality']=quality
        check('one_complete_64_world_cohort',quality['complete_requested_cohort_evaluated'] is True and quality['worlds_requested']==quality['worlds_checked']==64 and len(quality['worlds'])==64 and quality['states_enumerated']==29215)
        for ordinal,(actual,prior_world) in enumerate(zip(quality['worlds'],prior['worlds'])):
            check('world_'+str(ordinal)+'_quality_exact_to_native',encoded(actual)==encoded(prior_world['native_quality']))
        exact_mean=[sum(Q.from_float(w['root_gross_gain'][k]) for w in quality['worlds'])/64 for k in ('lo','hi')]
        check('perworld_mean_matches_prior_aggregate',list(map(str,exact_mean))==prior['native_mean_gain'])
        owner_mean=quality['uniform_cohort_mean_gross_gain']
        check('single_cohort_outward_mean_contains_exact_aggregate',Q.from_float(owner_mean['lo'])<=exact_mean[0]<=exact_mean[1]<=Q.from_float(owner_mean['hi']))
        report['exact_mean_of_native_world_bounds']=list(map(str,exact_mean))
        report['restored_overlay_sha256']=sha(restored.read_bytes());report['candidate_artifact_sha256']=sha(patched.read_bytes())
        report['journal_id']=result['journal_id'];report['intent_sha256']=result['intent_sha256'];report['completion_sha256']=result['completion_sha256'];report['semantic_sha256']=result['semantic_sha256']
        report['reference_guard_qualified']=bool(result['accepted'] and quality['all_state_gross_noninferiority'] and owner_mean['lo']>0)
        client.close();check('owned_runtime_normal_eof',client.process.returncode==0)
        report['status']='ROUNDTRIP_COMPLETED'
    except BaseException as error:
        report.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if client is not None:report['cleanup']=cleanup_owned(client)
        try:
            for path in PINS:read(path)
            report['inputs_unchanged']=True
            if 'source_root' in locals() and 'manifest' in locals():check('full_compiled_source_unchanged_after',inventory(source_root)==manifest)
            if 'binary' in locals():check('binary_unchanged_after',pin(binary)['sha256']=='fcf24060558f8bd5b4b9d299c6ad69b0971cc8990a4e712d5702d05b616f83a0')
            if source is not None:check('fixture_source_unchanged_after',source.read_bytes()==source_raw)
        except BaseException as error:
            report.update(status='FAILED_INPUT_RECHECK',inputs_unchanged=False,input_recheck_error=repr(error),reference_guard_qualified=False)
        transcript_raw=encoded(transcript)
        with (output/'RPC_TRANSCRIPT.json.gz').open('xb') as stream:stream.write(gzip.compress(transcript_raw,mtime=0))
        report['rpc_count']=sum('request' in r for r in transcript)
        report['transcript_sha256']=sha(transcript_raw);report['compressed_transcript']=pin(output/'RPC_TRANSCRIPT.json.gz')
        if 'state' in locals():report['private_store_manifest']=save(output/'PRIVATE_STORE_MANIFEST.json',inventory(state))
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.monotonic()-start,
                      parent_cpu_seconds=time.process_time(),child_cpu_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
                      peak_parent_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        receipt=save(output/'RESULT.json',report)
        print(json.dumps({'status':report['status'],'reference_guard_qualified':report.get('reference_guard_qualified',False),'receipt':receipt,
                          'owner_tool_calls':report['owner_tool_calls'],'rpc_count':report['rpc_count'],'checks':len(report['checks']),
                          'wall_seconds':report['wall_seconds'],'error':report.get('error')}),flush=True)
        if report['status'].startswith('FAILED'):raise SystemExit(1)


if __name__=='__main__':main()
