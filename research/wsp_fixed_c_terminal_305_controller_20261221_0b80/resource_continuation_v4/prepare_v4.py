"""Prepare one explicit resource envelope, preserving every scientific byte."""
import ast
import copy
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import time
import zipfile

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
OLD=WORK/'fixed_c_305_local_opaque_preparation_v1'
PARENT=WORK/'fixed_c_terminal_controller_v3/review_frozen_v3'
RECOVERY=Path('/tmp/wsp0b80-c10-recovery-v1')
OUT=HERE/'frozen_review'
REMOTE=Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v4-20261221')
OLD_REMOTE=Path('/home/qian-qi/wsp0b80-fixedc305-official-dispatch-v3-20261221')
START,CPU=time.monotonic(),time.process_time()
def need(ok,label):
    if not ok: raise ValueError(label)
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def read(p,expected=None,cap=4<<20):
    need(not p.is_symlink() and p.is_file() and p.stat().st_size<=cap,'bounded input')
    b=p.read_bytes()
    if expected:need(pin(b)=={k:expected[k] for k in ('bytes','sha256')},'input pin')
    return b
def create(p,b):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    os.chmod(p,0o600);return pin(b)
def replace_once(text,old,new):
    need(text.count(old)==1,'unique textual resource edit');return text.replace(old,new,1)
def transport_archive(declaration, bodies):
    raw=jb(declaration);memory=io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for name,body in [('manifest.json',raw)]+[(r['name'],bodies[r['name']]) for r in declaration['files']]:
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=(stat.S_IFREG|0o600)<<16;z.writestr(info,body)
    return pin(memory.getvalue())
def main():
    os.umask(0o077)
    source_raw=read(PARENT/'SOURCE_MANIFEST_FROZEN.json')
    need(pin(source_raw)['sha256']=='27b0f4b82aa48d5184543e214231cafe043f37b5596919ff81d1c84eba191add','parent source')
    original_source=json.loads(source_raw)
    original_raw=read(OLD/'remote_binding/PREPARED_INDEX.json')
    need(pin(original_raw)['sha256']=='8d2906d71ce243151f56ac4e4aef86e713b5d178304bb76ffe44895835e3b15f','original prepared index')
    original=json.loads(original_raw)
    retirement=read(RECOVERY/'C10_FINAL_ROUTER_RECORD.json')
    need(pin(retirement)['sha256']=='bc0494c07b7091bbc276178bde15e05ec04f833892e0a78c89de3e1879da6d80','original formal retirement')
    prefix=read(HERE/'FIRST160_REUSE_MANIFEST.json')
    need(pin(prefix)['sha256']=='6448d0ee6afaa6224dfe27eda222a3d8e986f95c069f928827e1856e238be4fe','first160 byte manifest')
    need(not OUT.exists(),'unique preparation directory')
    source=OUT/'source';source.mkdir(mode=0o700,parents=True)
    for row in original_source['files']:
        create(source/row['name'],read(PARENT/row['name'],row))
    create(source/'references/PARENT_V3_SOURCE_MANIFEST.json',source_raw)
    create(source/'references/PARENT_V3_PROTOCOL.json',read(PARENT/'PROTOCOL_FROZEN.json'))
    create(source/'references/PARENT_PREPARED_INDEX.json',original_raw)
    create(source/'C10_RETIREMENT.json',retirement)
    create(source/'FIRST160_REUSE_MANIFEST.json',prefix)
    construct=OUT/'construct';construct.mkdir(mode=0o700)
    for name,key in [('CODE.zip','code_zip'),('stage_entry.py','entry')]:create(construct/name,read(PARENT/name,original_source[key]))
    records=[];map_rows=[];transport_changes=[]
    for i,old in enumerate(original['batches']):
        need(time.monotonic()-START<50 and old['batch_index']==i,'metadata budget and axis')
        old_id=f'wsp0b80-fixedc-305-v2-c{i:02d}'
        need(old['request_id']==old_id,'original request axis')
        base=OLD/'construct'/f'construct_{i:02d}'
        batch_raw=read(base/'BATCH.json',old['batch'])
        payload_info=next(r for r in old['private_inventory'] if r['name']=='PAYLOAD.zip')
        payload=read(base/'PAYLOAD.zip',payload_info)
        reference=f'references/scientific_batches/batch_{i:02d}.json'
        create(source/reference,batch_raw)
        actual_id=old_id if i<10 else f'wsp0b80-fixedc-305-r4-c{i:02d}'
        row=copy.deepcopy(old)
        if i>=10:
            batch=json.loads(batch_raw);batch['request_id']=actual_id;new_batch=jb(batch)
            after=construct/f'construct_{i:02d}';after.mkdir(mode=0o700)
            create(after/'BATCH.json',new_batch);create(after/'PAYLOAD.zip',payload)
            declaration=json.loads(read(base/'PRIVATE_INPUT_MANIFEST.json'))
            need(declaration['owning_task']==old_id,'original declaration owner')
            for f in declaration['files']:
                f['path']=str(OLD_REMOTE/'construct'/'CODE.zip' if f['name']=='CODE.zip' else Path(old['batch_path']).parent/f['name'])
            need(pin(jb(declaration))==old['declaration'],'reconstructed original remote declaration bytes')
            declaration['owning_task']=actual_id
            bodies={'BATCH.json':new_batch,'PAYLOAD.zip':payload,'CODE.zip':read(construct/'CODE.zip')}
            for f in declaration['files']:
                f.update(pin(bodies[f['name']]))
                f['path']=str(REMOTE/'construct'/'CODE.zip' if f['name']=='CODE.zip' else REMOTE/'construct'/f'construct_{i:02d}'/f['name'])
            declaration['total_bytes']=sum(f['bytes'] for f in declaration['files'])
            need(len(declaration['files'])==3 and declaration['total_bytes']<=8<<20 and
                 all(0<f['bytes']<=4<<20 for f in declaration['files']),'unchanged input resource caps')
            decl_raw=jb(declaration);create(after/'PRIVATE_INPUT_MANIFEST.json',decl_raw)
            row.update(request_id=actual_id,batch=pin(new_batch),batch_path=str(REMOTE/'construct'/f'construct_{i:02d}'/'BATCH.json'),
                declaration=pin(decl_raw),declaration_path=str(REMOTE/'construct'/f'construct_{i:02d}'/'PRIVATE_INPUT_MANIFEST.json'))
            row['private_inventory']=[{k:f[k] for k in ('name','bytes','sha256')} for f in declaration['files']]
            row['private_protocol']['archive']=transport_archive(declaration,bodies)
            argv=row['plan_argv']
            argv[argv.index('--request-id')+1]=actual_id
            argv[argv.index('--source')+1]=str(REMOTE/'construct'/'stage_entry.py')
            argv[argv.index('--private-input-manifest')+1]=row['declaration_path']
            transport_changes.append(dict(batch_index=i,before_request=old_id,after_request=actual_id,
                before_batch=old['batch'],after_batch=row['batch'],scientific_payload=pin(payload),
                before_declaration=old['declaration'],after_declaration=row['declaration'],
                before_transport_archive=old['private_protocol']['archive'],after_transport_archive=row['private_protocol']['archive']))
        else:need(row==old,'prefix prepared row exact reuse')
        records.append(row)
        map_rows.append(dict(batch_index=i,actual_request_id=actual_id,original_scientific_request_id=old_id,
            scientific_batch=pin(batch_raw),scientific_batch_reference=reference,scientific_payload=pin(payload),
            cases=old['cases'],prepared_row=pin(jb(row)),
            disposition='reuse_complete_original' if i<10 else ('new_resource_after_formal_retirement' if i==10 else 'first_scientific_dispatch_new_resource_envelope'),
            original_failed_retirement_reference='C10_RETIREMENT.json' if i==10 else None))
    mapping=dict(schema='fixed-c-resource-continuation-v4',scientific_event=original['event'],
        resource_event='fixed-c-remaining145-resource-continuation-v4',construct=map_rows,
        audit=[dict(batch_index=i,actual_request_id=f'wsp0b80-fixedc-305-v2-a{i:02d}',
                    original_scientific_request_id=f'wsp0b80-fixedc-305-v2-a{i:02d}') for i in range(20)],
        original_prepared_index=pin(original_raw),original_scientific_source_manifest=pin(source_raw),
        scientific_entry=original_source['entry'],scientific_code_zip=original_source['code_zip'],
        scientific_modules=original_source['modules'],master_metadata_sha256=original['master_metadata_sha256'],
        retired_request_id='wsp0b80-fixedc-305-v2-c10',c10_retirement=pin(retirement),
        prefix_reuse_manifest=pin(prefix),reused_worlds=160,remaining_worlds=145,
        additional_Actor=0,additional_worlds=0,additional_max_DP=0,
        reuse_does_not_claim_new_scientific_execution=True,
        original_failed_runtime_allocation_included_in_total_cost=True,
        all305_seal_before_any_independent_audit=True)
    map_raw=jb(mapping);create(source/'RESOURCE_BATCH_MAP.json',map_raw)
    template=read(HERE/'resource_continuation.template.py').decode()
    need(template.count('__MAP_SHA__')==1,'single immutable map literal')
    create(source/'resource_continuation.py',template.replace('__MAP_SHA__',pin(map_raw)['sha256']).encode())
    old_common=read(source/'controller_common.py').decode()
    old_task='''def task_id(phase, index):
    need(phase in ("construct", "audit") and type(index) is int and 0 <= index < 20,
         "fixed phase/batch request axis")
    return "wsp0b80-fixedc-305-v2-" + ("c" if phase == "construct" else "a") + f"{index:02d}"'''
    new_task='''def task_id(phase, index):
    from resource_continuation import task_id as mapped_task_id
    return mapped_task_id(phase, index)'''
    common=replace_once(old_common,old_task,new_task)
    (source/'controller_common.py').write_text(common)
    old_seal=read(source/'seal_construct.py').decode()
    seal=replace_once(old_seal,'def verify_job(item, prepared, source_manifest, phase):',
        'def verify_job(item, prepared, source_manifest, phase):\n    from resource_continuation import validate_prepared, validate_reused_receipts\n    validate_prepared(prepared, phase)')
    needle='    docs = {k: c.unique(v) for k, v in raw.items() if k not in ("result", "stdout", "stderr")}\n'
    seal=replace_once(seal,needle,'    if phase == "construct":\n        validate_reused_receipts(prepared, raw)\n'+needle)
    seal=replace_once(seal,'    body = c.jb(seal)\n', '''    from resource_continuation import mapping
    resource_map = mapping()
    seal["resource_continuation"] = dict(
        schema="fixed-c-resource-history-v4",
        mapping=c.pin(c.read(root / "RESOURCE_BATCH_MAP.json", 1 << 20)),
        retired_original_request=resource_map["retired_request_id"],
        retired_original_receipt=resource_map["c10_retirement"],
        retired_historical_allocation_outcome="unknown",
        retired_original_request_must_not_be_replayed=True,
        prefix_reuse_manifest=resource_map["prefix_reuse_manifest"],
        reused_worlds=160, newly_constructed_worlds=145,
        unknown_jobs_scope="the 20 selected successful scientific dispatches; retired history retained separately")
    body = c.jb(seal)
''')
    (source/'seal_construct.py').write_text(seal)
    create(source/'references/PARENT_controller_common.py',old_common.encode())
    create(source/'references/PARENT_seal_construct.py',old_seal.encode())
    diffs=[]
    for name,before,after in [('controller_common.py',old_common,common),('seal_construct.py',old_seal,seal)]:
        diffs.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='v3/'+name,tofile='v4/'+name))
    create(OUT/'V3_TO_V4_SOURCE_DIFF.txt',''.join(diffs).encode())
    for name in ('stage_entry.py','CODE.zip',*(k+'.py' for k in original_source['modules'])):
        need(read(source/name)==read(PARENT/name),'all scientific execution bytes unchanged')
    for p in source.rglob('*.py'):ast.parse(read(p),filename=str(p))
    manifest=copy.deepcopy(original_source);manifest['controller_revision']='v4_explicit_resource_continuation'
    manifest['files']=[dict(name=str(p.relative_to(source)),**pin(read(p))) for p in sorted(source.rglob('*')) if p.is_file()]
    manifest_raw=jb(manifest);create(source/'SOURCE_MANIFEST_FROZEN.json',manifest_raw)
    index=copy.deepcopy(original);index['batches']=records;index['source_manifest']=pin(manifest_raw)
    index['resource_continuation']=dict(schema='fixed-c-resource-envelope-v4',resource_batch_map=pin(map_raw),
        original_prepared_index=pin(original_raw),parent_preparation_counts_and_timing_are_historical=True,
        first160_reused_without_reexecution=True,all_scientific_payload_bytes_unchanged=True,
        actual_input_Batch_change='request_id metadata only on original batches10..19',
        all_new_router_calls_unstarted=True,all305_seal_required_before_any_audit=True,
        predicted_transport_archive_to_be_checked_by_official_plan=True)
    index_raw=jb(index);create(construct/'PREPARED_INDEX.json',index_raw)
    metadata=read(WORK/'fixed_c_terminal_protocol/DATA_INTERFACE_PLAN.json')
    need(pin(metadata)['sha256']==original['master_metadata_sha256'],'same305 metadata')
    create(OUT/'metadata/DATA_INTERFACE_PLAN.json',metadata)
    changes=dict(schema='fixed-c-v4-byte-changes-v1',parent_manifest=pin(source_raw),new_manifest=pin(manifest_raw),
        parent_prepared_index=pin(original_raw),new_prepared_index=pin(index_raw),map=pin(map_raw),
        scientific_entry_unchanged=original_source['entry'],scientific_code_unchanged=original_source['code_zip'],
        scientific_modules_unchanged=original_source['modules'],transport_changes=transport_changes,
        reused_prefix_rows_exactly_equal=records[:10]==original['batches'][:10],
        template=pin(read(HERE/'resource_continuation.template.py')),preparation_source=pin(read(Path(__file__))),
        Actor=0,LP=0,DP=0,new_worlds=0,provider_calls=0,
        cpu_seconds_before_final_metadata=time.process_time()-CPU,wall_seconds_before_final_metadata=time.monotonic()-START)
    create(OUT/'CHANGESET_V4.json',jb(changes))
    old_export=read(OLD/'export_formal_receipts.py').decode()
    export=replace_once(old_export,'import sqlite3\n','import sqlite3\nimport sys\n')
    export=replace_once(export,'    request_id = f"wsp0b80-fixedc-305-v2-{\'c\' if a.phase == \'construct\' else \'a\'}{a.index:02d}"',
        "    sys.dont_write_bytecode = True\n    sys.path.insert(0, str(root / 'source'))\n    from resource_continuation import task_id\n    request_id = task_id(a.phase, a.index)")
    export_pin=create(OUT/'export_formal_receipts.py',export.encode())
    old_verify=read(OLD/'verify_construct_batch.py').decode()
    verify=replace_once(old_verify,'27b0f4b82aa48d5184543e214231cafe043f37b5596919ff81d1c84eba191add',pin(manifest_raw)['sha256'])
    verify=replace_once(verify,'8d2906d71ce243151f56ac4e4aef86e713b5d178304bb76ffe44895835e3b15f',pin(index_raw)['sha256'])
    verify_pin=create(OUT/'verify_construct_batch.py',verify.encode())
    old_driver=read(OLD/'continue_construct_once.py').decode()
    driver=replace_once(old_driver,str(OLD_REMOTE),str(REMOTE))
    for before,after in [('8d2906d71ce243151f56ac4e4aef86e713b5d178304bb76ffe44895835e3b15f',pin(index_raw)['sha256']),
        ('130bd9587724c90004d6dd84e64d18e5aed6b170ce4be630db73a6a7d628a363',export_pin['sha256']),
        ('152dc21e0893878a8c8ef4e4e0f852065cfb7ff677d68df8f083433bf01cc7f5',verify_pin['sha256'])]:driver=replace_once(driver,before,after)
    driver=replace_once(driver,'complete_stdout_stderr=True, retries=0',
        "complete_stdout_stderr=(state == 'PROCESS_RETURNED'), prefix_only=(state != 'PROCESS_RETURNED'), retries=0")
    driver=replace_once(driver,"'remaining_construct_driver_v1'","'remaining145_resource_driver_v4'")
    driver=replace_once(driver,"schema='fixed-c-sequential-official-driver-v1', first=1, last=19", "schema='fixed-c-sequential-resource-continuation-v4', first=10, last=19")
    driver=replace_once(driver,'existing_c00_must_be_verified=True','all_first160_original_bytes_must_be_verified=True')
    driver=replace_once(driver,'        for index in range(1, 20):', '        for index in range(10, 20):')
    driver=replace_once(driver,"            previous = json.loads(checked(ROOT / 'control' / f'construct_{index-1:02d}' / 'VERIFIED.json'))",
        "            previous_root = Path("+repr(str(OLD_REMOTE))+") if index == 10 else ROOT\n            previous = json.loads(checked(previous_root / 'control' / f'construct_{index-1:02d}' / 'VERIFIED.json'))")
    driver=replace_once(driver,"f'wsp0b80-fixedc-305-v2-c{index:02d}', 'fixed request sequence'",
        "resource_map.task_id('construct', index), 'explicit frozen resource request sequence'")
    prefix_code="""        source_manifest = json.loads(checked(ROOT / 'source' / 'SOURCE_MANIFEST_FROZEN.json', '__SOURCE_SHA__'))
        for field in source_manifest['files']:
            raw = checked(ROOT / 'source' / field['name'], field['sha256'])
            need(len(raw) == field['bytes'], 'complete resource-source identity')
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT / 'source'))
        import resource_continuation as resource_map
        prefix = json.loads(checked(ROOT / 'source' / 'FIRST160_REUSE_MANIFEST.json', '__PREFIX_SHA__'))
        for prior in prefix['batches']:
            checked(Path(prior['verified_path']), prior['verified']['sha256'])
            item = json.loads(checked(Path(prior['receipt_item_path']), prior['receipt_item']['sha256']))
            raw = {key: checked(Path(field['path']), field['sha256']) for key, field in item['files'].items()}
            batch = prepared['batches'][prior['batch_index']]
            resource_map.validate_prepared(batch, 'construct')
            resource_map.validate_reused_receipts(batch, raw)
        save(base / 'PREFIX_REUSE_VERIFIED.json', dict(reused_worlds=160, batches=10,
             member_and_all_nine_role_bytes_equal=True, new_Actor=0, new_LP=0, new_DP=0))
""".replace('__SOURCE_SHA__',pin(manifest_raw)['sha256']).replace('__PREFIX_SHA__',pin(prefix)['sha256'])
    driver=replace_once(driver,"        checked(ROOT / 'verify_construct_batch.py', VERIFY)\n",
        "        checked(ROOT / 'verify_construct_batch.py', VERIFY)\n"+prefix_code)
    driver=replace_once(driver,'already-approved, byte-frozen c01..c19','reviewed resource successor for unchanged scientific batches c10..c19')
    driver_pin=create(OUT/'continue_construct_once.py',driver.encode())
    for name,before,after in [('export_formal_receipts.py',old_export,export),('verify_construct_batch.py',old_verify,verify),('continue_construct_once.py',old_driver,driver)]:
        ast.parse(after,filename=name)
        create(OUT/'diffs'/name.replace('.py','.diff'),''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='v3/'+name,tofile='v4/'+name)).encode())
    old_sealer=read(OLD/'seal_construct_once.py').decode()
    sealer=replace_once(old_sealer,str(OLD_REMOTE),str(REMOTE))
    sealer=replace_once(sealer,'8d2906d71ce243151f56ac4e4aef86e713b5d178304bb76ffe44895835e3b15f',pin(index_raw)['sha256'])
    sealer=replace_once(sealer,'27b0f4b82aa48d5184543e214231cafe043f37b5596919ff81d1c84eba191add',pin(manifest_raw)['sha256'])
    sealer=replace_once(sealer,"        directory = ROOT / 'control' / f'construct_{i:02d}'",
        "        origin = Path("+repr(str(OLD_REMOTE))+") if i < 10 else ROOT\n        directory = origin / 'control' / f'construct_{i:02d}'")
    sealer_pin=create(OUT/'seal_construct_once.py',sealer.encode())
    old_audit_verify=read(OLD/'verify_audit_batch.py').decode()
    audit_verify=replace_once(old_audit_verify,'27b0f4b82aa48d5184543e214231cafe043f37b5596919ff81d1c84eba191add',pin(manifest_raw)['sha256'])
    audit_verify_pin=create(OUT/'verify_audit_batch.py',audit_verify.encode())
    old_audit_driver=read(OLD/'continue_audit_once.py').decode()
    audit_driver=replace_once(old_audit_driver,str(OLD_REMOTE),str(REMOTE))
    audit_driver=replace_once(audit_driver,'130bd9587724c90004d6dd84e64d18e5aed6b170ce4be630db73a6a7d628a363',export_pin['sha256'])
    audit_driver=replace_once(audit_driver,'2ab9ddb5c43e9635e0446badfd8322563a500a19237fa2cf25f6f5e9e614030a',audit_verify_pin['sha256'])
    audit_driver_pin=create(OUT/'continue_audit_once.py',audit_driver.encode())
    for name,before,after in [('seal_construct_once.py',old_sealer,sealer),('verify_audit_batch.py',old_audit_verify,audit_verify),('continue_audit_once.py',old_audit_driver,audit_driver)]:
        ast.parse(after,filename=name)
        create(OUT/'diffs'/name.replace('.py','.diff'),''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='v3/'+name,tofile='v4/'+name)).encode())
    protocol=dict(schema='fixed-c-resource-continuation-review-v4',scientific_event=original['event'],
        resource_event=mapping['resource_event'],status='PREPARED_AWAITING_ROOT_REVIEW_NO_PROVIDER_CALLS',
        original_scientific_protocol=pin(read(PARENT/'PROTOCOL_FROZEN.json')),
        source_manifest=pin(manifest_raw),resource_batch_map=pin(map_raw),prepared_index=pin(index_raw),
        c10_retirement=pin(retirement),prefix_reuse_manifest=pin(prefix),remote_root=str(REMOTE),
        original_root=str(OLD_REMOTE),account='sunfo',resource='cpu',
        new_construct_indices=list(range(10,20)),reused_construct_indices=list(range(10)),
        complete_scientific_axis=list(range(305)),new_worlds=0,new_Actor=0,new_max_DP=0,
        actor_entry_and_all_six_modules_and_code_zip_unchanged=True,
        unchanged_candidate_payoff_risk_objective_and_gate=True,
        only_actual_Batch_field_changed='request_id for indices10..19',
        no_original_request_replay=True,no_automatic_retry=True,no_account_rotation=True,
        failed_prior_allocation_and_every_new_attempt_retained=True,
        all_selected305_scientific_jobs_durable_stopped_and_inputs_unchanged_before_global_seal=True,
        no_independent_law_read_before_complete_global_seal=True,
        total_batches=dict(construct=20,audit=20),remaining_cloud_scientific_calls=dict(construct=10,audit=20),
        official_private_profile=original['batches'][0]['private_protocol']['process_profile'],
        unchanged_metadata_limits=dict(CPU=[60,61],external_GNU_timeout_KILL_seconds=90,AS_bytes=1<<30),
        helper_sources={name:p for name,p in [('export_formal_receipts.py',export_pin),('verify_construct_batch.py',verify_pin),
          ('continue_construct_once.py',driver_pin),('seal_construct_once.py',sealer_pin),('verify_audit_batch.py',audit_verify_pin),('continue_audit_once.py',audit_driver_pin)]},
        output_quality_not_claimed_from_partial160=True,
        no_production_NDU_or_original196_weight_equivalence_claim=True)
    protocol_raw=jb(protocol);create(OUT/'PROTOCOL_FROZEN.json',protocol_raw)
    create(source/'PROTOCOL_FROZEN.json',protocol_raw)
    freeze=dict(protocol=pin(protocol_raw),map=pin(map_raw),source_manifest=pin(manifest_raw),prepared_index=pin(index_raw),
        whole_preparation_cpu_before_receipt=time.process_time()-CPU,whole_preparation_wall_before_receipt=time.monotonic()-START,
        scope='opaque bytes and metadata; no scientific modules imported, no provider call',
        new_Actor=0,new_LP=0,new_DP=0,inner_gzip_decodes=0)
    create(OUT/'FREEZE_RECEIPT.json',jb(freeze));print(json.dumps(freeze,sort_keys=True))
if __name__=='__main__':main()
