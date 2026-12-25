"""Prepare an explicit c17 resource replacement, with every science byte fixed."""
import ast
import copy
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import time
import zipfile

HERE = Path(__file__).resolve().parent
V4 = HERE.parent / 'fixed_c_resource_continuation_v4/frozen_review'
ADMISSION = Path('/tmp/wsp0b80-fixedc-receipt-source-amendment-v1')
OUT = HERE / 'frozen_review'
REMOTE = Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v5-20261221')
OLD_REMOTE = Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v4-20261221')
FIRST_REMOTE = Path('/home/qian-qi/wsp0b80-fixedc305-official-dispatch-v3-20261221')
START, CPU = time.monotonic(), time.process_time()

def need(ok, label):
    if not ok: raise ValueError(label)

def pin(raw): return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
def jb(x): return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()

def read(path, expected=None):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 4 << 20, 'bounded metadata')
    raw = path.read_bytes()
    if expected is not None: need(pin(raw) == {k:expected[k] for k in ('bytes','sha256')}, 'input identity')
    return raw

def create(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    os.chmod(path, 0o600)
    return pin(raw)

def replace(text, old, new):
    need(text.count(old) == 1, 'unique explicit textual amendment: '+old[:80])
    return text.replace(old, new, 1)

def transport(declaration, bodies):
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for name, body in [('manifest.json', jb(declaration))]+[(r['name'],bodies[r['name']]) for r in declaration['files']]:
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0)); info.create_system=3
            info.external_attr=(stat.S_IFREG|0o600)<<16; z.writestr(info,body)
    return pin(memory.getvalue())

def main():
    os.umask(0o077)
    original_source_raw=read(V4/'source/SOURCE_MANIFEST_FROZEN.json')
    original_raw=read(V4/'construct/PREPARED_INDEX.json')
    need(pin(original_source_raw)['sha256']=='278178c9be286e2d5a56e212e2550aad42a8a404f8e6564f07fb4d008d0a1db8','v4 source')
    need(pin(original_raw)['sha256']=='f6d9028293edc4614a6c644224dfa8de223378ca947fc09e765e70320437a91c','v4 complete prepared index')
    original_source=json.loads(original_source_raw); original=json.loads(original_raw)
    retirement=read(HERE/'C17_FINAL_ROUTER_RECORD.json')
    need(pin(retirement)['sha256']=='148f58a1e3266c9f50e824a4992fda338df28d4b5b6b6f614b7ef92207aec49f','formal c17 retirement')
    prefix=read(HERE/'PREFIX272_REUSE_MANIFEST.json')
    need(pin(prefix)['sha256']=='488479ff6054be7c2db7ecc233c01d6d7f9a2e331d506b27e614e64a3e436d6b','all272 complete byte identity')
    prefix_value=json.loads(prefix)
    previous_prefix=json.loads(read(V4/'source/FIRST160_REUSE_MANIFEST.json'))
    need(prefix_value['batches'][:10]==previous_prefix['batches'] and prefix_value['worlds']==272 and
         len(prefix_value['batches'])==17 and sum(r['original_counts']['eta_verified'] for r in prefix_value['batches'])==942,
         'first160 exact prior member identity and complete272 axis')
    need(not OUT.exists(),'unique immutable preparation')
    source=OUT/'source'; source.mkdir(parents=True,mode=0o700)
    for row in original_source['files']: create(source/row['name'],read(V4/'source'/row['name'],row))
    for name,raw in [('V4_SOURCE_MANIFEST.json',original_source_raw),('V4_PREPARED_INDEX.json',original_raw),('V4_PROTOCOL.json',read(V4/'PROTOCOL_FROZEN.json')),
                     ('RECEIPT_SOURCE_ADMISSION_PROTOCOL.json',read(ADMISSION/'PROTOCOL_FROZEN.json'))]: create(source/'references'/name,raw)
    create(source/'C17_RETIREMENT.json',retirement); create(source/'PREFIX272_REUSE_MANIFEST.json',prefix)
    construct=OUT/'construct'; construct.mkdir(mode=0o700)
    for name,key in [('CODE.zip','code_zip'),('stage_entry.py','entry')]:create(construct/name,read(V4/'construct'/name,original_source[key]))
    records=copy.deepcopy(original['batches']); old=original['batches'][17]; row=records[17]
    base=V4/'construct/construct_17'; batch_raw=read(base/'BATCH.json',old['batch'])
    batch=json.loads(batch_raw); need(batch['request_id']=='wsp0b80-fixedc-305-r4-c17','only retired c17')
    batch['request_id']='wsp0b80-fixedc-305-r5-c17'; new_batch=jb(batch)
    payload_info=next(r for r in old['private_inventory'] if r['name']=='PAYLOAD.zip')
    payload=read(base/'PAYLOAD.zip',payload_info)
    declaration=json.loads(read(base/'PRIVATE_INPUT_MANIFEST.json',old['declaration']))
    need(declaration['owning_task']==old['request_id'],'original owner')
    declaration['owning_task']=batch['request_id']
    bodies={'BATCH.json':new_batch,'PAYLOAD.zip':payload,'CODE.zip':read(construct/'CODE.zip')}
    for f in declaration['files']:
        f.update(pin(bodies[f['name']]))
        f['path']=str(REMOTE/'construct'/'CODE.zip' if f['name']=='CODE.zip' else REMOTE/'construct/construct_17'/f['name'])
    declaration['total_bytes']=sum(f['bytes'] for f in declaration['files'])
    need(len(declaration['files'])==3 and declaration['total_bytes']<=8<<20 and all(0<f['bytes']<=4<<20 for f in declaration['files']),'same official input caps')
    declaration_raw=jb(declaration)
    for name,raw in [('BATCH.json',new_batch),('PAYLOAD.zip',payload),('PRIVATE_INPUT_MANIFEST.json',declaration_raw)]:create(construct/'construct_17'/name,raw)
    row.update(request_id=batch['request_id'],batch=pin(new_batch),batch_path=str(REMOTE/'construct/construct_17/BATCH.json'),
               declaration=pin(declaration_raw),declaration_path=str(REMOTE/'construct/construct_17/PRIVATE_INPUT_MANIFEST.json'))
    row['private_inventory']=[{k:f[k] for k in ('name','bytes','sha256')} for f in declaration['files']]
    row['private_protocol']['archive']=transport(declaration,bodies)
    argv=row['plan_argv']; argv[argv.index('--request-id')+1]=row['request_id']
    argv[argv.index('--source')+1]=str(REMOTE/'construct/stage_entry.py')
    argv[argv.index('--private-input-manifest')+1]=row['declaration_path']
    need(all(records[i]==original['batches'][i] for i in range(20) if i!=17),'all other resource rows unchanged')
    mapping=json.loads(read(source/'RESOURCE_BATCH_MAP.json'))
    mapping.update(schema='fixed-c-resource-continuation-v5',resource_event='fixed-c-remaining33-resource-continuation-v5',
        previous_resource_prepared_index=pin(original_raw),prefix_reuse_manifest=pin(prefix),reused_worlds=272,remaining_worlds=33,
        c17_retirement=pin(retirement),second_retired_request_id=old['request_id'])
    for i,r in enumerate(mapping['construct']):
        r['previous_resource_request_id']=r['actual_request_id']
        r['disposition']='reuse_complete_original' if i<17 else ('new_resource_after_formal_retirement' if i==17 else 'unchanged_unstarted_r4_request')
        if i==17:
            r.update(actual_request_id=row['request_id'],prepared_row=pin(jb(row)),original_failed_retirement_reference='C17_RETIREMENT.json')
    map_raw=jb(mapping); (source/'RESOURCE_BATCH_MAP.json').write_bytes(map_raw)
    old_mapper=read(source/'resource_continuation.py').decode()
    mapper=replace(old_mapper,'483ed679a9003400aa224f4a7acfa3920b1f7767b31640bd915a15957e5520f0',pin(map_raw)['sha256'])
    mapper=replace(mapper,"value['schema']=='fixed-c-resource-continuation-v4'","value['schema']=='fixed-c-resource-continuation-v5'")
    mapper=replace(mapper,'    if index>=10: return','    if index>=17: return')
    mapper=replace(mapper,"ROOT/'FIRST160_REUSE_MANIFEST.json'","ROOT/'PREFIX272_REUSE_MANIFEST.json'")
    marker="         'retained allocation-only failure; no revival')\n    return row"
    addition="""         'retained allocation-only failure; no revival')
    second=json.loads(read(ROOT/'C17_RETIREMENT.json',65536,value['c17_retirement']))['result']
    observed=second['receipts']['provision_observation']
    need(second['request_id']==value['second_retired_request_id'] and second['state']=='REJECTED' and
         observed['phase']=='allocation_absent' and observed['runtime_submit_attempts']==1 and observed['kernel_submit_attempts']==0 and
         not second.get('adapter_job_id') and set(second['effects'])=={'allocate'} and
         second['outcome']['compute_succeeded'] is False and second['outcome']['original_request_must_not_be_replayed'] is True and
         second['request_id'] not in [r['actual_request_id'] for r in value['construct']],
         'second retained allocation-only retirement; no replay')
    return row"""
    mapper=replace(mapper,marker,addition); (source/'resource_continuation.py').write_text(mapper)
    old_seal=read(source/'seal_construct.py').decode()
    seal=replace(old_seal,'schema="fixed-c-resource-history-v4"','schema="fixed-c-resource-history-v5"')
    seal=replace(seal,'        prefix_reuse_manifest=resource_map["prefix_reuse_manifest"],\n        reused_worlds=160, newly_constructed_worlds=145,',
        '        second_retired_request=resource_map["second_retired_request_id"],\n        second_retired_receipt=resource_map["c17_retirement"],\n        second_retired_historical_allocation_outcome="unknown",\n        second_retired_request_must_not_be_replayed=True,\n        prefix_reuse_manifest=resource_map["prefix_reuse_manifest"],\n        reused_worlds=272, newly_constructed_worlds=33,')
    (source/'seal_construct.py').write_text(seal)
    for name in ('stage_entry.py','CODE.zip',*(k+'.py' for k in original_source['modules'])):need(read(source/name)==read(V4/'source'/name),'all science bytes unchanged')
    for p in source.rglob('*.py'):ast.parse(read(p),filename=str(p))
    manifest=copy.deepcopy(original_source); manifest['controller_revision']='v5_explicit_retired_c17_resource_replacement'
    manifest['files']=[dict(name=str(p.relative_to(source)),**pin(read(p))) for p in sorted(source.rglob('*')) if p.is_file()]
    manifest_raw=jb(manifest); create(source/'SOURCE_MANIFEST_FROZEN.json',manifest_raw)
    index=copy.deepcopy(original);index['batches']=records;index['source_manifest']=pin(manifest_raw)
    index['resource_continuation']=dict(schema='fixed-c-resource-envelope-v5',resource_batch_map=pin(map_raw),previous_prepared_index=pin(original_raw),
        parent_preparation_counts_and_timing_are_historical=True,first272_reused_without_reexecution=True,all_scientific_payload_bytes_unchanged=True,
        actual_input_Batch_change='only c17 request_id r4 to r5; c18/c19 r4 rows remain unchanged and unstarted',
        all_new_router_calls_unstarted=True,all305_seal_required_before_any_audit=True,predicted_transport_archive_to_be_checked_by_official_plan=True)
    index_raw=jb(index);create(construct/'PREPARED_INDEX.json',index_raw)
    create(OUT/'metadata/DATA_INTERFACE_PLAN.json',read(V4/'metadata/DATA_INTERFACE_PLAN.json'))
    parents={}; helpers={}
    export=read(ADMISSION/'export_formal_receipts_registered_runner_v1.py')
    need(pin(export)['sha256']=='0a7b91580f63f17246211abbf8640c6ed71bf95caf61a0b3e7f1df7ea6255ab4','approved unchanged exporter')
    helpers['export_formal_receipts_registered_runner_v1.py']=create(OUT/'export_formal_receipts_registered_runner_v1.py',export)
    for name in ('verify_construct_batch.py','verify_audit_batch.py','seal_construct_once.py'):
        before=read(V4/name).decode();after=before
        if name=='seal_construct_once.py':
            after=replace(after,str(OLD_REMOTE),str(REMOTE))
            after=replace(after,"if i < 10 else ROOT","if i < 10 else (Path("+repr(str(OLD_REMOTE))+") if i < 17 else ROOT)")
        after=replace(after,'278178c9be286e2d5a56e212e2550aad42a8a404f8e6564f07fb4d008d0a1db8',pin(manifest_raw)['sha256'])
        if name!='verify_audit_batch.py': after=replace(after,'f6d9028293edc4614a6c644224dfa8de223378ca947fc09e765e70320437a91c',pin(index_raw)['sha256'])
        helpers[name]=create(OUT/name,after.encode()); parents[name]=before
    before=read(ADMISSION/'continue_construct_after_c10_export_amendment.py').decode();after=before
    for a,b in [(str(OLD_REMOTE),str(REMOTE)),('f6d9028293edc4614a6c644224dfa8de223378ca947fc09e765e70320437a91c',pin(index_raw)['sha256']),
                ('9b0cee9062ef1083ce13f23889a5fd850750f443abee47d958d1ac01be95a001',helpers['verify_construct_batch.py']['sha256']),
                ('278178c9be286e2d5a56e212e2550aad42a8a404f8e6564f07fb4d008d0a1db8',pin(manifest_raw)['sha256']),
                ('6448d0ee6afaa6224dfe27eda222a3d8e986f95c069f928827e1856e238be4fe',pin(prefix)['sha256']),
                ("'FIRST160_REUSE_MANIFEST.json'","'PREFIX272_REUSE_MANIFEST.json'"),('all_first160_original_bytes_must_be_verified','all_first272_original_bytes_must_be_verified'),
                ('reused_worlds=160, batches=10','reused_worlds=272, batches=17'),('for index in range(11, 20):','for index in range(17, 20):'),
                ("'remaining129_resource_driver_v4_receipt_amendment_v1'","'remaining33_resource_driver_v5'"),
                ('first=11, last=19','first=17, last=19'),("schema='fixed-c-sequential-resource-continuation-v4-receipt-amendment-v1'","schema='fixed-c-sequential-resource-continuation-v5'"),
                ("previous_root = Path("+repr(str(FIRST_REMOTE))+") if index == 10 else ROOT","previous_root = Path("+repr(str(OLD_REMOTE))+") if index == 17 else ROOT")]:after=replace(after,a,b)
    after=after.replace('c11..c19 after completed c10 receipt admission','c17..c19 after exact reuse of272 completed worlds',1)
    name='continue_construct_remaining33_once.py';helpers[name]=create(OUT/name,after.encode());parents[name]=before
    before=read(ADMISSION/'continue_audit_registered_runner_v1.py').decode();after=replace(before,str(OLD_REMOTE),str(REMOTE))
    old_audit_verify=pin(read(V4/'verify_audit_batch.py'))['sha256']
    after=replace(after,old_audit_verify,helpers['verify_audit_batch.py']['sha256'])
    name='continue_audit_once.py';helpers[name]=create(OUT/name,after.encode());parents[name]=before
    parents['source/resource_continuation.py']=old_mapper;parents['source/seal_construct.py']=old_seal
    for name,before in parents.items():
        after=read(OUT/name).decode();ast.parse(after,filename=name)
        create(OUT/'diffs'/name.replace('/','_').replace('.py','.diff'),''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='approved_v4/'+name,tofile='prepared_v5/'+name)).encode())
    changes=dict(schema='fixed-c-v4-to-v5-byte-changes-v1',parent_source_manifest=pin(original_source_raw),new_source_manifest=pin(manifest_raw),
        parent_prepared_index=pin(original_raw),new_prepared_index=pin(index_raw),resource_map=pin(map_raw),prefix272=pin(prefix),c17_retirement=pin(retirement),
        unchanged_prepared_rows=[i for i in range(20) if i!=17],changed_prepared_rows=[17],
        c17_before_batch=old['batch'],c17_after_batch=row['batch'],c17_payload_unchanged=payload_info,
        c17_before_declaration=old['declaration'],c17_after_declaration=row['declaration'],
        c17_before_private_protocol=old['private_protocol'],c17_after_private_protocol=row['private_protocol'],
        scientific_entry=manifest['entry'],scientific_code=manifest['code_zip'],scientific_modules=manifest['modules'],
        Actor=0,LP=0,DP=0,new_worlds=0,provider_calls=0,preparation_source=pin(read(Path(__file__))))
    create(OUT/'CHANGESET_V5.json',jb(changes))
    protocol=dict(schema='fixed-c-resource-continuation-review-v5',status='PREPARED_AWAITING_ROOT_REVIEW_NO_PROVIDER_CALLS',
        scientific_event=original['event'],resource_event=mapping['resource_event'],source_manifest=pin(manifest_raw),resource_batch_map=pin(map_raw),prepared_index=pin(index_raw),
        original_scientific_protocol=pin(read(V4/'source/references/PARENT_V3_PROTOCOL.json')),previous_resource_protocol=pin(read(V4/'PROTOCOL_FROZEN.json')),
        c17_retirement=pin(retirement),prefix272_reuse_manifest=pin(prefix),remote_root=str(REMOTE),reused_roots=[str(FIRST_REMOTE),str(OLD_REMOTE)],account='sunfo',resource='cpu',
        new_construct_indices=[17,18,19],new_resource_request_id_only_for_batch17=row['request_id'],unchanged_unstarted_request_ids=[records[i]['request_id'] for i in (18,19)],
        reused_construct_indices=list(range(17)),remaining_worlds=33,all305_scientific_case_axis_unchanged=True,
        scientific_entry_and_modules_and_code_unchanged=True,unchanged_payoff_risk_objective_and_quality_gate=True,
        no_original_retired_request_replay=True,no_automatic_retry=True,no_account_rotation=True,
        both_original_failed_allocations_and_all_new_attempts_retained=True,all305_successful_durable_stopped_and_inputs_unchanged_before_global_seal=True,
        no_independent_law_release_before_global_seal=True,remaining_cloud_scientific_calls=dict(construct=3,audit=20),
        official_private_profile=records[17]['private_protocol']['process_profile'],metadata_limits=dict(CPU=[60,61],external_GNU_timeout_KILL_seconds=90,AS_bytes=1<<30),
        helper_sources=helpers,approved_receipt_source_amendment=pin(read(ADMISSION/'PROTOCOL_FROZEN.json')),
        output_quality_not_claimed_from_partial272=True,new_Actor=0,new_max_DP=0,new_worlds=0,
        no_production_NDU_or_original196_weight_equivalence_claim=True)
    protocol_raw=jb(protocol);create(OUT/'PROTOCOL_FROZEN.json',protocol_raw);create(source/'PROTOCOL_FROZEN.json',protocol_raw)
    receipt=dict(protocol=pin(protocol_raw),source_manifest=pin(manifest_raw),map=pin(map_raw),prepared_index=pin(index_raw),
        preparation_cpu_before_receipt=time.process_time()-CPU,preparation_wall_before_receipt=time.monotonic()-START,
        scope='opaque bytes and metadata only; AST parsing without importing scientific modules',Actor=0,LP=0,DP=0,provider_calls=0,inner_gzip_decodes=0)
    need(time.monotonic()-START<50,'bounded preparation')
    create(OUT/'FREEZE_RECEIPT.json',jb(receipt));print(json.dumps(receipt,sort_keys=True))

if __name__=='__main__':main()
