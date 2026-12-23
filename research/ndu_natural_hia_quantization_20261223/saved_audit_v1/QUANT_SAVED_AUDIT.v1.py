"""One independent audit of saved exact observations. Never imports the producer."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

BASE = Path('/home/qian-qi/.local/state/hepta-output-portfolio-54bd')
PREP = BASE / 'content_pairing_source_drafts_v1'
ORIGINAL = BASE / 'policy_quantization_qualification_first_a7864264'
SOURCE = BASE / 'policy_quantization_source_v1/research/ndu_natural_hia_quantization_20261223'
OUTPUT = BASE / 'policy_quantization_independent_audit_v1'
JOB = '1a2a44a146e-d253-1512d'
RUNNER = 'a78642645effd3185b971fb8dc3aa9b9b033b44f486bf6e7916be8c9f1e34f43'
OLD = 'b5f856430ffbe253da5530ea499ddad1820463833792ce02b33fd38b86ca94f2'
PINS = {
 'QUANT_SAVED_AUDIT_IO.v1.py': (9056,'a71c113adb0ae2f58b71161875bc436c69d50fa055193dbe3c2efbfbe3567d9c'),
 'QUANT_SAVED_AUDIT_MATH.v1.py': (13211,'b633aa6821dc2063201c730e66f53b796b2a615ea274e35f5421e44a06e3d25a'),
 'QUANT_SAVED_AUDIT_PROTOCOL.v1.json': (1265,'941a029ea04d9749c9386bcd902b7d721231a1dff9e29e8f3089260723115855'),
 'QUANT_NATIVE_STATUS_TOOL_ORIGINAL.v1.json': (730,'7a81d539bc13fa608771dd178ebc072730bfa81c72b7ed1c76038ae76ebccd05'),
 'QUANT_NATIVE_LOG_TOOL_ORIGINAL.v1.json': (3241,'f8e61e57113cb945d3d37e86d639a639d7dcd32f95711c3f20a3b3bb777faaf9')}
ORIGINAL_PINS = {
 'ORIGINALS.private.zip': (94485,'bba4b947ac698889f5cf0a3917f004ecbb62cbdf371f77542c9d529ec0a32b92'),
 'TERMINAL.json': (910,'e8c7bc53cd89b16849b9b13531e0d24a584d6ab251e98523caf9f773b5b76f47'),
 'OUTPUT_MANIFEST.json': (53212,'328e536cf9a24e79f4cb7e8b333eba5b0a8309e6844796093009469671c454d5'),
 'QUALIFICATION_CONTENT.json': (16718,'a3ca1187f01f2aff8f32d708ab5202d1e614504a6ce45c33e9ef98cb06e5db83')}
IO_NAME = 'QUANT_SAVED_AUDIT_IO.v1.py'


def load_own(name, module_name):
    path = PREP / name
    if path.resolve() != path or path.is_symlink():
        raise ValueError('Canonical own audit module')
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != PINS[name]:
        raise ValueError('Own module pin mismatch')
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def native_evidence(io, store, status_raw, logs_raw, terminal):
    status = io.json_load(status_raw)
    logs = io.json_load(logs_raw)
    io.need(status['job_id']==JOB and status['state']=='succeeded' and
            type(status['exit_code']) is int and status['exit_code']==0 and
            status['cancelled'] is False and status['timed_out'] is False and
            status['automatic_retry'] is False and status['output_complete'] is True and
            status['output_durable'] is True and status['terminal_publication_confirmed'] is True,
            'Actual original native completion')
    io.need(logs['job_id']==JOB, 'Original native log job identity')
    for kind, size in (('stdout',952),('stderr',0)):
        item = logs[kind]
        raw = bytes.fromhex(item['bytes_hex'])
        io.need(item['offset']==0 and item['next_offset']==item['size']==size and
                item['eof'] is True and len(raw)==size and
                raw.decode('utf-8')==item['text'], 'Complete exact original native stream')
        io.same(status['log_bytes'][kind], {'seen':size,'stored':size}, 'Original log size')
        io.need(status['log_errors'][kind] is None and status['log_synced'][kind] is True
                and status['log_truncated'][kind] is False, 'Untruncated synced native log record')
        store.put(f'original_native/{kind}.original',raw)
        if kind=='stdout':
            io.same(io.json_load(raw),terminal,'Original stdout equals terminal content')
    return {'job_id':JOB,'exit_code':0,'stdout_bytes':952,'stderr_bytes':0,
            'provider_read_records_preserved':True,'native_process_reexecuted':False}


def verify():
    io = load_own(IO_NAME, 'saved_quant_io')
    io.need(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.flags.optimize==0,
            'Use isolated -I -B with no optimizer')
    io.need(OUTPUT != ORIGINAL and not OUTPUT.is_relative_to(ORIGINAL), 'Audit outside original root')
    store = io.Store(OUTPUT)
    started = time.monotonic_ns()
    inputs = {}
    try:
        own = {}
        for name,pin in PINS.items():
            raw, seen = io.read(PREP/name)
            io.same(io.identity(raw),dict(bytes=pin[0],sha256=pin[1]),'Pinned own input')
            inputs[str(PREP/name)]=seen
            own[name]=raw
            store.put('audit_source/'+name,raw)
        raw, seen = io.read(Path(__file__).absolute())
        inputs[str(Path(__file__).absolute())]=seen
        store.put('audit_source/'+Path(__file__).name,raw)
        maths = load_own('QUANT_SAVED_AUDIT_MATH.v1.py','saved_quant_math')
        fixed = {}
        for name,pin in ORIGINAL_PINS.items():
            raw, seen = io.read(ORIGINAL/name)
            io.same(io.identity(raw),dict(bytes=pin[0],sha256=pin[1]),'External original pin')
            fixed[name]=raw
            inputs[str(ORIGINAL/name)]=seen
        store.put('original_archive/ORIGINALS.private.zip',fixed['ORIGINALS.private.zip'])
        store.put('original_archive/TERMINAL.json',fixed['TERMINAL.json'])
        words=io.unzip(fixed['ORIGINALS.private.zip'])
        io.need(len(words)==174 and sum(map(len,words.values()))==237304,
                'Entire 174-member 237304-byte original archive')
        manifest=io.json_load(words['OUTPUT_MANIFEST.json'])
        io.need(set(manifest)=={'schema','files','raw_bytes','file_count','write_attempts'}
                and manifest['schema']=='integer-policy-qualification-output-files-v1'
                and manifest['file_count']==173 and manifest['raw_bytes']==184092,
                'Original complete file manifest schema')
        expected=dict(manifest['files'])
        io.need(set(expected)==set(words)-{'OUTPUT_MANIFEST.json'},'Exact closed manifest namespace')
        io.same({n:io.identity(words[n]) for n in expected},expected,'Every original member SHA')
        io.same(manifest['write_attempts'],
                {n:dict(intended=pin,created=True,durable=True) for n,pin in expected.items()},
                'Original successful write-attempt records')
        for name,raw in words.items():
            current,seen=io.read(ORIGINAL/name)
            io.need(current==raw,'Every raw original equals its immutable ZIP member')
            inputs[str(ORIGINAL/name)]=seen
            store.put('original_members/'+name,raw)
        for name in ('OUTPUT_MANIFEST.json','QUALIFICATION_CONTENT.json'):
            io.need(words[name]==fixed[name],'Externally pinned internal metadata bytes')
        terminal=io.json_load(fixed['TERMINAL.json'])
        io.same(terminal,{
          'actual_native_exit0_and_full_native_stdout_stderr_required':True,
          'candidate_manifest_sha256':OLD,'case_groups_completed':12,
          'failure_override':'FINALIZATION_FAILURE.json','finalization_complete':True,
          'no_automatic_retry':True,'passed':True,'runner_manifest_sha256':RUNNER,
          'schema':'integer-policy-arithmetic-terminal-v1',
          'self_archive_excludes_own_terminal_and_native_process_observations':True,
          'originals':{'archive':dict(name='ORIGINALS.private.zip',**io.identity(fixed['ORIGINALS.private.zip'])),
                       'complete_raw_namespace_rechecked':True,'files':174,
                       'fsync_CRC_and_every_member_SHA':True,
                       'manifest':dict(name='OUTPUT_MANIFEST.json',**io.identity(words['OUTPUT_MANIFEST.json'])),
                       'raw_bytes':237304}},'Complete original terminal')
        native=native_evidence(io,store,own['QUANT_NATIVE_STATUS_TOOL_ORIGINAL.v1.json'],
                              own['QUANT_NATIVE_LOG_TOOL_ORIGINAL.v1.json'],terminal)
        runner=io.json_load(words['source/RUNNER_SOURCE_MANIFEST.json'])
        io.need(io.identity(words['source/RUNNER_SOURCE_MANIFEST.json'])['sha256']==RUNNER and
                runner['schema']=='integer-policy-qualification-runner-source-v1' and
                runner['candidate_manifest_sha256']==OLD and len(runner['files'])==8,
                'Frozen complete runner source closure')
        source_pins=dict(runner['files'])
        source_pins['RUNNER_SOURCE_MANIFEST.json']=io.identity(words['source/RUNNER_SOURCE_MANIFEST.json'])
        before=io.json_load(words['SOURCE_IDENTITIES_BEFORE.json'])
        after=io.json_load(words['SOURCE_IDENTITIES_AFTER.json'])
        io.same(before,after,'Original before/after source observations')
        io.need(set(before)==set(source_pins),'Every one of nine original sources')
        for name,pin in source_pins.items():
            raw=words['source/'+name]
            io.same(io.identity(raw),pin,'Saved source bytes')
            io.need(set(before[name])=={'bytes','sha256','stat'} and
                    before[name]['stat'][4]==pin['bytes'] and len(before[name]['stat'])==7 and
                    all(type(v) is int for v in before[name]['stat']), 'Original source stat record')
            io.same({k:before[name][k] for k in ('bytes','sha256')},pin,'Original source pin')
            current,seen=io.read(SOURCE/name)
            io.need(current==raw,'Current pinned source equals full original source snapshot')
            inputs[str(SOURCE/name)]=seen
        old=io.json_load(words['source/SOURCE_MANIFEST.json'])
        io.need(io.identity(words['source/SOURCE_MANIFEST.json'])['sha256']==OLD and
                old['schema']=='fixed-model-hia-integer-count-source-v1' and
                set(old['files'])=={'DERIVATION_ZH.md','DISPLAY_TABLE.json',
                                   'QUALIFICATION_PROTOCOL.json','integer_policy.py'},
                'Original four-file candidate closure')
        io.need(all(pin==source_pins[n] for n,pin in old['files'].items()),
                'All four inherited sources unchanged')
        request=io.json_load(words['REQUEST.json'])
        io.same(request,{'argv':[str(SOURCE/'qualify_integer_policy.py'),'--output',str(ORIGINAL),
                                 '--runner-manifest-sha256',RUNNER],
                         'automatic_retry':False,'candidate_manifest_sha256':OLD,
                         'model_or_kernel_inputs':False,'native_HIA_executed':False,
                         'runner_manifest_sha256':RUNNER,'schema':'integer-policy-arithmetic-request-v1'},
                'Exact original request and no rerun')
        content=io.json_load(words['QUALIFICATION_CONTENT.json'])
        fields={'case_groups_completed':12,'failures':[],'finalization_pending':True,
                'model_or_kernel_or_optimizer_or_RNG_or_HIA_executed':False,
                'original_four_sources_unchanged':True,'passed':False,
                'row_counts_completed':list(maths.COUNTS),'runner_manifest_sha256':RUNNER,
                'schema':'integer-policy-arithmetic-content-v1','source_manifest_sha256':OLD,
                'transcendental_bounds_evaluated':False,'verification_passed':True}
        io.need(set(content)==set(fields)|{'groups','elapsed_nanoseconds_before_pack'},
                'Exact original content schema')
        io.same({k:content[k] for k in fields},fields,'Original pending/final result distinction')
        io.need(type(content['elapsed_nanoseconds_before_pack']) is int and
                content['elapsed_nanoseconds_before_pack']>=0,'Original elapsed record')
        current_namespace=io.inventory(ORIGINAL)
        io.need('FINALIZATION_FAILURE.json' not in current_namespace,'No producer failure override')
        original_names=set(words)|{'ORIGINALS.private.zip','TERMINAL.json'}
        extra=set(current_namespace)-original_names
        for name in sorted(extra):
            raw,seen=io.read(ORIGINAL/name)
            inputs[str(ORIGINAL/name)]=seen
            store.put('postproducer_raw_additions/'+name,raw)
        store.json('ORIGINAL_CURRENT_NAMESPACE.private.json',
                   {'files':current_namespace,'closed_producer_namespace':sorted(original_names),
                    'postproducer_additions':sorted(extra),
                    'scope':'Later additions are preserved separately, not attributed to producer.'})
        store.json('INPUT_IDENTITIES_BEFORE.private.json',inputs)
        audit=maths.Auditor(words,io,store)
        arithmetic=audit.all_rows()
        fixed_names={'REQUEST.json','SOURCE_IDENTITIES_BEFORE.json','SOURCE_IDENTITIES_AFTER.json',
                     'QUALIFICATION_CONTENT.json','OUTPUT_MANIFEST.json'}
        io.need(set(words)==audit.used|fixed_names|{'source/'+n for n in source_pins},
                'Every original member belongs to a checked role')
        after_inputs={}
        for path,before_seen in inputs.items():
            _,seen=io.read(path)
            io.same(seen,before_seen,'Every input unchanged after saved arithmetic')
            after_inputs[path]=seen
        io.same(io.inventory(ORIGINAL),current_namespace,'Entire raw original namespace unchanged')
        store.json('INPUT_IDENTITIES_AFTER.private.json',after_inputs)
        scope=[
          'No producer candidate, qualification, model, RNG, LP, HIA or training executed.',
          'All numeric observations independently checked by exact rational identities.',
          '29 exception traces and historical source-stat/fsync records are not reexecuted.',
          'Fixed-kernel, common-STOP and conditionally uniform-rank assumptions remain external.',
          'Authored after original PASS was known; this is not a pre-outcome scientific freeze.']
        summary={'schema':'saved-integer-policy-independent-audit-v1','passed':False,
                 'verification_passed':True,'finalization_pending':True,
                 'original_archive':io.identity(fixed['ORIGINALS.private.zip']),
                 'original_members':174,'original_raw_bytes':237304,'source_files':9,
                 'arithmetic':arithmetic,'original_native':native,'scope':scope,
                 'elapsed_nanoseconds_before_pack':time.monotonic_ns()-started}
        store.json('AUDIT_RESULT.private.json',summary)
        store.json('WRITE_ATTEMPTS.private.json',store.attempts.copy())
        archive=store.package()
        final={'schema':'saved-integer-policy-independent-audit-terminal-v1','passed':True,
               'verification_passed':True,'finalization_complete':True,'archive':archive,
               'source_manifest_sha256':RUNNER,'original_archive_sha256':ORIGINAL_PINS['ORIGINALS.private.zip'][1],
               'arithmetic':arithmetic,'failure_override':'AUDIT_FAILURE.private.json',
               'new_native_process_exit_and_complete_logs_required':True}
        store.json('AUDIT_TERMINAL.private.json',final)
        print(json.dumps(final,sort_keys=True))
        return 0
    except BaseException as error:
        full=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
                   max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        try:
            store.put('AUDIT_FAILURE.original.txt',full.encode('utf-8'))
            store.json('AUDIT_FAILURE.private.json',
                       {'passed':False,'exception_type':type(error).__name__,
                        'automatic_retry':False,'partial_namespace':io.inventory(OUTPUT),
                        'write_attempts':store.attempts})
        finally:
            sys.stderr.write(full)
        return 1


if __name__=='__main__':
    raise SystemExit(verify())
