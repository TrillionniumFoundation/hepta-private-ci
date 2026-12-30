"""Complete saved process/source admission; no service, model or parent verifier call."""
import io
import zipfile
from pathlib import Path
import wa_contract as C
from wa_io import need, fields, pin, parse, raw_json, descriptor, SOURCE_ROOT


def same(a, b):
    from reader_io import same as inert_same
    return inert_same(a, b)


def unwrap(raw, name, store):
    value = parse(raw, allow_float=True)
    if type(value) is dict and set(value) == {'request', 'response'}: value = value['response']
    if type(value) is dict and 'content' in value:
        need(value.get('isError') is not True, 'Original successful tool envelope ' + name)
        texts = [x['text'] for x in value['content'] if type(x) is dict and x.get('type') == 'text']
        need(len(texts) == 1 and type(texts[0]) is str, 'Unique original H content text ' + name)
        text = texts[0].encode('utf8')
        # The unmodified text is the only number-bearing projection retained here.
        store.write('tool_text/' + name + '.original.json', text)
        value = parse(text, allow_float=True)
    elif type(value) is dict and type(value.get('structuredContent')) is dict:
        # No synthetic reserialization is substituted for a missing original text.
        raise ValueError('Supply original H content text, not structuredContent alone: ' + name)
    need(type(value) is dict, 'Complete original metadata object ' + name)
    return value


def lifecycle(raws, expected, receipt, prefix, store):
    fields(raws, ('request', 'start', 'status', 'logs'), 'Four complete original process records')
    v = {}
    for k, raw in raws.items():
        store.write('normal/' + prefix + '_' + k + '.original.json', raw)
        v[k] = unwrap(raw, prefix + '_' + k, store)
    request, start, status, logs = (v[k] for k in ('request', 'start', 'status', 'logs'))
    need(same(request, expected), 'Complete actual normal equals frozen literal contract: ' + prefix)
    wrapper = parse(raws['start'], allow_float=True)
    if set(wrapper) == {'request', 'response'}:
        need(same(wrapper['request'], expected), 'START request wrapper original identity')
    job = start['job']; job_id = job['id']
    need(type(job_id) is str and job_id == status['job_id'] == logs['job_id'], 'One actual job identity')
    for k in ('host', 'cwd', 'executable', 'args', 'idempotency_key'):
        need(same(job[k], expected[k]), 'Actual launch ' + k)
    need(set(job['env_keys']) == set(expected['env']) and len(job['env_keys']) == len(expected['env'])
         and job['launch_error'] is None and job['launch_state'] == 'launched'
         and start['launch']['ok'] is True and start['audit_recorded'] is True, 'Real successful launch')
    need(status['state'] == 'succeeded' and type(status['exit_code']) is int and status['exit_code'] == 0
         and all(status[k] is True for k in ('output_complete', 'output_durable',
              'terminal_publication_confirmed', 'audit_recorded'))
         and all(status[k] is False for k in ('automatic_retry', 'timed_out', 'cancelled'))
         and logs['audit_recorded'] is True, 'Normal exit, full durable publication, no retry')
    streams = {}
    for k in ('stdout', 'stderr'):
        s = logs[k]; body = bytes.fromhex(s['bytes_hex'])
        need(type(s['size']) is int and len(body) == s['size'] == s['next_offset']
             and s['offset'] == 0 and s['eof'] is True
             and status['log_bytes'][k] == {'seen': len(body), 'stored': len(body)}
             and status['log_errors'][k] is None and status['log_synced'][k] is True
             and status['log_truncated'][k] is False, 'Whole original stream bytes/EOF ' + k)
        if 'text' in s: need(body.decode('utf8') == s['text'], 'Display has identical UTF8 bytes')
        store.write('normal/' + prefix + '_' + k + '.original.bin', body); streams[k] = pin(body)
        if k == 'stdout': need(same(parse(body, allow_float=True), receipt), 'Whole stdout equals saved receipt')
    return {'job_id': job_id, 'request': pin(raws['request']), 'streams': streams,
            'complete_durable': True, 'new_dispatches': 0}


def source_zip(raw, check):
    need(pin(raw) == C.PARENT_ZIP and raw[-22:-18] == b'PK\x05\x06' and raw[-2:] == b'\0\0',
         'Exact complete frozen DS source ZIP')
    files = {}; total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(len(infos) == 765 and not z.comment, 'Frozen full source member count')
        for info in infos:
            check(); n = info.filename
            need(n not in files and not n.startswith('/') and all(x not in ('', '.', '..') for x in n.split('/'))
                 and not info.is_dir() and not info.flag_bits & 1 and info.compress_type == zipfile.ZIP_STORED
                 and info.file_size == info.compress_size <= 16 << 20, 'Exact source regular member')
            body = z.read(info); files[n] = body; total += len(body)
            need(total <= 32 << 20, 'Whole source expanded bound')
    mf_raw = files['SOURCE_MANIFEST.json']; mf = parse(mf_raw)
    need(pin(mf_raw)['sha256'] == C.PARENT_MF and set(files) == set(mf['files']) | {'SOURCE_MANIFEST.json'}
         and all(pin(files[n]) == p for n, p in mf['files'].items()), 'All original source SHA/CRC/EOF')
    return {'manifest': pin(mf_raw), 'members': len(mf['files']), 'bytes': total}


def admitted(input_data, store, check):
    """Opens two complete original archives; caller always closes both."""
    from reader_io import Archive
    from dsr_archive import SegmentedArchive
    fields(input_data, ('schema', 'parent_source_manifest_sha256', 'reader_archive',
        'reader_archive_report', 'reader_receipt', 'reader_normal_originals', 'root_admission'),
        'Finite original extraction input')
    need(input_data['schema'] == C.PROFILE + '.extract-input'
         and input_data['parent_source_manifest_sha256'] == C.PARENT_MF, 'Only bfd325, not a compatible profile')
    root_raw = descriptor(input_data['root_admission'], 4 << 20, check)
    review = parse(root_raw)
    fields(review, ('schema', 'passed', 'input_identity', 'parent_source_manifest_sha256', 'witness_path_source_manifest_sha256',
        'producer_job_id', 'reader_job_id', 'flags', 'actual_new_witness_execution'), 'Separate root actual admission')
    fields(review['flags'], C.ROOT_FLAGS, 'Every required physical-source admission')
    identity = pin(raw_json({k: v for k, v in input_data.items() if k != 'root_admission'}))['sha256']
    need(review['schema'] == C.PROFILE + '.root-actual-admission' and review['passed'] is True
         and review['input_identity'] == identity and review['parent_source_manifest_sha256'] == C.PARENT_MF
         and review['witness_path_source_manifest_sha256'] == pin((SOURCE_ROOT / 'SOURCE_MANIFEST.json').read_bytes())['sha256']
         and all(review['flags'][k] is True for k in C.ROOT_FLAGS)
         and review['actual_new_witness_execution'] is None, 'Real prior qualification; no invented future result')
    store.write('evidence/root_actual_admission.json', root_raw)
    rr_raw = descriptor(input_data['reader_receipt'], 2 << 20, check)
    rr = parse(rr_raw, allow_float=True)
    need(rr['schema'] == C.PARENT_PROFILE + '.saved-reader.receipt' and rr['passed'] is True
         and rr['error'] is None and rr['preservation_errors'] == []
         and rr['automatic_retry'] is False and rr['new_scientific_calls'] == 0,
         'Original independent DS reader succeeded')
    fields(rr['archive'], ('path', 'bytes', 'sha256', 'member_count', 'passed'), 'Exact original reader archive receipt')
    desc = input_data['reader_archive']; fields(desc, ('path', 'bytes', 'sha256'), 'Whole reader archive descriptor')
    need(desc['path'] == C.PARENT_READER_OUTPUT + '/ORIGINALS.zip' and type(desc['bytes']) is int
         and 22 <= desc['bytes'] <= (3 << 30) + (16 << 20)
         and {k: rr['archive'][k] for k in desc} == desc and rr['archive']['passed'] is True,
         'Exact fixed original reader archive, not a summary')
    report_raw = descriptor(input_data['reader_archive_report'], 128 << 20, check)
    report = parse(report_raw)
    need(input_data['reader_archive_report']['path'] == C.PARENT_READER_OUTPUT + '/ARCHIVE_REPORT.json'
         and input_data['reader_receipt']['path'] == C.PARENT_READER_OUTPUT + '/RECEIPT.json',
         'Current original reader report and receipt paths')
    ar = Archive(desc['path'], {k: desc[k] for k in ('bytes', 'sha256')}, report, check)
    producer = None
    try:
        need(type(rr['archive']['member_count']) is int and rr['archive']['member_count'] == len(ar.infos),
             'Original reader receipt whole member count')
        result_raw = ar.raw('RESULT.json'); result = parse(result_raw, allow_float=True)
        process = ar.json('PROCESS.json'); reader_input = ar.json('INPUT.original.json'); args = ar.json('REQUEST.json')
        need(result['schema'] == C.PARENT_PROFILE + '.saved-reader' and result['passed'] is True
             and result['reader_source_manifest_sha256'] == C.PARENT_MF
             and result['producer_success_required'] is True
             and result['every_original_member_SHA_CRC_EOF_checked'] is True
             and result['new_scientific_calls'] == 0, 'Complete same-source full saved result')
        need(process['passed_before_archive'] is True and process['error'] is None
             and process['preservation_errors'] == [] and process['new_scientific_calls'] == 0,
             'Reader process success and preservation')
        own = source_zip(ar.raw('producer/SOURCE_ORIGINALS.zip'), check)
        need(ar.json('SOURCE_BEFORE.json') == ar.json('SOURCE_AFTER.json') == own,
             'Whole independent reader source before and after')
        need(reader_input['producer_source_manifest_sha256'] == C.PARENT_MF
             and reader_input['schema'] == C.PARENT_PROFILE + '.saved-reader.input', 'Reader input exact source')
        fields(args, ('root', 'source_sha', 'input', 'input_sha', 'output'), 'Whole reader argv record')
        need(args['root'] == C.PARENT_SOURCE and args['source_sha'] == C.PARENT_MF
             and args['output'] == C.PARENT_READER_OUTPUT
             and args['input_sha'] == pin(ar.raw('INPUT.original.json'))['sha256'], 'Actual reader input/entry identity')
        expected = parse((SOURCE_ROOT / 'provenance/templates__SAVED_NORMAL.template.json.original').read_bytes())
        for flag, value in (('--source-sha', C.PARENT_MF), ('--input', args['input']), ('--input-sha', args['input_sha'])):
            i = expected['args'].index(flag) + 1; need(expected['args'][i] is None, 'Declared template slot'); expected['args'][i] = value
        fields(input_data['reader_normal_originals'], ('request', 'start', 'status', 'logs'), 'Original reader normal set')
        normals = {k: descriptor(d, 16 << 20, check) for k, d in input_data['reader_normal_originals'].items()}
        pnormals = {k: ar.raw('normal_envelopes/' + k + '.original.json') for k in ('request', 'start', 'status', 'logs')}
        need(sum(map(len, normals.values())) + sum(map(len, pnormals.values())) <= 12 << 20,
             'New small-path contract: eight complete original normal files total at most 12 MiB; never truncate')
        reader_life = lifecycle(normals, expected, rr, 'reader', store)
        need(reader_life['job_id'] == review['reader_job_id'], 'Same root-admitted reader job')
        producer_receipt_raw = ar.raw('producer/RECEIPT.original.json')
        pr = parse(producer_receipt_raw, allow_float=True); pa = reader_input['producer_archive']
        need(pr['schema'] == C.PARENT_PROFILE + '.receipt' and pr['passed'] is True and pr['error'] is None
             and pr['preservation_errors'] == [] and pr['source_manifest_sha256'] == C.PARENT_MF
             and same(result['original_archive'], pa) and same({k: pr['archive'][k] for k in pa}, pa),
             'Same complete successful producer, never a failed prefix')
        producer = SegmentedArchive(pa['path'], pa, ar.json('producer/ARCHIVE_REPORT.original.json'), check)
        binding_raw = producer.raw('BINDING.original.json'); binding = parse(binding_raw, allow_float=True)
        binding_sha = pin(binding_raw)['sha256']; qargs = producer.json('REQUEST.json')
        fields(qargs, ('root', 'source_sha', 'binding', 'binding_sha', 'output'), 'Exact producer argv record')
        need(qargs['root'] == C.PARENT_SOURCE and qargs['output'] == C.PARENT_OUTPUT
             and qargs['source_sha'] == binding['source_manifest_sha256'] == C.PARENT_MF
             and qargs['binding_sha'] == binding_sha == pr['binding_sha256']
             and producer.manifest['source_manifest_sha256'] == C.PARENT_MF
             and producer.manifest['binding_sha256'] == binding_sha, 'Original two-part/source/binding identities')
        pexpected = dict(binding['normal_contract'], args=['-I', '-B', '-u', C.PARENT_SOURCE + '/source/ds_run.py',
            '--root', C.PARENT_SOURCE, '--source-sha', C.PARENT_MF, '--binding', qargs['binding'],
            '--binding-sha', binding_sha, '--output', C.PARENT_OUTPUT])
        producer_life = lifecycle(pnormals, pexpected, pr, 'producer', store)
        need(producer_life['job_id'] == review['producer_job_id'], 'Same root-admitted producer job')
        p_result_raw = producer.raw('RESULT.json'); pres = parse(p_result_raw, allow_float=True)
        pp = producer.json('PROCESS.json')
        need(pres['schema'] == C.PARENT_PROFILE + '.result' and pres['completed'] is True
             and pres['source_manifest_sha256'] == C.PARENT_MF and pp['passed_before_archive'] is True
             and pp['error'] is None and pp['preservation_errors'] == [], 'Completed same original graph')
        need(pres['starting_W'] == C.FIXED_W and pres['fixed_head_sha256'] == C.FIXED_HEAD_SHA
             and producer.hashes['owners/000.START_W.f32le'] == C.FIXED_W
             and {k: pres['fixed_W'][k] for k in ('bytes', 'sha256')} == C.FIXED_W
             and all(type(pres[k]) is int and pres[k] == 0 for k in ('proposal_count', 'accepted_updates',
                 'shared_W_VJP', 'joint_reverse_calls', 'new_foundation_calls', 'fixed_head_parameter_updates'))
             and pres['offline_oracle_not_online_inference'] is True
             and pres['continuous_simplex_optimum_claimed'] is False, 'Frozen actual owner and original forward-only scope')
        need(producer.json('SOURCE_BEFORE.json')['own'] == producer.json('SOURCE_AFTER.json')['own'] == own
             and result['source']['own'] == own, 'Producer and original reader join the same complete source')
        need(sum(map(len, (pnormals['request'], p_result_raw, producer_receipt_raw, result_raw, root_raw))) <= 16 << 20,
             'Five unchanged gate prerequisite originals aggregate at most 16 MiB')
        # The full physical/codec/source audit was done by the admitted independent reader.
        # This new route rechecks the whole bytes and only the selected scalar graph below.
        for name, raw in (('producer_normal', pnormals['request']), ('producer_result', p_result_raw),
                          ('producer_receipt', producer_receipt_raw), ('independent_reader_result', result_raw)):
            need(len(raw) <= 16 << 20, 'Gate prerequisite original cap')
            store.write('evidence/' + name + '.json', raw)
        summary = {'schema': C.PROFILE + '.source-admission', 'parent_source_manifest_sha256': C.PARENT_MF,
            'source': own, 'producer_archive': pa, 'reader_archive': desc,
            'producer_lifecycle': producer_life, 'reader_lifecycle': reader_life,
            'producer_binding_sha256': binding_sha, 'root_actual_admission': pin(root_raw),
            'whole_both_archives_SHA_CRC_EOF_here': True,
            'physical_codec_math_verification_reexecuted_here': False,
            'physical_qualification_inherited_from_exact_successful_reader': True}
        return ar, producer, binding_sha, pres, summary
    except BaseException:
        if producer is not None: producer.close()
        ar.close(); raise

