"""Seal a path-index repair, reusing two completed requests without refitting."""
from pathlib import Path
from datetime import datetime, timezone
import ast
import base64
import difflib
import gzip
import hashlib
import io
import json
import tarfile

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'head_ablation'
REMOTE='/home/qian-qi/.local/state/wsp-safe-q-head-ablation-20261204-v2'
OLD_REMOTE='/home/qian-qi/.local/state/wsp-safe-q-head-ablation-20261204-v1'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def save(name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with (HERE/name).open('xb')as f:f.write(raw)
    return raw


def main():
    old_raw=(OLD/'ablation_once.py').read_bytes();assert sha(old_raw)=='98f2f9c4683fded054cb75904fd296bdce02587fd770b6d9980f3a4674d59226'
    source=old_raw.decode()
    def replace(a,b):
        nonlocal source
        assert source.count(a)==1,a
        source=source.replace(a,b)
    replace('"""Six frozen head masks of the existing safe Q edit; no optimization."""',
            '"""Six fixed masks: repair cached pair indexing; reuse two native results."""')
    replace("'schema':'hepta.safe-q.six-head-native-comparison.v1'", "'schema':'hepta.safe-q.six-head-native-comparison.v2'")
    replace("'native_calls':0,'new_optimizer_calls':0", "'native_calls':0,'reused_native_calls':0,'evaluations_reconstructed':0,'new_optimizer_calls':0")
    replace('evidence_bytes=0', "evidence_bytes=plan['reused_evidence_bytes']\n        full_summary=json.loads(read(FULL_NATIVE/'output/RESULT.json'))\n        full_calls={tuple(c['ordinals']):c for c in full_summary['calls']}\n        assert set(full_calls)=={(i,i+1)for i in range(0,64,2)}")
    replace("full_response=json.loads(read(FULL_NATIVE/f'output/{first:02d}.response.json'))", "full_call=full_calls[(first,first+1)]\n                assert PINS[full_call['response']['path']]==full_call['response']\n                full_response=json.loads(read(Path(full_call['response']['path'])))")
    start=source.index("                with req.open('xb') as f:f.write(request_raw)")
    end=source.index('                response=json.loads(response_raw)',start)
    old_block=source[start:end]
    reuse='''                reuse=next((x for x in plan['reused_calls']if x['method']==method and x['call']['ordinals']==[first,first+1]),None)
                if reuse is not None:
                    call=dict(reuse['call'])
                    assert call['exit_code']==0 and call['child_reaped'] is True
                    old_request=gzip.decompress(read(Path(call['request']['compressed']['path'])))
                    response_raw=gzip.decompress(read(Path(call['response']['compressed']['path'])))
                    assert len(old_request)==call['request']['raw_bytes'] and sha(old_request)==call['request']['raw_sha256']
                    assert request_raw==old_request
                    assert len(response_raw)==call['response']['raw_bytes'] and sha(response_raw)==call['response']['raw_sha256']
                    assert len(response_raw)<=8*1024**2
                    read(Path(call['stderr']['path']))
                    call['reused_from_primary_failure']=True
                    call['reconstructed_request_byte_identical']=True
                    calls.append(call);result['reused_native_calls']+=1
                else:
'''
    source=source[:start]+reuse+''.join('    '+line if line.strip() else line for line in old_block.splitlines(True))+"                result['evaluations_reconstructed']+=1\n"+source[end:]
    replace("assert result['native_calls']==192;result['status']='COMPLETE_ALL_SIX_FIXED_ABLATIONS'", "assert result['native_calls']==190 and result['reused_native_calls']==2 and result['evaluations_reconstructed']==192\n        result['status']='COMPLETE_ALL_SIX_FIXED_ABLATIONS_2_REUSED_190_NEW'")
    replace("result['retained_evidence_bytes_before_final_result']=sum(p.stat().st_size for p in out.rglob('*')if p.is_file())", "result['retained_evidence_bytes_before_final_result']=sum(p.stat().st_size for p in out.rglob('*')if p.is_file())+plan['reused_evidence_bytes']")
    replace("if sys.argv[1:]==['--prepare']:prepare()\n    else:assert not sys.argv[1:];run()", "assert not sys.argv[1:]\n    run()")
    ast.parse(source)
    for name,data in [('ablation_once.py',source.encode()),('independent_graph.py',(OLD/'independent_graph.py').read_bytes()),
                      ('SOURCE_REPAIR.patch',''.join(difflib.unified_diff(old_raw.decode().splitlines(True),source.splitlines(True),fromfile='preserved_primary_v1',tofile='index_successor_v2')).encode())]:
        with(HERE/name).open('xb')as f:f.write(data)
    plan_raw=(OLD/'PLAN.json').read_bytes();assert sha(plan_raw)=='90e9015e3e8d1bc6d506c4f390a843ea2b6c99dc084210d3ab8fddc32a8448ae'
    primary=json.loads(plan_raw)
    failed_raw=(OLD/'RESULT.json').read_bytes();assert sha(failed_raw)=='76dc7a230d4e37932ccb1fb5fb159fc264be4acb33056f611c2101822cafe43b'
    failed=json.loads(failed_raw);assert failed['status']=='FAIL' and failed['native_calls']==2 and failed['inputs_unchanged']
    assert "full_world['public_sha256']" in failed['traceback']
    completed=failed['methods']['wait_only']['calls'];assert [x['ordinals']for x in completed]==[[0,1],[2,3]]
    inputs={x['path']:x for x in primary['inputs']+primary['sources']}
    inputs[OLD_REMOTE+'/PLAN.json']={'path':OLD_REMOTE+'/PLAN.json','bytes':len(plan_raw),'sha256':sha(plan_raw)}
    inputs[OLD_REMOTE+'/output/RESULT.json']={'path':OLD_REMOTE+'/output/RESULT.json','bytes':len(failed_raw),'sha256':sha(failed_raw)}
    retained={}
    for c in completed:
        assert c['exit_code']==0 and c['child_reaped'] is True
        for e in [c['request']['compressed'],c['response']['compressed'],c['stderr']]:inputs[e['path']]=e;retained[e['path']]=e
    source_names=['ablation_once.py','independent_graph.py','SOURCE_REPAIR.patch','PLAN.md','prepare_successor.py']
    sources=[]
    for name in source_names:
        b=(HERE/name).read_bytes();sources.append({'path':REMOTE+'/'+name,'bytes':len(b),'sha256':sha(b)})
    plan={k:v for k,v in primary.items()if k not in ('inputs','sources','schema','status','frozen_utc','native_calls')}
    plan.update(schema='hepta.safe-q.six-head-successor-plan.v2',status='SEALED_BEFORE_REMAINING_NATIVE_CALLS',
                frozen_utc=datetime.now(timezone.utc).isoformat(),remote=REMOTE,
                inputs=list(inputs.values()),sources=sources,primary_plan_sha256=sha(plan_raw),primary_failure_sha256=sha(failed_raw),
                native_calls=190,total_unique_native_evaluations=192,reused_calls=[{'method':'wait_only','call':c}for c in completed],
                reused_evidence_bytes=sum(e['bytes']for e in retained.values()),candidate_parameters_changed_from_primary=False,
                quality_gate_changed_from_primary=False,full_comparator_lookup='frozen RESULT calls ordinal tuple -> pinned response path')
    p=save('PLAN.json',plan);files=source_names+['PLAN.json'];buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w')as arc:
        for name in files:
            b=(HERE/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(b);info.mode=0o600;info.mtime=0
            arc.addfile(info,io.BytesIO(b))
    tar=gzip.compress(buffer.getvalue(),mtime=0)
    with(HERE/'source.tar.gz').open('xb')as f:f.write(tar)
    stage={'remote':REMOTE,'files':files,'bytes':len(tar),'sha256':sha(tar),'plan_sha256':sha(p),'base64':base64.b64encode(tar).decode()}
    save('STAGE.json',stage);print(json.dumps({k:v for k,v in stage.items()if k!='base64'}))


if __name__=='__main__':main()
