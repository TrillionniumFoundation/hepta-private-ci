"""Read preparation receipts/normal controls only; never open target bodies."""
from pathlib import Path
import copy,difflib,hashlib,json
ROOT=Path(__file__).resolve().parent
PRIOR=ROOT.parent/'root_T_input_preparation_v1'
REMOTE='/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v2'
OUT=ROOT/'actual_binding_proposal'
def ident(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read(name):
    raw=(PRIOR/name).read_bytes();return raw,json.loads(raw)
def tool(name):
    raw,v=read(name);return raw,json.loads(next(x['text'] for x in v['content'] if x['type']=='text'))
def save(name,v):
    raw=(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    with (OUT/name).open('xb') as f:f.write(raw)
    return ident(raw)
def main():
    OUT.mkdir(exist_ok=False)
    target_raw,target=read('TARGET_INSTALL_RECEIPT.original.json')
    public_raw,public=read('INSTALL_RECEIPT.original.json')
    assert ident(target_raw)=={'bytes':2294,'sha256':'c9836a30704cfc869cec25d457b8fba0dae91e31f77486004bf39de1384480b4'}
    assert ident(public_raw)=={'bytes':2937,'sha256':'2bb79777462c8e19cd64e2781e24a3f07c4b73caee601088b82b260bc84a2998'}
    normal={};normal_pins={}
    for key in ('REQUEST','START','STATUS','LOGS'):
        name='TARGET_INSTALL_'+key+('.json' if key=='REQUEST' else '.tool.json')
        raw,value=(read(name) if key=='REQUEST' else tool(name))
        normal[key]=value;normal_pins[key]={'host':'shared_workspace','path':str(PRIOR/name),**ident(raw)}
    status=normal['STATUS'];logs=normal['LOGS'];job='1a2b60e8c5b-d253-3a6ed'
    assert status['job_id']==logs['job_id']==target['normal_job_id']==job
    assert status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable']
    assert not status['timed_out'] and not status['cancelled']
    for k,n in (('stdout',2416),('stderr',0)):
        raw=bytes.fromhex(logs[k]['bytes_hex'])
        assert raw.decode()==logs[k]['text'] and len(raw)==n==logs[k]['size'] and logs[k]['eof']
        assert status['log_synced'][k] and not status['log_truncated'][k] and status['log_errors'][k] is None
    assert json.loads(logs['stdout']['text'])==target
    assert target['complete'] and target['original_bytes']==158616 and len(target['files'])==10
    assert target['upstream_operator_source_descriptor_reads']==2 and target['upstream_operator_source_payload_reads']==8
    assert target['local_operator_file_validation_reads']==10 and target['scientific_target_gate_reads']==0
    assert target['model_calls']==target['encoder_calls']==0
    plan=json.loads((ROOT/'TARGET_PREPARATION_PLAN.json').read_text())
    actual={REMOTE+'/input/'+x['path']:{k:x[k] for k in ('bytes','sha256')} for x in target['files']}
    wanted={x['destination_path']:{k:x[k] for k in ('bytes','sha256')} for x in plan['files']}
    assert actual==wanted and all(x['outcome']=='created' and x['full_readback_equal'] for x in target['files'])
    template_raw=(ROOT/'execution/ROOT_COHORT_INPUT_BINDING.template.json').read_bytes()
    template=json.loads(template_raw)
    public_expected={x['path']:{k:x[k] for k in ('bytes','sha256')}
        for field in ('observed_files','embedding_files') for row in template[field] for x in row}
    assert public['complete'] and public['original_bytes']==144835 and public['target_body_reads']==0
    assert {REMOTE+'/input/'+x['path']:{k:x[k] for k in ('bytes','sha256')} for x in public['files']}==public_expected
    assert all(x['outcome']=='created' and x['full_readback_equal'] for x in public['files'])
    assert template['target_rows']==plan['target_binding_rows']
    names=sorted(p.name for p in (PRIOR/'target_source_reads').iterdir() if p.is_file())
    assert names==['%02d.tool.json'%i for i in range(10)]
    # Names only: full private-return tool files and transfer packet not reread.
    ledger={'schema':'ndu.text-block.operator-preparation-ledger.v2',
        'scope':'outside_scientific_target_gate','status':'COMPLETE_ROOT_OPERATOR_PREPARATION',
        'normal_job_id':job,'normal_complete':True,'normal_durable':True,'normal_exit_code':0,
        'normal_stdout_bytes':2416,'normal_stderr_bytes':0,'normal_controls':normal_pins,
        'target_install_receipt':{'host':'rog','path':REMOTE+'/input/TARGET_INPUT_INSTALL_RECEIPT.json',**ident(target_raw)},
        'public_install_receipt':{'host':'rog','path':REMOTE+'/input/PUBLIC_INPUT_INSTALL_RECEIPT.json',**ident(public_raw)},
        'target_receipt_full_original':target,
        'operator_upstream_original_reads':{'descriptors':2,'payloads':8},
        'installer_local_validation_reads':10,'declared_read_operations_total':20,
        'declared_count_scope':'2 descriptor +8 payload upstream returns and10 installed-file full readbacks; not hidden filesystem/tool-internal reads or packet decoding operations',
        'scientific_target_gate_reads_at_preparation':0,
        'subsequent_frozen_science_reads_planned_separately':{'descriptors':2,'payloads':8},
        'no_project_wide_zero_target_read_claim':True,
        'source_originals_bound_by_root':{'host':'shared_workspace','directory':str(PRIOR/'target_source_reads'),
            'names':names,'all_ten_complete_original_tool_returns_preserved_by_root':True,'contents_reread_by_this_metadata_step':False},
        'target_values_used_for_selection':False,'cohort_preselected_original_ordinals':[0,1],
        'all16_previously_exposed_development':True,'not_new_holdout':True,
        'row_descriptor_exposure':'Original row contains text supervision; trace contains hashes and audio saturation counts. Current training/generation does not consume trace.',
        'new_encoder_model_scientific_calls':0,'new_target_body_reads_in_this_binding_step':0,
        'authority_scope':'Root source transfer plus complete normal installer receipts; this step rechecks exact metadata identities only.'}
    ledger_pin=save('OPERATOR_PREPARATION_LEDGER.actual.json',ledger)
    binding=copy.deepcopy(template)
    binding['operator_preparation']={'scope':'outside_scientific_target_gate',
        'record':{'path':REMOTE+'/OPERATOR_PREPARATION_LEDGER.actual.json',**ledger_pin},
        'target_descriptor_reads':2,'target_payload_reads':8,'target_values_used_for_selection':False}
    assert {k:v for k,v in binding.items() if k!='operator_preparation'}=={k:v for k,v in template.items() if k!='operator_preparation'}
    bind_pin=save('ROOT_COHORT_INPUT_BINDING.proposed.json',binding)
    assert (ROOT/'execution/ROOT_COHORT_INPUT_BINDING.template.json').read_bytes()==template_raw
    assert ident((ROOT/'source/SOURCE_MANIFEST.json').read_bytes())['sha256']=='d91aa2491f27987668e898cab9d7c4e6820d7925529e31c6bbd2abdd1d7fe4cd'
    assert ident((ROOT/'execution/EXECUTOR_MANIFEST.json').read_bytes())['sha256']=='44f2865d0238a25b0ddde0e6f98dcc37018af21bbae540b814150ef3ff30e309'
    patch=''.join(difflib.unified_diff(template_raw.decode().splitlines(True),
        (OUT/'ROOT_COHORT_INPUT_BINDING.proposed.json').read_text().splitlines(True),
        fromfile='frozen/ROOT_COHORT_INPUT_BINDING.template.json',tofile='new/ROOT_COHORT_INPUT_BINDING.proposed.json'))
    (OUT/'TEMPLATE_TO_ACTUAL_BINDING.patch').write_text(patch)
    hand={'schema':'ndu.text-block.actual-binding-handoff.v2','ledger':ledger_pin,'proposed_binding':bind_pin,
        'remote_root':REMOTE,'only_binding_subtree_changed':'operator_preparation','frozen_template_source_executor_unchanged':True,
        'actual_installed_target_identities_checked':10,'actual_installed_public_identities_checked':16,
        'private_tool_return_contents_or_payloads_read_by_this_step':0,'scientific_calls':0,
        'root_still_controls_actual_binding_name_publication_and_scientific_start':True,
        'ledger_schema_note':'Frozen outer requires exact file path/bytes/SHA and separate source-read counts; v2 ledger distinguishes upstream2+8, local10 and future science2+8.'}
    save('HANDOFF.json',hand);print(json.dumps(hand,sort_keys=True))
if __name__=='__main__':main()
