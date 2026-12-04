"""Fixed 2x2 and all-coordinate native ablations; no fitting or selection."""
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time
import traceback


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def words(model):
    n=model['network']
    values=[x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']
    assert len(values)==4324
    return values


def set_word(model,index,value):
    assert 4128<=index<4324
    if index<4320:
        row,col=divmod(index-4128,48)
        model['network']['w2'][row][col]=value
    else:
        model['network']['b2'][index-4320]=value


def main():
    root=Path(sys.argv[1])
    raw_plan=(root/'PLAN.json').read_bytes()
    assert sha(raw_plan)==sys.argv[2]
    plan=json.loads(raw_plan)
    for name,digest in plan['sources'].items():assert sha((root/name).read_bytes())==digest
    os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    output=root/'output'
    output.mkdir(mode=0o700)
    start=time.monotonic()
    cpu_start=resource.getrusage(resource.RUSAGE_CHILDREN)
    report={'schema':'hepta.fit53-native-factorial-and-coordinate-ablation.v1','status':'running',
            'plan_sha256':sha(raw_plan),'new_fits':0,'artifact_mutations':0,'new_candidate_selection':False,
            'historically_disclosed_domain':True,'variants':[]}
    inputs={}
    try:
        for name,pin in plan['inputs'].items():
            p=Path(pin['path']);a=p.stat();raw=p.read_bytes();b=p.stat()
            assert (a.st_ino,a.st_mtime_ns,a.st_size)==(b.st_ino,b.st_mtime_ns,b.st_size)
            assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256']
            inputs[name]=raw
        original=json.loads(inputs['original'])
        belief=json.loads(inputs['belief'])
        combined=json.loads(inputs['combined'])
        old,mid,new=[words(x) for x in (original,belief,combined)]
        changed=[i for i,(a,b) in enumerate(zip(old,new)) if struct.pack('<d',a)!=struct.pack('<d',b)]
        b_changed=[i for i,(a,b) in enumerate(zip(old,mid)) if struct.pack('<d',a)!=struct.pack('<d',b)]
        assert changed==plan['changed_indices'] and len(changed)==58 and len(b_changed)==12
        q_only=copy.deepcopy(combined)
        for i in b_changed:set_word(q_only,i,old[i])
        variants=[('original',inputs['original'],[]),('belief_only',inputs['belief'],[]),
                  ('q_only',encoded(q_only),b_changed),('combined',inputs['combined'],[])]
        for i in changed:
            candidate=copy.deepcopy(combined)
            set_word(candidate,i,old[i])
            variants.append((f'leave_out_{i}',encoded(candidate),[i]))
        assert len(variants)==plan['native_reader_calls']==62
        targets=json.loads(inputs['targets'])
        worlds=[{'public_json':inputs['public_'+wid].decode(),
                 'expected_public_sha256':sha(inputs['public_'+wid])} for wid in ('0000','0032')]
        for label,candidate,restored_indices in variants:
            m=json.loads(candidate)
            frozen=copy.deepcopy(m)
            frozen['network']=original['network']
            assert frozen==original
            raw=encoded({'original_json':inputs['original'].decode(),'expected_original_sha256':sha(inputs['original']),
                         'candidate_json':candidate.decode(),'expected_candidate_sha256':sha(candidate),'worlds':worlds})
            before=time.monotonic()
            run=subprocess.run([plan['inputs']['reader']['path']],input=raw,capture_output=True,timeout=45)
            elapsed=time.monotonic()-before
            (output/(label+'.response.json.gz')).write_bytes(gzip.compress(run.stdout,mtime=0))
            (output/(label+'.stderr')).write_bytes(run.stderr)
            assert run.returncode==0 and len(run.stdout)<=8*1024*1024,label
            result=json.loads(run.stdout)
            assert result['source_identity']==plan['reader_source_identity']
            assert result['original_sha256']==sha(inputs['original']) and result['candidate_sha256']==sha(candidate)
            assert len(result['worlds'])==len(targets)==2
            mismatches=0
            actions=[]
            per_world=[]
            for wi,(world,target) in enumerate(zip(result['worlds'],targets)):
                assert world['public_sha256']==target['public_sha256']
                assert len(world['rows'])==len(target['rows'])==(442 if wi==0 else 350)
                action_rows=[]
                for row,(index,state_sha,expected_action) in zip(world['rows'],target['rows']):
                    assert row['native_state_index']==index and row['state_sha256']==state_sha
                    mismatches+=row['candidate_action']!=expected_action
                    action_rows.append(row['candidate_action'])
                actions.append(action_rows)
                one=world['quality']
                assert one['states_enumerated']==len(world['rows']) and one['complete_requested_cohort_evaluated']
                assert len(one['worlds'])==1
                per_world.append(one)
            quality=result['cohort_quality']
            mean_lo=sum(F.from_float(x['worlds'][0]['root_gross_gain']['lo']) for x in per_world)/2
            mean_hi=sum(F.from_float(x['worlds'][0]['root_gross_gain']['hi']) for x in per_world)/2
            diagnostic_mean={'lo':str(mean_lo),'hi':str(mean_hi),'display':[float(mean_lo),float(mean_hi)]}
            record={'name':label,'restore_original_word_indices':restored_indices,
                    'candidate_sha256':sha(candidate),'candidate_bytes':len(candidate),'request_sha256':sha(raw),
                    'response_sha256':sha(run.stdout),'response_bytes':len(run.stdout),
                    'actions_sha256':sha(encoded(actions)),'mismatches_to_combined_target':mismatches,
                    'cohort_quality':quality,'per_world_quality':per_world,
                    'diagnostic_mean_root_gain':diagnostic_mean,
                    'full_returned_row_count':sum(len(x) for x in actions),
                    'elapsed_seconds':elapsed,'native_wall_seconds':result['wall_seconds']}
            report['variants'].append(record)
            with (output/'PREFIX.jsonl').open('ab') as f:f.write(encoded(record)+b'\n');f.flush();os.fsync(f.fileno())
            print(json.dumps({'name':label,'target_mismatches':mismatches,'accepted':quality['accepted'],
                              'diagnostic_mean_gain':diagnostic_mean['display']}),flush=True)
        anchors={v['name']:v for v in report['variants'][:4]}
        assert anchors['original']['diagnostic_mean_root_gain']['lo']=='0'
        assert anchors['original']['diagnostic_mean_root_gain']['hi']=='0'
        assert anchors['combined']['mismatches_to_combined_target']==0
        for name,pin in plan['inputs'].items():assert Path(pin['path']).read_bytes()==inputs[name]
        report['inputs_unchanged']=True
        report['native_reader_calls']=len(report['variants'])
        report['returned_state_rows']=792*len(report['variants'])
        report['status']='completed'
    except BaseException as error:
        report.update({'status':'failed','error':repr(error),'traceback':traceback.format_exc()})
    finally:
        report['wall_seconds']=time.monotonic()-start
        end=resource.getrusage(resource.RUSAGE_CHILDREN)
        report['child_cpu_seconds']=end.ru_utime+end.ru_stime-cpu_start.ru_utime-cpu_start.ru_stime
        raw=encoded(report)
        (output/'RESULT.json').write_bytes(raw)
        print(json.dumps({'status':report['status'],'variants':len(report['variants']),
                          'result_sha256':sha(raw),'wall_seconds':report['wall_seconds'],
                          'error':report.get('error')}),flush=True)
    if report['status']!='completed':raise SystemExit(2)


if __name__=='__main__':
    main()
