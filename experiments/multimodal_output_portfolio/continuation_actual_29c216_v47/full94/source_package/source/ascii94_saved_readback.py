"""Full existing originals, native ledger and actual output-law causal joins."""
from pathlib import Path
import hashlib
import json
import zipfile
import gh_contract as OLD
import gh_io as io
import ascii94_contract as R
import ascii94_sources as sources
from tl_saved_io import full_pin, refs


def readback(root, source_sha, binding, writer, check, before):
    from ascii94_saved_main import Main
    from ascii94_saved_node import Node
    from ascii94_saved_graph import audit_store
    from ascii94_normal import request as normal_request
    from hl_admission import normal
    from hl_io import unwrap_tool
    from hl_retention import RetainedView
    from mm4_typed import GraphView
    import gain_dense as dense
    required = {'schema', 'source_manifest_sha256', 'normal', 'output_root',
                'run_binding', 'receipt', 'archive_report', 'archive'}
    check('reader_binding', type(binding) is dict and set(binding) == required
        and binding['schema'] == 'ndu.ascii94.saved-input.v1'
        and binding['source_manifest_sha256'] == source_sha, {})
    def original(name, pin, cap=R.META_CAP):
        raw = sources.descriptor(pin, cap); writer.raw(name + '.original.json', raw)
        return raw
    rb = binding['run_binding']; rbind = sources.parse(original('RUN_BINDING', rb))
    n = binding['normal']
    check('full_normal_input_shape', set(n) == {'job_id', 'request', 'start', 'status',
        'logs', 'representation', 'start_representation'}, {})
    request = sources.parse(original('NORMAL_REQUEST', n['request']))
    start = sources.parse(original('NORMAL_START', n['start']))
    if n['start_representation'] == 'tool-envelope': start = unwrap_tool(start)
    elif n['start_representation'] != 'flat-json': raise ValueError('Explicit START representation')
    proof = normal(original('NORMAL_STATUS', n['status']), original('NORMAL_LOGS', n['logs']),
                   n['job_id'], representation=n['representation'])
    job = start.get('job') if type(start) is dict else None
    out = Path(binding['output_root'])
    check('actual_new_normal_request', request == normal_request(root, source_sha, rb, rbind)
        and rbind['source_manifest_sha256'] == source_sha and rbind['normal_key'] == R.KEY
        and rbind['output_root'] == str(out) and rbind['resources'] == R.resources(), {})
    check('canonical_started_job_identity', type(job) is dict and job.get('id') == n['job_id']
        and job.get('launch_state') == 'launched' and job.get('launch_error') is None
        and all(job.get(k) == request[k] for k in ('host', 'executable', 'args', 'cwd', 'idempotency_key'))
        and type(job.get('request_digest')) is str and len(job['request_digest']) == 64, {})
    for name in ('stdout', 'stderr'):
        check('full_normal_stream', len(proof['streams'][name]['raw']) <= R.META_CAP, {'stream': name})
        writer.raw('NORMAL_' + name + '.original', proof['streams'][name]['raw'])
    receipt = sources.parse(original('RECEIPT', binding['receipt'], 2 << 20))
    report = sources.parse(original('ARCHIVE_REPORT', binding['archive_report'], OLD.ARCHIVE_REPORT_CAP))
    check('complete_stdout_and_actual_close', sources.parse(proof['streams']['stdout']['raw']) == receipt
        and receipt['schema'] == 'ndu.ascii94.receipt.v1' and receipt['passed'] is True
        and receipt['source_manifest_sha256'] == source_sha and receipt['binding_sha256'] == rb['sha256']
        and receipt['error'] is None and not receipt['preservation_errors']
        and receipt['attempted_bias_proposals'] == 1 and receipt['external_model_adoption'] is False
        and receipt['completed_node_lanes'] == 72
        and binding['receipt']['path'] == str(out / 'RECEIPT.json')
        and binding['archive_report']['path'] == str(out / 'ARCHIVE_REPORT.json'),
        {'stderr_original_bytes': len(proof['streams']['stderr']['raw']), 'stderr_not_discarded': True})
    arc = binding['archive']
    check('whole_original_archive', arc == {k: report[k] for k in ('path', 'bytes', 'sha256')}
        and arc['path'] == str(out / 'ORIGINALS.zip')
        and full_pin(arc['path'], OLD.ARCHIVE_CAP) == {k: arc[k] for k in ('bytes', 'sha256')}
        and report['passed'] is True and report['full_member_sha_and_eof_crc_checked'] is True
        and receipt['archive'] == {k: report[k] for k in ('path', 'bytes', 'sha256', 'member_count', 'passed')}, {})
    actual = io.inventory(out / 'run', file_cap=OLD.FILE_CAP, count_cap=OLD.MAX_FILES + 768,
                          total_cap=OLD.EVIDENCE_CAP + OLD.RUN_META_CAP)
    check('complete_disk_archive_inventory', actual == report['members']
        and len(actual) == report['member_count'], {'members': len(actual)})
    with zipfile.ZipFile(arc['path']) as z:
        infos = z.infolist(); names = [x.filename for x in infos]
        check('full_archive_namespace', names == list(actual) and len(set(names)) == len(names)
            and all(not x.is_dir() and not x.flag_bits & 1 and io.relative(x.filename) == x.filename for x in infos), {})
        for name, pin in actual.items():
            check.guard(); h = hashlib.sha256(); size = 0
            with z.open(name) as f:
                while True:
                    raw = f.read(1 << 20)
                    if not raw: break
                    size += len(raw); h.update(raw)
                    if size > OLD.FILE_CAP: raise ValueError('Full archive member size gate')
            if {'bytes': size, 'sha256': h.hexdigest()} != pin:
                raise ValueError('Full original archive member: ' + name)
    check('all_member_SHA_CRC_EOF', True, {'members': len(actual)})
    run=out/'run';rid=rb['sha256']
    result=io.read_json(run/'RESULT.json',R.RUN_META_CAP,actual['RESULT.json'])
    state=io.read_json(run/'COMPLETE_LANE_STATE.json',R.RUN_META_CAP,actual['COMPLETE_LANE_STATE.json'])
    completed=state['completed'];expected_keys={(ep,r,n,s) for ep in R.ENDPOINTS for r in range(2)
                                             for n in range(9) for s in ('generate','score')}
    check('all72_original_closed_lane_inventory',state['run_identity']==rid and state['active'] is None
        and len(completed)==72 and {tuple(x[0]) for x in completed}==expected_keys
        and len(state['started'])==72 and {tuple(x) for x in state['started']}==expected_keys
        and state['hard_caps']==[24<<30,23<<30,200000]
        and state['reserved_disk_bytes']<=24<<30 and state['reserved_raw_bytes']<=23<<30
        and state['reserved_files']<=200000,{})
    relations=Main(check,rid)
    main=audit_store(run,actual['evidence/INDEX.json'],rid,actual,expected_endpoints=('before','after'),
        entry_cap=16384,dense_cap=512,stencil_cap=16,consumer=relations,check=check)
    lanes={};projection_bytes=0;lane_files=set();totals=dict(main['typed_totals']);captures=len(main['entry_map'])
    for key0,desc in completed:
        check.guard();key=tuple(key0);endpoint,row,number,stage=key
        name='%s_r%d_n%02d_%s'%key;prefix='node_lanes/'+name+'/'
        root_lane=run/'node_lanes'/name
        namespace={name[len(prefix):]:pin for name,pin in actual.items() if name.startswith(prefix)}
        lane_files.update(prefix+name for name in namespace)
        check('exact_original_node_path_and_closed_descriptor',tuple(desc['key'])==key
            and desc['evidence_root']==str(root_lane/'evidence')
            and desc['close_original']['path']==str(root_lane/'CLOSE.original.json')
            and namespace['CLOSE.original.json']=={k:desc['close_original'][k] for k in ('bytes','sha256')}
            and namespace['evidence/INDEX.json']=={k:desc['index'][k] for k in ('bytes','sha256')}
            and desc['index']['name']=='INDEX.json' and desc['stencil_catalog']==0
            and desc['full_typed_readback_passed'] is desc['distinct_logical_calls_not_merged'] is True,{})
        consumer=Node(check,desc['run_identity'],key)
        audit=audit_store(root_lane,namespace['evidence/INDEX.json'],desc['run_identity'],namespace,
            expected_endpoints=(endpoint,) if stage=='generate' else (),
            entry_cap=1024 if stage=='generate' else 128,dense_cap=256,stencil_cap=0,
            consumer=consumer,check=check)
        closed=io.read_json(root_lane/'CLOSE.original.json',8<<20,namespace['CLOSE.original.json'])
        index=audit['index']
        check('complete_original_node_close_return',closed['index']==desc['index']
            and closed['full_readback']==index['complete_readback']
            and closed['raw_unique_bytes']==index['raw_unique_bytes']
            and desc['captures']==len(index['entries']) and desc['dense_catalog']==len(index['dense_tuples'])
            and desc['complete_original_return_counts']==index['return_counts']
            and set(namespace)=={name for name in namespace if name.startswith('evidence/')}|{'CLOSE.original.json'}, {})
        value=consumer.generation() if stage=='generate' else consumer.scoring()
        if stage=='generate':
            check('exact_pre_target_node_readback_ACK',consumer.ref(desc['pre_target_page_receipt'],
                'tl.pre_target_full_readback')['passed'] is True,{})
        elif desc['pre_target_page_receipt'] is not None:raise ValueError('Score lane has no fabricated pretarget ACK')
        value['closed_original_record']=desc;lanes[key]=value
        projection_bytes+=value['projection_bytes']
        if projection_bytes>512<<20:raise ValueError('All saved-node semantic projection byte budget')
        captures+=len(index['entries'])
        for k in totals:totals[k]+=audit['typed_totals'][k]
        del audit,index,consumer
    check('no_unbound_node_namespace',lane_files=={name for name in actual if name.startswith('node_lanes/')},{})
    semantic=relations.finish(result,lanes)
    closed=io.read_json(run/'RETENTION_CLOSE.json',R.RUN_META_CAP,actual['RETENTION_CLOSE.json'])
    check('complete_original_main_close',closed['index']==dict(name='INDEX.json',**actual['evidence/INDEX.json'])
        and closed['full_readback']==main['index']['complete_readback']
        and closed['raw_unique_bytes']==main['index']['raw_unique_bytes'],{})
    process=io.read_json(run/'PROCESS.json',R.RUN_META_CAP,actual['PROCESS.json'])
    admission=io.read_json(run/'ADMISSION.json',R.RUN_META_CAP,actual['ADMISSION.json'])
    from ascii94_admission import input_identity
    check('original_full94_process_and_source',process['passed_before_archive'] is True
        and process['error'] is None and not process['preservation_errors'] and process['work_expired'] is False
        and process['source_manifest_sha256']==source_sha and process['binding_sha256']==rid
        and process['native_complete'] is process['all72_lanes_complete'] is True
        and process['native_commands']==[26] and process['native_contexts']==[16] and process['caps']==R.resources()
        and admission['input_identity']==input_identity(rbind)
        and io.read_json(run/'SOURCE_BEFORE.json',R.RUN_META_CAP)==json.loads(io.json_bytes(before))
        and io.read_json(run/'SOURCE_AFTER.json',R.RUN_META_CAP)['own']==before['own']
        and sources.read(run/'BINDING.original.json')==sources.descriptor(rb)
        and receipt['wall_seconds']<=R.TOTAL_WALL and receipt['closing_seconds']<=R.CLOSE_WALL
        and receipt['accepted_local']==result['comparison']['accepted_local']
        and receipt['decision']==result['comparison']['decision'],{})
    summary={'schema':'ndu.ascii94.complete-saved-readback.v1','passed':True,
        'source_manifest_sha256':source_sha,'normal_job':n['job_id'],'archive':arc,
        'archive_members':len(actual),'logical_captures':captures,'typed_totals':totals,
        'complete_original_stores':73,'saved_node_projection_bytes':projection_bytes,
        'causal_join':semantic,'full_main_readback_pages':main['pages'],
        'model_codec_native_CE_or_VJP_reexecution':0,
        'scope':'Complete original bytes/typed aliases and bounded saved finite relations, not a new science run.'}
    writer.json('FULL_READBACK_RETURN.json',summary)
    writer.json('SCIENTIFIC_RESULT.original_projection.json',result)
    return summary
