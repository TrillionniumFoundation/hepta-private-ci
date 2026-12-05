"""Seal retained T identities and audit source without reading marginal values."""
from datetime import datetime, timezone
from pathlib import Path
import base64
import gzip
import hashlib
import io
import json
import tarfile

HERE=Path(__file__).resolve().parent
REMOTE=Path('/home/qian-qi/.local/state/wsp-terminal61-l1-bound-20261205-v1')
COMPILER=Path('/home/qian-qi/.local/state/wsp-terminal-preserving-compiler-20261205-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
LOCAL=Path('/tmp/neuron_audit_terminal_preserving_20261205_v1')


def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(raw):return {'bytes':len(raw),'sha256':sha(raw)}


def main():
    raw=(LOCAL/'PLAN.json').read_bytes()
    assert sha(raw)=='bd3c57c33d6d48ec4cca883f0a79d76e5aa64385520ae1ae8e6e87a5853f737e'
    old=json.loads(raw)
    result_raw=(LOCAL/'output/RESULT.json').read_bytes()
    assert sha(result_raw)=='38f5f91a7d423926d10ffd33fab87bccd5931985c4e9bf4b660b3fc4d5a3c0c7'
    result=json.loads(result_raw)
    seal_raw=(LOCAL/'output/CONSTRUCTION_SEAL.json').read_bytes()
    assert sha(seal_raw)=='898b83b246bdd986134596845ec46b3ee893d93aabc2ba4c7d7ac518396253fd'
    seal=json.loads(seal_raw)
    known={}
    def add(item):
        record={k:item[k] for k in ('path','bytes','sha256')}
        if record['path'] in known:assert known[record['path']]==record
        known[record['path']]=record
    for item in old['inputs']+old['sources']:add(item)
    for name in ['PLAN.json','output/RESULT.json','output/CONSTRUCTION_SEAL.json','output/SELECTION.json']:
        add(dict(path=str(COMPILER/name),**pin((LOCAL/name).read_bytes())))
    for key in ['common_lp','descriptions','hidden','original_model']:
        add(seal[key])
    for item in seal['safe_actions']:add(item)
    selected=result['targets'][2]
    assert result['selected_target_index']==2 and selected['candidate']==result['selected_candidate']
    for key in ['target_constraints','solver_output','candidate']:add(selected[key])
    roles={'compiler_plan':str(COMPILER/'PLAN.json'),'compiler_result':str(COMPILER/'output/RESULT.json'),
           'selection':str(COMPILER/'output/SELECTION.json'),'construction_seal':str(COMPILER/'output/CONSTRUCTION_SEAL.json'),
           'target':selected['target_constraints']['path'],'solver':selected['solver_output']['path'],
           'candidate':selected['candidate']['path'],'descriptions':seal['descriptions']['path'],
           'matrix':seal['common_lp']['path'],'hidden':seal['hidden']['path'],'original':seal['original_model']['path'],
           'extraction':str(FEATURE/'extraction/RESULT.json')}
    requested=set(roles.values())|{str(COMPILER/'compile_once.py'),str(COMPILER/'shared_math.py')}
    for ordinal in range(0,64,2):
        for kind in ('request','response'):
            requested.add(str(FEATURE/f'extraction/{ordinal:02d}.{kind}.json.gz'))
    for item in seal['safe_actions']:requested.add(item['path'])
    witnesses=[]
    for index in [1,13,14,16,20]:
        record=result['targets'][index]
        assert record['status']=='EXACT_FIXED_TARGET_INFEASIBLE'
        matching=[]
        def walk(value):
            if isinstance(value,dict):
                if str(value.get('path','')).endswith(f'/{index:02d}.EXACT_WITNESS.json.gz'):
                    matching.append(value)
                for child in value.values():walk(child)
            elif isinstance(value,list):
                for child in value:walk(child)
        walk(record);assert len(matching)==1
        item=matching[0];add(item);requested.add(item['path'])
        witnesses.append(dict(index=index,**item))
    inputs=[known[path] for path in sorted(requested)]
    assert known[roles['solver']]['sha256']=='b172f06e2ec000e1d08a2f14c593eb746a57ba366139e97a6653f6a4e73ed810'
    assert known[roles['matrix']]['sha256']=='032ac122cab7f55361ce819f42e28fad4a513ea7c40ec7d159569ca2d16f4b67'
    names=['audit_once.py','PLAN.md','THEOREM.md','prior_joint_audit.py','DERIVATION.patch','prepare_plan.py']
    sources=[dict(path=str(REMOTE/name),**pin((HERE/name).read_bytes())) for name in names]
    plan={'schema':'hepta.terminal61.retained-dual-plan.v1','status':'SEALED_BEFORE_RETAINED_DUAL_AUDIT',
          'utc':datetime.now(timezone.utc).isoformat(),'remote_directory':str(REMOTE),
          'sources':sources,'inputs':inputs,'roles':roles,'negative_witnesses':witnesses,
          'solver_uncompressed':{'bytes':selected['solver_output']['uncompressed_bytes'],
                                  'sha256':selected['solver_output']['uncompressed_sha256']},
          'preservation_rows':34876,'selected_target_rows':[34876,34877],'separate_auxiliary_count':295,
          'selected_auxiliary_start':34878,'complete_inequality_count':35173,'fixed_comparison_count':38214,
          'removed_original_target_rows':[],'final_delta':'1/1048576','solver_internal_delta':'1/524288',
          'per_q_roundoff':'1/34359738368','upper':'4740044764078019705/4611686018427387904',
          'dual_proposal_rule':'Every saved exact F64 marginal clipped to nonpositive, once, no rescale or refinement',
          'new_optimizer_calls':0,'new_model_calls':0,'new_draws':0,'blind_results_access':False,
          'negative_certificate_source_contexts_expected':302,
          'limits':{'cpu_soft_seconds':120,'cpu_hard_seconds_including_cleanup':135,'wall_seconds':180,
                    'external_timeout_seconds':210,'address_space_bytes':1024**3,
                    'initial_free_bytes':128*1024**2,'evidence_bytes':64*1024**2,'final_reserve_bytes':8*1024**2}}
    raw=encoded(plan)
    with (HERE/'PLAN.json').open('xb') as stream:stream.write(raw)
    body=io.BytesIO()
    with tarfile.open(fileobj=body,mode='w') as archive:
        for name in names+['PLAN.json']:
            data=(HERE/name).read_bytes();member=tarfile.TarInfo(name);member.size=len(data);member.mode=0o600;member.mtime=0
            archive.addfile(member,io.BytesIO(data))
    stage=gzip.compress(body.getvalue(),mtime=0)
    (HERE/'STAGE.tar.gz').write_bytes(stage);(HERE/'STAGE.b64').write_bytes(base64.b64encode(stage))
    receipt={'plan':pin(raw),'stage':pin(stage),'input_count':len(inputs),
             'input_bytes':sum(item['bytes'] for item in inputs),'source_count':len(sources),'members':len(names)+1}
    (HERE/'STAGE.json').write_bytes(encoded(receipt));print(json.dumps(receipt,sort_keys=True))


if __name__=='__main__':main()
