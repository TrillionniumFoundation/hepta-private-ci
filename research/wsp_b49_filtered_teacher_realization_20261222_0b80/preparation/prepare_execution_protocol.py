"""Assemble source/metadata-only execution draft. Never read scientific payloads."""
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'q147_filtered_teacher_box_lp_v1/full_review_v4'
REMOTE=Path('/home/qian-qi/wsp0b80-b49-fixed-teacher-g-precheck-v1')
EVENT='wsp0b80-b49-fixed-teacher-g-precheck-once-v1'
SOURCE_ORDER=('bounded_io','exact_budget','teacher_support','predecessor_checks',
              'terminal_action_interval','qualification','precheck_inputs','precheck_pipeline')


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def jb(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()


def main():
    proposal=json.loads((ROOT/'PRECHECK_PROTOCOL_DRAFT.json').read_bytes())
    old=json.loads((OLD/'REAL_PROTOCOL_DRAFT.json').read_bytes())
    controls=old['predecessor_controls']
    local_metadata=ROOT/'execution_metadata'
    local_metadata.mkdir(exist_ok=False)
    transfers=[]
    def rebind(ref):
        name=Path(ref['path']).name
        raw=(OLD/name).read_bytes()
        assert pin(raw)=={k:ref[k] for k in ('bytes','sha256')}
        with (local_metadata/name).open('xb') as f:f.write(raw)
        rebound=dict(path=str(REMOTE/'metadata'/name),**pin(raw))
        transfers.append(dict(local_path=str(local_metadata/name),original_path=ref['path'],**rebound))
        return rebound
    provenance=dict(executions={})
    for role,entry in controls['executions'].items():
        new=dict(job_id=entry['job_id'])
        for key in ('combined','status','logs'):
            if key in entry:new[key]=rebind(entry[key])
        provenance['executions'][role]=new
    provenance['producer_result']=rebind(controls['producer_result'])
    files={}
    for name in [x+'.py' for x in SOURCE_ORDER]+['run_once.py','run_once.sh']:
        raw=(ROOT/name).read_bytes()
        if name.endswith('.py'):ast.parse(raw,filename=name)
        files[name]=pin(raw)
    index_raw=(ROOT/'INPUT_INDEX_DRAFT.json').read_bytes()
    assert pin(index_raw)=={k:proposal['input_index'][k] for k in ('bytes','sha256')}
    with (ROOT/'INPUT_INDEX_FROZEN.json').open('xb') as f:f.write(index_raw)
    resources=dict(proposal['proposed_resources'])
    resources.update(internal_accept_cpu_seconds=18,internal_accept_wall_seconds=27,
                     H_log_reserve_bytes=262144)
    protocol=dict(schema='hepta.b49-teacher-g-precheck-execution.v1',
        status='DRAFT_AWAITING_FULL_SOURCE_REVIEW',execution_authorized=False,
        event_key=EVENT,root=str(REMOTE),source_files=files,source_execution_order=list(SOURCE_ORDER),
        input_index=dict(path=str(REMOTE/'INPUT_INDEX_FROZEN.json'),**pin(index_raw)),
        provenance=provenance,resources=resources,teacher='filtered_direct_belief49',
        world_axis=proposal['world_axis'],support=proposal['support'],grouping=proposal['grouping'],
        claims=proposal['claims'],mathematics=proposal['mathematics'],
        source_only_proposal=pin((ROOT/'PRECHECK_PROTOCOL_DRAFT.json').read_bytes()),
        arithmetic_counter_scope='guarded ExactBudget add/sub/mul/div calls only; interval calls and '
          'bounded-operand Fraction comparisons are reported separately, not included in that counter',
        input_counter_scope='precharged declared bytes; on success identical to fully verified read bytes; '
          'on read failure charged bytes are not claimed as completed bytes',
        qualification_before_original_metadata_and_payload_admission=True,
        new_support_traversals_if_complete=177,new_forward=0,new_LP=0,new_DP_or_PMF=0,
        parameter_reads=0,scientific_payload_inputs=708,scientific_payload_bytes=28397531,
        sole_operator='/root/hepta_neuron_audit',automatic_retry=False,
        command=['timeout','--signal=KILL','35','/usr/bin/python3','-I','-B',
                 str(REMOTE/'run_once.py'),'<FROZEN_PROTOCOL_SHA256>'])
    for name,value in [('EXECUTION_PROTOCOL_DRAFT.json',protocol),
                       ('EXECUTION_METADATA_TRANSPORT.json',dict(source_only=True,files=transfers))]:
        raw=jb(value)
        with (ROOT/name).open('xb') as f:f.write(raw)
        print(name,len(raw),hashlib.sha256(raw).hexdigest())


if __name__=='__main__':
    main()
