#!/usr/bin/env python3
"""Independent saved-byte and Fraction verification of the fixed 056de8 actual.

This file never imports ce_*, parent code, a model, a root solver or a verifier.
Parent mathematical enclosures are inherited ONLY through the two exact root
admissions.  Arithmetic below checks the NEW finite saved-algebra record.
All inputs are read-only.  Only --report, outside all input roots, is created.
"""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import stat
import sys
import time
import traceback

ROOT = Path('/workspace/library-files/hepta_private_ci_29c216_restored/q4_candidate_enclosure_local_v1r1')
MF = '056de8f4aeb01cd9fb387f669e942e2aac916a0431060b572a739bf946d1c4e7'
INPUT = '5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901'
PARENT_MF = {'q4': 'b6ba37f08d554553628e75f5891822a171c7938b3ca1d504176773fd7af5676e',
             'oracle': '72cf520e49bdc6e67238fb0134ab892c9ed3d4070c4dce544ab8a013cb31851a'}
ADMISSIONS = {
    'q4': {'bytes': 3434, 'sha256': '13a8d22e8ee85fb559efb65abe4b73b09e313af35d9c1f868c16956d2d63fdd3'},
    'oracle': {'bytes': 21410, 'sha256': 'c28462575cbb234c9342f1bb1985c551e1697e9529a77d2993b3b576b949a1f7'}}
PARENT_ROOT = {'q4': ROOT.parent/'q4_control_gradient_v1r1',
               'oracle': ROOT.parent/'q128_oracle_local_v1'}
OWNER = '01376d5b916d430ee3a279d2e3403454514c9264af818353a27eb1ce580a7885'
ENABLED = ['VALUE', 'SEGMENT_D1', 'TAYLOR_J2_J3', 'CENTERED_FD']
CHECKS = []
READSET = {}


def require(test, label):
    if test is not True:
        raise AssertionError(label)
    CHECKS.append(label)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if type(a) in (list, tuple):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def equal(a, b, label):
    require(same(a, b), label)


def keys(x, expected, label):
    require(type(x) is dict and set(x) == set(expected), label)


def integer(x, lower, upper, label):
    require(type(x) is int and lower <= x <= upper, label)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink]


def read(path, cap=64*1024*1024):
    path = Path(path)
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and not path.is_symlink(), 'regular:'+str(path))
    require(st.st_size <= cap and st.st_nlink == 1, 'read-cap-and-link:'+str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        equal(token(os.fstat(fd)), token(st), 'opened-token:'+str(path))
        with os.fdopen(fd, 'rb', closefd=False) as f:
            raw = f.read(cap+1)
            require(f.read(1) == b'', 'EOF:'+str(path))
        equal(len(raw), st.st_size, 'length:'+str(path))
        equal(token(os.fstat(fd)), token(st), 'after-fd-token:'+str(path))
    finally:
        os.close(fd)
    equal(token(path.lstat()), token(st), 'after-path-token:'+str(path))
    record = {'pin': pin(raw), 'token': token(st)}
    if str(path) in READSET:
        equal(record, READSET[str(path)], 'repeat-identical:'+str(path))
    else:
        READSET[str(path)] = record
    return raw


def pairs(rows):
    d = {}
    for k, v in rows:
        if k in d:
            raise ValueError('duplicate JSON key '+k)
        d[k] = v
    return d


def reject_constant(s):
    raise ValueError('nonfinite JSON '+s)


def parse(raw, allow_metadata_float=False):
    def number(s):
        if not allow_metadata_float:
            raise ValueError('float outside tool metadata')
        value = float(s)
        if not math.isfinite(value):
            raise ValueError('nonfinite metadata float')
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_float=number,
                      parse_constant=reject_constant)


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False)+'\n').encode()


def names(root):
    found, dirs = set(), set()
    for p in root.rglob('*'):
        require(not p.is_symlink(), 'namespace-no-symlink:'+str(p))
        if p.is_file():
            found.add(p.relative_to(root).as_posix())
        else:
            require(p.is_dir(), 'namespace-no-special:'+str(p))
            dirs.add(p.relative_to(root).as_posix())
    return found, dirs


def expected_parent_names():
    out = set()
    for kind in ('q4', 'oracle'):
        out.add(kind+'/ROOT_COMPLETE_ACTUAL.json')
        for role in ('producer', 'reader'):
            for name in ('OUTPUT_MANIFEST.json', 'RECEIPT.json', 'PROCESS.json',
                         'RESULT.json' if kind == 'q4' else 'SUMMARY.json'):
                out.add(kind+'/'+role+'_v1/'+name)
    out.update('q4/producer_v1/'+name for name in
               ['FIXED_INPUTS.original.json', 'MATH_INDEX.json', 'Q4.MOMENT.json', 'Q4.REVERSE.json']
               + ['P%02d.OWN.json'%i for i in range(13)])
    out.update('oracle/producer_v1/math/'+name for name in
               ['INPUT.original.json', 'RESULT.json']
               + ['cases/p%02d_d%d.json'%(i,d) for i in range(13) for d in range(3)]
               + ['cases/s_d%d_e%d.json'%(d,n) for d in range(3) for n in (64,128)])
    require(len(out) == 82, 'independent-82-name-definition')
    return out


def metadata():
    out, source = ROOT/'actual', ROOT/'source_verified'
    mfraw = read(source/'SOURCE_MANIFEST.json')
    equal(pin(mfraw), {'bytes': 5354, 'sha256': MF}, 'fixed-final-source-MF')
    mf = parse(mfraw)
    equal(mf['schema'], 'ndu.q4.candidate-source.v1r1', 'source-schema')
    equal(mf['actual'], None, 'source-actual-remains-null')
    equal(mf['author_approved'], False, 'source-author-flag-remains-false')
    sourcepins = dict(mf['files'], **{'SOURCE_MANIFEST.json': pin(mfraw)})
    equal(len(sourcepins), 37, 'all-37-source')
    snames, sdirs = names(source)
    equal(snames, set(sourcepins), 'exact-source-namespace')
    equal(sdirs, set(), 'source-flat-namespace')
    sourcebytes = {}
    for name, expected in sourcepins.items():
        raw = read(source/name)
        equal(pin(raw), expected, 'source-pin:'+name)
        sourcebytes[name] = raw
    parents = expected_parent_names()
    retained_names = {'originals/'+s.replace('/', '__', 1).replace('/', '__') for s in parents}
    static = {'ADMITTED_EVIDENCE.json', 'CANDIDATE_ENCLOSURES.json', 'FORWARD_HANDOFF.json',
              'INPUT_BINDING.original.json', 'INPUT_STABILITY.json', 'LOCAL_AFTER.original.json',
              'LOCAL_BEFORE.original.json', 'OUTPUT_MANIFEST.json', 'PROCESS.json', 'RECEIPT.json',
              'REQUEST.json', 'RESULT.json', 'ROOT_REVIEW.original.json', 'SELECTION_RECORD.json',
              'SOURCE_AFTER.json', 'SOURCE_BEFORE.json'}
    expected_names = static | retained_names | {'source_originals/'+s for s in sourcepins}
    expected_names.update('CANDIDATE_%02d.json'%i for i in range(1,13))
    require(len(expected_names) == 147, 'independent-147-file-contract')
    actual_names, actual_dirs = names(out)
    equal(actual_names, expected_names, 'exact-147-actual-namespace')
    equal(actual_dirs, {'source_originals','originals'}, 'exact-actual-directories')
    raw = {name: read(out/name) for name in sorted(expected_names)}
    manifest = parse(raw['OUTPUT_MANIFEST.json'])
    keys(manifest, ('schema','files','total_bytes'), 'output-manifest-fields')
    equal(manifest['schema'], 'ndu.q4.candidate-local-outputs.v1', 'output-manifest-schema')
    equal(set(manifest['files']), expected_names-{'OUTPUT_MANIFEST.json','RECEIPT.json'}, 'all-145-index-rows')
    for name, expected in manifest['files'].items():
        equal(pin(raw[name]), expected, 'actual-index-pin:'+name)
    equal(manifest['total_bytes'], sum(len(raw[n]) for n in manifest['files']), 'actual-index-byte-sum')
    equal(manifest['total_bytes'], 47334788, 'observed-index-byte-total')
    for name in sourcepins:
        equal(raw['source_originals/'+name], sourcebytes[name], 'retained-source-raw:'+name)
    before, after = parse(raw['SOURCE_BEFORE.json']), parse(raw['SOURCE_AFTER.json'])
    equal(raw['SOURCE_BEFORE.json'], raw['SOURCE_AFTER.json'], 'source-before-after-exact-bytes')
    equal(set(before), set(sourcepins), 'snapshot-exact-source-set')
    for name in sourcepins:
        equal(before[name], READSET[str(source/name)], 'snapshot-current-pin-token:'+name)
        equal(after[name], before[name], 'after-source-pin-token:'+name)
    st = parse(raw['INPUT_STABILITY.json'])
    keys(st, ('schema','files','charged_read_bytes','complete_reread_equal','declared_read_cap'), 'stability-fields')
    equal(st['schema'], 'ndu.q4.candidate-input-stability.v1', 'stability-schema')
    equal(set(st['files']), parents, 'all-and-only-82-parent-records')
    equal(st['complete_reread_equal'], True, 'actual-parent-reread-complete')
    equal(st['declared_read_cap'], 256*1024*1024, 'parent-read-cap')
    total_parent = 0
    parentraw = {}
    for name in sorted(parents):
        kind, relative = name.split('/',1)
        filename = 'originals/'+kind+'__'+relative.replace('/','__')
        row = st['files'][name]
        keys(row, ('kind','path','pin','relative','retained_file','token'), 'stability-row:'+name)
        equal(row['kind'], kind, 'parent-kind:'+name)
        equal(row['relative'], relative, 'parent-relative:'+name)
        equal(row['path'], str(PARENT_ROOT[kind]/relative), 'parent-known-path:'+name)
        equal(row['retained_file'], filename, 'parent-retained-path:'+name)
        original = read(PARENT_ROOT[kind]/relative)
        equal(original, raw[filename], 'whole-parent-retained-raw:'+name)
        equal(row['pin'], pin(original), 'whole-parent-pin:'+name)
        equal(row['token'], READSET[row['path']]['token'], 'whole-parent-token:'+name)
        total_parent += len(original)
        parentraw[name] = raw[filename]
    equal(total_parent, 46740602, 'parent-82-total-byte-sum')
    equal(st['charged_read_bytes'], 2*total_parent, 'two-whole-parent-reads')
    install = parse(read(ROOT/'SOURCE_INSTALL.json'))
    equal(install['files'], sourcepins, 'install-all-source-pins')
    equal(install['source_manifest'], pin(mfraw), 'install-source-MF')
    equal(install['file_count'], 37, 'install-source-count')
    equal(install['candidate_calls'], 0, 'install-no-candidate-calls')
    equal(install['ast_count'], 7, 'install-static-AST-count')
    equal(install['destination'], str(source), 'install-source-path')
    for oldname, topname in [('ROOT_REVIEW.original.json','ROOT_REVIEW.json'),
                             ('INPUT_BINDING.original.json','INPUT_BINDING.json')]:
        equal(raw[oldname], read(ROOT/topname), 'exact-control-original:'+oldname)
    review, binding = parse(raw['ROOT_REVIEW.original.json']), parse(raw['INPUT_BINDING.original.json'])
    expected_review = {'schema':'ndu.q4.candidate-root-review.v1','approved':True,
        'mode':'candidate_record','source_manifest_sha256':MF,'fixed_input_sha256':INPUT,
        'input_binding_pin':pin(raw['INPUT_BINDING.original.json']),'parent_admissions':ADMISSIONS}
    equal(review, expected_review, 'real-root-review-complete-fields')
    equal(binding, {'schema':'ndu.q4.candidate-parent-paths.v1',
          'q4_root':str(PARENT_ROOT['q4']),'oracle_root':str(PARENT_ROOT['oracle'])}, 'fixed-parent-binding')
    equal(install['root_review'], pin(raw['ROOT_REVIEW.original.json']), 'install-review-pin')
    equal(install['input_binding'], pin(raw['INPUT_BINDING.original.json']), 'install-binding-pin')
    equal(install['parent_admissions'], ADMISSIONS, 'install-parent-admission-pins')
    read(ROOT/'tool_originals/SOURCE_PREPARATION.original.json')
    # External caller, terminal outcome and complete streams, not just self identity.
    normal = parse(read(ROOT/'RUN.normal.json'))
    calls = parse(read(ROOT/'tool_originals/ACTUAL_CALLS.original.json'), True)
    require(type(calls['calls']) is list and len(calls['calls']) == 2, 'two-complete-exec-tool-records')
    first, last = calls['calls']
    equal(first['request'], normal['tool_arguments'], 'exact-dispatched-normal')
    equal(first['original']['chunk_id'], '185476', 'first-tool-chunk')
    equal(first['original']['session_id'], 7967, 'first-session-id')
    equal(last['request']['session_id'], first['original']['session_id'], 'same-session-poll')
    equal(last['request']['chars'], '', 'poll-did-not-send-stdin')
    equal(last['original']['chunk_id'], 'cb4b7b', 'terminal-tool-chunk')
    equal(last['original']['exit_code'], 0, 'terminal-exit-zero')
    require('session_id' not in last['original'], 'terminal-session-closed')
    stdout = read(ROOT/'external_logs/stdout.original')
    stderr = read(ROOT/'external_logs/stderr.original')
    equal(b''.join(c['original']['output'].encode() for c in calls['calls']), stdout, 'all-tool-output-full-stdout')
    equal(stdout, raw['RECEIPT.json'], 'stdout-exact-receipt')
    equal(stderr, b'', 'complete-empty-stderr')
    argv = ['python3','-E','-s','-S','-B','-u',str(source/'RUN_CANDIDATE_RECORD.py'),
            '--inputs',str(ROOT/'INPUT_BINDING.json'),'--out',str(out),'--source-sha',MF,
            '--review',str(ROOT/'ROOT_REVIEW.json'),'--review-sha',pin(raw['ROOT_REVIEW.original.json'])['sha256']]
    equal(normal['argv'], argv, 'canonical-argv')
    command = 'set -o pipefail\n'+shlex.join(['timeout','--signal=TERM','--kill-after=5s','210s']+argv)
    command += ' 2> '+shlex.quote(str(ROOT/'external_logs/stderr.original'))
    command += ' | tee '+shlex.quote(str(ROOT/'external_logs/stdout.original'))
    equal(normal['tool_arguments'], {'cmd':command,'workdir':'/','shell':'/bin/bash','login':False,
          'yield_time_ms':1000,'max_output_tokens':2000}, 'canonical-full-exec-request')
    equal(normal['operation_key'], 'ndu-q4-candidate-enclosure-improvement-local-29c21622-v1r1', 'new-operation-key')
    equal(normal['source_manifest_sha256'], MF, 'normal-source-identity')
    receipt, process, request = [parse(raw[n]) for n in ('RECEIPT.json','PROCESS.json','REQUEST.json')]
    equal(receipt, {'schema':'ndu.q4.candidate-local-receipt.v1','mode':'candidate_record','passed':True,
          'source_manifest_sha256':MF,'output_manifest':pin(raw['OUTPUT_MANIFEST.json']),
          'process':pin(raw['PROCESS.json']),'result':pin(raw['RESULT.json']),
          'external_exit_and_full_logs_required':True}, 'full-receipt-join')
    equal(process['status'], 'COMPLETE', 'process-COMPLETE')
    equal(process['preservation_errors'], [], 'process-preservation-errors-empty')
    equal(process['source_manifest_sha256'], MF, 'process-source-identity')
    equal(process['mode'], 'candidate_record', 'process-mode')
    equal(process['new_parent_actual_inherited'], False, 'no-new-parent-actual')
    integer(process['elapsed_ns'], 0, 180*10**9, 'internal-elapsed-bounded')
    equal(process['elapsed_ns'], 6382341538, 'actual-elapsed-original')
    local = [parse(raw[n]) for n in ('LOCAL_BEFORE.original.json','LOCAL_AFTER.original.json')]
    for tag, obj in zip(('before','after'),local):
        equal(obj['schema'], 'ndu.q4.candidate-root-local.capture.v1', 'capture-schema:'+tag)
        equal(obj['argv'], argv[6:], 'capture-argv:'+tag)
        equal(obj['cwd'], '/', 'capture-cwd:'+tag)
        equal(obj['flags'], {k:1 for k in ('ignore_environment','no_user_site','no_site','dont_write_bytecode')}, 'python-flags:'+tag)
        equal(obj['resources'], {'as':[768*1024*1024]*2,'cpu':[90,120],'fsize':[40*1024*1024]*2,
              'nofile':[64,64],'nice':15,'affinity':[0]}, 'observed-limits:'+tag)
        fields = obj['proc_stat_original'].split(')',1)[1].split() if obj['proc_stat_original'].count(')')==1 else obj['proc_stat_original'].rsplit(')',1)[1].split()
        equal(int(obj['proc_stat_original'].split(' ',1)[0]), obj['identity']['pid'], 'proc-PID:'+tag)
        equal(int(fields[19]), obj['identity']['start_ticks'], 'proc-field22:'+tag)
        equal(obj['boot_id_original'].strip(), obj['identity']['boot_id'], 'proc-boot-id:'+tag)
    for k in local[0]:
        if k != 'proc_stat_original':
            equal(local[0][k], local[1][k], 'same-process-before-after:'+k)
    equal(process['local_identity'], local[0]['identity'], 'process-self-identity')
    equal(process['local_before'], pin(raw['LOCAL_BEFORE.original.json']), 'process-before-pin')
    equal(process['local_after'], pin(raw['LOCAL_AFTER.original.json']), 'process-after-pin')
    expected_request = {'schema':'ndu.q4.candidate-local-request.v1','mode':'candidate_record',
        'operation_key':normal['operation_key'],'source':str(source),'source_manifest_sha256':MF,
        'input_binding':str(ROOT/'INPUT_BINDING.json'),'input_binding_pin':pin(raw['INPUT_BINDING.original.json']),
        'root_review':str(ROOT/'ROOT_REVIEW.json'),'root_review_sha256':pin(raw['ROOT_REVIEW.original.json'])['sha256'],
        'output':str(out),'argv':argv[6:],'cwd':'/','interpreter':local[0]['interpreter'],
        'local_identity':local[0]['identity'],'local_before':pin(raw['LOCAL_BEFORE.original.json']),
        'new_parent_forward':False}
    equal(request, expected_request, 'full-request-argv-input-root-source-join')
    return raw, sourcebytes, parentraw, {'actual_files':147,'indexed_files':145,
        'actual_total_bytes':sum(map(len,raw.values())),'source_files':37,
        'source_total_bytes':sum(map(len,sourcebytes.values())), 'parent_files':82,
        'parent_total_bytes':total_parent,'actual_elapsed_ns':process['elapsed_ns'],
        'stdout_bytes':len(stdout),'stderr_bytes':len(stderr),'chunks':['185476','cb4b7b'],
        'terminal_exit_code':0,'source_manifest':pin(mfraw),'input_stability':pin(raw['INPUT_STABILITY.json'])}


def parent_joins(parentraw, sourcebytes, evidence):
    def obj(kind, relative):
        return parse(parentraw[kind+'/'+relative])
    manifests, summaries = {}, {}
    for kind in ('q4','oracle'):
        admission = obj(kind,'ROOT_COMPLETE_ACTUAL.json')
        equal(pin(parentraw[kind+'/ROOT_COMPLETE_ACTUAL.json']), ADMISSIONS[kind], 'fixed-parent-admission:'+kind)
        embedded = 'PARENT_Q4_ACTUAL.original.json' if kind=='q4' else 'PARENT_Q128_ACTUAL.original.json'
        equal(parentraw[kind+'/ROOT_COMPLETE_ACTUAL.json'], sourcebytes[embedded], 'source-actual-admission-raw:'+kind)
        equal(admission['source_manifest_sha256'], PARENT_MF[kind], 'parent-admitted-MF:'+kind)
        if kind=='q4':
            equal(admission['status'], 'PASSED_REGISTERED_PHYSICAL_CONTROL_AND_SAVED_READER', 'Q4-admitted-status')
        else:
            equal(admission['status'], 'PASSED_REGISTERED_LOCAL_ORACLE_AND_INDEPENDENT_READER', 'oracle-admitted-status')
            equal(admission['owner_sha256'], OWNER, 'oracle-admitted-owner')
        for role in ('producer','reader'):
            base = role+'_v1/'
            saved_role = admission['roles'][role]
            manifest = obj(kind,base+'OUTPUT_MANIFEST.json')
            receipt = obj(kind,base+'RECEIPT.json')
            process = obj(kind,base+'PROCESS.json')
            summary_name = 'RESULT.json' if kind=='q4' else 'SUMMARY.json'
            summary = obj(kind,base+summary_name)
            mp = pin(parentraw[kind+'/'+base+'OUTPUT_MANIFEST.json'])
            equal(saved_role['manifest' if kind=='q4' else 'output_manifest'], mp, 'root-role-manifest:'+kind+role)
            equal(saved_role['receipt'], pin(parentraw[kind+'/'+base+'RECEIPT.json']), 'root-role-receipt:'+kind+role)
            equal(saved_role['process'], process, 'root-role-full-process:'+kind+role)
            equal(saved_role['exit_code'], 0, 'root-role-terminal-zero:'+kind+role)
            equal(receipt['passed'], True, 'parent-role-passed:'+kind+role)
            equal(receipt['mode'], role, 'parent-role-mode:'+kind+role)
            equal(receipt['source_manifest_sha256'], PARENT_MF[kind], 'parent-role-source:'+kind+role)
            equal(receipt['output_manifest'], mp, 'parent-receipt-manifest:'+kind+role)
            equal(receipt['process'], pin(parentraw[kind+'/'+base+'PROCESS.json']), 'parent-receipt-process:'+kind+role)
            equal(receipt['result' if kind=='q4' else 'summary'], pin(parentraw[kind+'/'+base+summary_name]), 'parent-receipt-result:'+kind+role)
            equal(process['status'], 'COMPLETE', 'parent-complete:'+kind+role)
            for name in ('PROCESS.json',summary_name):
                equal(manifest['files'][name], pin(parentraw[kind+'/'+base+name]), 'parent-index-terminal:'+kind+role+name)
            if kind=='oracle':
                equal(saved_role['summary'], summary, 'root-role-summary:'+role)
                equal(receipt['owner_sha256'], OWNER, 'oracle-owner:'+role)
            manifests[(kind,role)] = manifest
            summaries[(kind,role)] = summary
    for key, raw in parentraw.items():
        kind, relative = key.split('/',1)
        if relative=='ROOT_COMPLETE_ACTUAL.json':
            continue
        role_dir, filename = relative.split('/',1)
        if filename in ('OUTPUT_MANIFEST.json','RECEIPT.json'):
            continue
        equal(manifests[(kind,role_dir[:-3])]['files'][filename], pin(raw), 'parent-index-whole-original:'+key)
    equal(summaries[('q4','reader')]['passed'], True, 'parent-independent-Q4-reader-passed')
    equal(summaries[('q4','reader')]['producer_manifest'], pin(parentraw['q4/producer_v1/OUTPUT_MANIFEST.json']), 'Q4-reader-producer-manifest')
    equal(summaries[('q4','reader')]['producer_result'], pin(parentraw['q4/producer_v1/RESULT.json']), 'Q4-reader-producer-result')
    equal(summaries[('oracle','reader')]['status'], 'VERIFIED_SAVED_ENCLOSURES', 'parent-independent-oracle-reader-passed')
    fixedraw = parentraw['q4/producer_v1/FIXED_INPUTS.original.json']
    equal(pin(fixedraw), {'bytes':14846,'sha256':INPUT}, 'parent-full-fixed-input')
    equal(fixedraw, parentraw['oracle/producer_v1/math/INPUT.original.json'], 'two-parent-input-raw-equal')
    equal(fixedraw, sourcebytes['FIXED_INPUTS.original.json'], 'source-parent-input-raw-equal')
    fixed = parse(fixedraw)
    index = obj('q4','producer_v1/MATH_INDEX.json')
    equal(index['registered_points'], [r['id'] for r in fixed['theta_registry']], 'full-registered-point-order')
    equal(len(index['files']), 40, 'original-full-40-index-rows')
    require(len({r['file'] for r in index['files']})==40, 'unique-40-math-index-names')
    for row in index['files']:
        equal(row['pin'], manifests[('q4','producer')]['files'][row['file']], 'all-index-pins:'+row['file'])
    equal(summaries[('q4','producer')]['math_index'], pin(parentraw['q4/producer_v1/MATH_INDEX.json']), 'parent-index-summary-pin')
    oracle = obj('oracle','producer_v1/math/RESULT.json')
    equal(oracle['counts'], summaries[('oracle','reader')]['counts'], 'oracle-complete-counts-join')
    equal(oracle['finite_difference_bounds'], summaries[('oracle','reader')]['finite_difference_bounds'], 'oracle-complete-FD-parent-reader-join')
    equal(oracle['status'], 'COMPLETE_INTERVAL_ENCLOSURES', 'oracle-complete-interval-status')
    equal(len(oracle['cases']),45, 'all-45-oracle-cases')
    registry = fixed['theta_registry']
    expected_points, expected_segments, choices = [], [], None
    for i, point in enumerate(registry):
        own_name='P%02d.OWN.json'%i
        own = obj('q4','producer_v1/'+own_name)
        equal(own['kind'],'OWN_POLICY','own-policy:'+point['id'])
        equal(own['own_children_only'],True,'own-children:'+point['id'])
        equal(own['tag'],'P%02d_own'%i,'own-tag:'+point['id'])
        equal(own['beta'],{'q':['1','2']},'own-beta:'+point['id'])
        equal(own['fixed_external_mu'],[{'q':['1','2']},{'q':['1','2']}], 'own-external-mu:'+point['id'])
        equal(own['complete_nodes'],564,'own-564-nodes:'+point['id'])
        equal(own['complete_action_slots'],814,'own-814-slots:'+point['id'])
        equal(len(own['choices']),564,'own-complete-choices:'+point['id'])
        equal(set(own['rows']),set(own['choices']),'own-complete-row-domain:'+point['id'])
        if choices is None:
            choices=own['choices']
        else:
            equal(own['choices'],choices,'same-fixed-policy:'+point['id'])
        jets, records = [], []
        for d in range(3):
            rel='math/cases/p%02d_d%d.json'%(i,d)
            body=obj('oracle','producer_v1/'+rel)
            spec={'id':'point/'+point['id']+'/theta'+str(d+1),'path':rel[5:],
                  'kind':'point','theta_id':point['id'],'direction':d,
                  'bounds':[[x['q'],x['q']] for x in point['theta']],'epsilon':None}
            equal(body['specification'],spec,'whole-point-spec:'+rel)
            equal(body['scale_bits'],128,'point-Q128:'+rel)
            equal(body['coefficient_convention'],'derivative/factorial','point-normalized-jet:'+rel)
            equal(body['input_sha256'],INPUT,'point-input:'+rel)
            record={'file':rel,'pin':pin(parentraw['oracle/producer_v1/'+rel]),'specification':spec}
            equal(oracle['cases'][3*i+d], {'specification':spec,'pin':record['pin'],
                'answer_intervals':body['answer_intervals'],'counts':body['counts']},'whole-point-summary:'+rel)
            jets.append(body['answer_intervals']); records.append(record)
        expected_points.append({'id':point['id'],'theta':[x['q'] for x in point['theta']],
            'q4_own':own['root'],'oracle_jets':jets,
            'source_records':{'q4_own':{'file':own_name,'pin':pin(parentraw['q4/producer_v1/'+own_name])},'oracle_cases':records}})
    for j, (d,n) in enumerate((d,n) for d in range(3) for n in (64,128)):
        rel='math/cases/s_d%d_e%d.json'%(d,n)
        body=obj('oracle','producer_v1/'+rel)
        bounds=[[['0','1'],['0','1']] for _ in range(3)]
        bounds[d]=[['-1',str(n)],['1',str(n)]]
        spec={'id':'segment/theta%d/e%d'%(d+1,n),'path':rel[5:],'kind':'segment',
              'theta_id':None,'direction':d,'bounds':bounds,'epsilon':['1',str(n)]}
        equal(body['specification'],spec,'whole-segment-spec:'+rel)
        equal(body['scale_bits'],128,'segment-Q128:'+rel)
        equal(body['coefficient_convention'],'derivative/factorial','segment-normalized-jet:'+rel)
        equal(body['input_sha256'],INPUT,'segment-input:'+rel)
        record={'file':rel,'pin':pin(parentraw['oracle/producer_v1/'+rel]),'specification':spec}
        equal(oracle['cases'][39+j],{'specification':spec,'pin':record['pin'],
            'answer_intervals':body['answer_intervals'],'counts':body['counts']},'whole-segment-summary:'+rel)
        expected_segments.append({'direction':d,'denominator':n,'answer_intervals':body['answer_intervals'],
            'original_fd_record':oracle['finite_difference_bounds'][j],'source_record':record})
    equal(evidence['points'],expected_points,'all-13-evidence-point-operands-from-full-originals')
    equal(evidence['segments'],expected_segments,'all-6-evidence-segment-operands-from-full-originals')
    moment=obj('q4','producer_v1/Q4.MOMENT.json'); reverse=obj('q4','producer_v1/Q4.REVERSE.json')
    equal(evidence['moment_gradient'],moment['gradient'],'complete-moment-gradient-join')
    equal(evidence['reverse_gradient'],reverse['gradient'],'complete-reverse-gradient-join')
    equal(moment['gradient'],summaries[('q4','reader')]['gradient'],'moment-original-independent-reader-join')
    bindings={'q4_actual':ADMISSIONS['q4'],'oracle_actual':ADMISSIONS['oracle'],
        'q4_source_manifest':PARENT_MF['q4'],'oracle_source_manifest':PARENT_MF['oracle'],
        'oracle_owner_sha256':OWNER,'qualification':'Exact root admissions are dependencies; no parent verifier is rerun here',
        'q4_moment':pin(parentraw['q4/producer_v1/Q4.MOMENT.json']),
        'q4_reverse':pin(parentraw['q4/producer_v1/Q4.REVERSE.json']),
        'oracle_result':pin(parentraw['oracle/producer_v1/math/RESULT.json']),'fixed_input':pin(fixedraw)}
    # Authority is the exact root admissions, not this descriptive string.
    equal(evidence['parent_bindings'],bindings,'all-parent-binding-fields')
    return fixed


def rational(pair):
    require(type(pair) is list and len(pair)==2 and all(type(s) is str for s in pair), 'rational-exact-string-pair')
    n,d=pair
    require(len(n)<=2500 and len(d)<=2500 and re.fullmatch(r'0|-?[1-9][0-9]*',n) is not None
            and re.fullmatch(r'[1-9][0-9]*',d) is not None, 'canonical-rational-decimals')
    value=Q(int(n),int(d))
    equal(pair,[str(value.numerator),str(value.denominator)],'reduced-rational')
    require(max(value.numerator.bit_length(),value.denominator.bit_length())<=8192,'rational-bit-cap')
    return value


def pair(q):
    return [str(q.numerator),str(q.denominator)]


def interval(raw):
    if type(raw) is dict:
        keys(raw,('lo','hi'),'interval-fields')
        lo,hi=rational(raw['lo']),rational(raw['hi'])
    else:
        require(type(raw) is list and len(raw)==2,'tagged-interval-pair')
        for x in raw:
            keys(x,('q',),'tagged-rational-field')
        lo,hi=(rational(x['q']) for x in raw)
    require(lo<=hi,'interval-ordered')
    return (lo,hi)


def wire(interval):
    return {'lo':pair(interval[0]),'hi':pair(interval[1])}


def intersection(parts):
    result=max(x[0] for x in parts),min(x[1] for x in parts)
    require(result[0]<=result[1],'nonempty-mandatory-intersection')
    return result


def scale(a, v):
    return min(a*v[0],a*v[1]),max(a*v[0],a*v[1])


def difference(a,b):
    return a[0]-b[1],a[1]-b[0]


def arithmetic(raw, fixed):
    evidence=parse(raw['ADMITTED_EVIDENCE.json']); saved=parse(raw['CANDIDATE_ENCLOSURES.json'])
    keys(saved,('schema','input_sha256','enabled_certificates','parent_bindings','baseline',
        'baseline_gradient_enclosures','all_13_point_enclosures','all_6_fd_relations','all_12_candidates',
        'selection','complete_candidates','complete_points','complete_segments','new_roots',
        'new_parent_math_calls','arithmetic_operations','actual','claim'),'enclosures-exact-fields')
    equal(len(saved['all_13_point_enclosures']),13,'exact-thirteen-point-records')
    equal(len(saved['all_6_fd_relations']),6,'exact-six-FD-records')
    keys(evidence,('schema','input_sha256','enabled_certificates','points','segments','moment_gradient','reverse_gradient','parent_bindings','scope'),'evidence-exact-fields')
    equal(evidence['schema'],'ndu.q4.candidate-evidence.v1','evidence-schema')
    equal(evidence['input_sha256'],INPUT,'evidence-input-pin')
    equal(evidence['enabled_certificates'],ENABLED,'all-four-enabled-certificates')
    equal(evidence['scope'],{'fixed_policy_only':True,'fixed_mu':True,'beta':['1','2'],
        'new_forward':False,'new_sqrt':False,'new_model_fd':False,
        'parent_math_is_delegated_to_exact_root_admissions':True},'precise-inherited-math-scope')
    registry=fixed['theta_registry']
    ids=[r['id'] for r in registry]
    equal(len(ids),13,'thirteen-original-registry-points')
    equal(len(set(ids)),13,'unique-original-registry-points')
    equal(ids[0],'baseline','baseline-first')
    values, jets, point_records={},{},[]
    for i,p in enumerate(evidence['points']):
        equal(p['id'],ids[i],'point-registry:'+str(i))
        equal(p['theta'],[x['q'] for x in registry[i]['theta']],'point-registered-parameters:'+str(i))
        theta=[rational(x) for x in p['theta']]
        require(all(-1<=x<=1 for x in theta),'parameter-box:'+ids[i])
        equal(len(p['oracle_jets']),3,'three-point-jet-directions:'+ids[i])
        js=[]
        for r in p['oracle_jets']:
            equal(len(r),4,'four-normalized-jet-coefficients:'+ids[i])
            js.append(tuple(interval(x) for x in r))
        own=interval(p['q4_own'])
        v=intersection([own]+[j[0] for j in js])
        values[ids[i]]=v; jets[ids[i]]=js
        record={'id':p['id'],'theta':p['theta'],'q4_own':wire(own),
            'oracle_values':[wire(j[0]) for j in js],'value_enclosure':wire(v),
            'source_records':p['source_records']}
        equal(saved['all_13_point_enclosures'][i],record,'independent-whole-point-record:'+ids[i])
        point_records.append(record)
    equal(len(evidence['points']),13,'all-points-consumed')
    equal(saved['baseline'],point_records[0],'baseline-full-record')
    derivative_parts=[[jets['baseline'][d][1],interval(evidence['moment_gradient'][d]),
                       interval(evidence['reverse_gradient'][d])] for d in range(3)]
    initial_gradient=[intersection(a) for a in derivative_parts]
    fdproofs=[]; segments={}
    for j,seg in enumerate(evidence['segments']):
        d,n=j//2,(64,128)[j%2]
        equal((seg['direction'],seg['denominator']),(d,n),'ordered-segment-identity:'+str(j))
        a=Q(1,n); js=[interval(x) for x in seg['answer_intervals']]
        equal(len(js),4,'all-segment-coefficients:'+str(j))
        b=max(abs(js[3][0]),abs(js[3][1])); err=a*a*b
        plus='theta%d_plus_1_%d'%(d+1,n); minus='theta%d_minus_1_%d'%(d+1,n)
        old=scale(1/(2*a),difference(jets[plus][0][0],jets[minus][0][0]))
        oldexpand=(old[0]-err,old[1]+err); direct=jets['baseline'][d][1]
        expected_old={'direction':d,'epsilon':pair(a),'plus_theta_id':plus,'minus_theta_id':minus,
            'central_difference':wire(old),'segment_jet3':wire(js[3]),'sup_abs_jet3':pair(b),
            'truncation_bound':pair(err),'direct_derivative':wire(direct),
            'derivative_from_FD_and_bound':wire(oldexpand),
            'intersection':wire(intersection([direct,oldexpand])),
            'theorem':"jet3=f'''/6; central error <=epsilon^2 sup|jet3|"}
        equal(seg['original_fd_record'],expected_old,'independent-complete-original-FD:'+str(j))
        refined=scale(1/(2*a),difference(values[plus],values[minus]))
        expanded=(refined[0]-err,refined[1]+err)
        derivative_parts[d].append(expanded)
        expected={'direction':d,'epsilon':pair(a),'domain':[pair(-a),pair(a)],
            'original_FD_checked':expected_old,'refined_central_difference':wire(refined),
            'normalized_jet3':wire(js[3]),'sup_abs_normalized_jet3':pair(b),
            'derivative_from_refined_FD':wire(expanded),'endpoint_enclosure_error_retained':True}
        equal(saved['all_6_fd_relations'][j],expected,'independent-complete-refined-FD:'+str(j))
        fdproofs.append(expected); segments[(d,n)]=(js,b,seg['source_record'])
    equal(len(evidence['segments']),6,'all-six-segments-consumed')
    final_gradient=[intersection(x) for x in derivative_parts]
    equal(saved['baseline_gradient_enclosures'],[wire(x) for x in final_gradient],'all-three-final-gradient-intersections')
    candidates=[]; computed_gains=[]
    for i,point in enumerate(registry[1:],1):
        theta=[rational(x['q']) for x in point['theta']]
        nonzero=[d for d,x in enumerate(theta) if x]
        equal(len(nonzero),1,'one-registered-axis:'+point['id'])
        d=nonzero[0]; a=abs(theta[d]); sign=1 if theta[d]>0 else -1
        require(a in (Q(1,64),Q(1,128)),'registered-step-size:'+point['id'])
        expected_id='theta%d_%s_1_%d'%(d+1,'plus' if sign>0 else 'minus',a.denominator)
        equal(point['id'],expected_id,'registered-candidate-id:'+str(i))
        js,b,src=segments[(d,a.denominator)]
        d0=scale(sign,final_gradient[d]); j2=jets['baseline'][d][2]
        vgain=difference(values[point['id']],values['baseline'])
        signed_segment=scale(sign,js[1]); integral=scale(a,signed_segment)
        linear=scale(a,d0); quadratic=scale(a*a,j2); rem=a*a*a*b
        taylor=(linear[0]+quadratic[0]-rem,linear[1]+quadratic[1]+rem)
        gain=intersection([vgain,integral,taylor])
        half=(d0[0]>0 and a*max(Q(0),-j2[0])+a*a*b<=d0[0]/2)
        halfbound=a*d0[0]/2 if half else None
        require(not half or gain[0]>=halfbound,'half-linear-consistency:'+point['id'])
        strict=gain[0]>0
        row={'registry_index':i,'id':point['id'],'theta_before':[['0','1']]*3,
             'theta_candidate':[x['q'] for x in point['theta']],'axis_zero_based':d,'sign':sign,
             'step':pair(a),'parameter_box_verified':True,'same_fixed_policy_and_objective':True,
             'point_value':point_records[i],'baseline_value_enclosure':wire(values['baseline']),
             'baseline_directional_derivative':wire(d0),'baseline_normalized_jet2':wire(j2),
             'symmetric_segment_source':src,'symmetric_segment_derivative':wire(js[1]),
             'directed_segment_derivative':wire(signed_segment),'normalized_jet3_absolute_bound':pair(b),
             'taylor_value_remainder':pair(rem),'certificates':{'VALUE':wire(vgain),
             'SEGMENT_D1':wire(integral),'TAYLOR_J2_J3':wire(taylor)},'gain_enclosure':wire(gain),
             'strict_improvement_certified':strict,'status':'ELIGIBLE_STRICT_IMPROVEMENT' if strict else 'HOLD_UNSEPARATED',
             'gain_upper_is_nonpositive':gain[1]<=0,'half_linear_sufficient_condition':half,
             'half_linear_guarantee':pair(halfbound) if halfbound is not None else None}
        equal(saved['all_12_candidates'][i-1],row,'independent-whole-candidate:'+point['id'])
        equal(parse(raw['CANDIDATE_%02d.json'%i]),row,'standalone-complete-candidate:'+point['id'])
        candidates.append(row);computed_gains.append(gain)
    equal(len(saved['all_12_candidates']),12,'exact-twelve-saved-candidates')
    eligible=[i for i,g in enumerate(computed_gains) if g[0]>0]
    # max returns the FIRST maximum, independently enforcing the registered tie rule.
    chosen=max(eligible,key=lambda i:computed_gains[i][0]) if eligible else None
    selected=candidates[chosen] if chosen is not None else None
    gain=computed_gains[chosen] if chosen is not None else (Q(0),Q(0))
    gap=max([Q(0)]+[g[1] for g in computed_gains])-gain[0]
    require(gap>=0,'finite-thirteen-point-gap-nonnegative')
    selection={'status':'CERTIFIED_SAVED_CANDIDATE' if selected else 'HOLD_NO_CERTIFIED_STEP',
        'selected_id':selected['id'] if selected else None,'theta_before':[['0','1']]*3,
        'theta_after':selected['theta_candidate'] if selected else [['0','1']]*3,
        'incumbent_id_before':'baseline','incumbent_id_after':selected['id'] if selected else 'baseline',
        'value_before':wire(values['baseline']),'value_after':wire(values[selected['id']]) if selected else wire(values['baseline']),
        'gain_enclosure':wire(gain),'strict_gain_lower':pair(gain[0]),'registered_13_point_gap_upper':pair(gap),
        'selection_rule':'maximum certified gain lower; exact ties keep original registry order',
        'new_forward_executed':False,'parameter_update_applied':False,
        'whole_box_or_optimal_policy_claimed':False,'next_iteration_authorized':False}
    equal(saved['selection'],selection,'independent-stable-max-lower-full-selection')
    equal(parse(raw['SELECTION_RECORD.json']),selection,'standalone-selection-exact-join')
    for name,value in [('schema','ndu.q4.candidate-enclosure-improvement-record.v1'),('input_sha256',INPUT),
                       ('enabled_certificates',ENABLED),('parent_bindings',evidence['parent_bindings']),
                       ('complete_candidates',12),('complete_points',13),('complete_segments',6),
                       ('new_roots',0),('new_parent_math_calls',0),('actual',None)]:
        equal(saved[name],value,'enclosures-final-field:'+name)
    integer(saved['arithmetic_operations'],0,50000,'saved-explicit-operation-budget')
    equal(saved['arithmetic_operations'],2792,'saved-declared-explicit-operations')
    result=parse(raw['RESULT.json'])
    expected_result={'schema':'ndu.q4.candidate-process-result.v1','passed':True,
        'meaning':'Complete saved-arithmetic candidate record; no new forward and no parameter adoption',
        'selection_status':selection['status'],'selected_id':selection['selected_id'],
        'theta_before':selection['theta_before'],'theta_after':selection['theta_after'],
        'strict_gain_lower':selection['strict_gain_lower'],'complete_points':13,'complete_candidates':12,'complete_segments':6,
        'enabled_certificates':ENABLED,'evidence':pin(raw['ADMITTED_EVIDENCE.json']),
        'candidate_enclosures':pin(raw['CANDIDATE_ENCLOSURES.json']),'selection_record':pin(raw['SELECTION_RECORD.json']),
        'forward_handoff':pin(raw['FORWARD_HANDOFF.json']),'input_stability':pin(raw['INPUT_STABILITY.json']),
        'new_forward_calls':0,'new_sqrt_calls':0,'new_parent_verifier_calls':0,'applied_parameter_updates':0,
        'arithmetic_operations':saved['arithmetic_operations'],'actual_root_admission':None}
    equal(result,expected_result,'complete-result-derived-fields-and-pins')
    forward=parse(raw['FORWARD_HANDOFF.json'])
    equal(forward['selection_record'],pin(raw['SELECTION_RECORD.json']),'future-handoff-selection-pin')
    equal(forward['selected_id'],selection['selected_id'],'future-handoff-selected-id')
    equal(forward['theta_candidate'],selection['theta_after'],'future-handoff-parameter-candidate')
    for name in ('future_source_manifest','fresh_baseline_actual','fresh_candidate_actual','applied_parameter_owner'):
        equal(forward[name],None,'future-handoff-empty:'+name)
    for name in ('execution_authorized','new_forward_executed','old_value_enclosures_reusable_under_changed_operator'):
        equal(forward[name],False,'future-handoff-no-execution:'+name)
    equal(forward['certified_source_operator'],{'h':['1','4'],'beta':['1','2'],'gamma':['4','5'],
           'fixed_external_mu':[['1','2'],['1','2']]},'future-handoff-original-objective')
    # New proof trace includes each component, including HOLD candidates; none is omitted.
    return {'points':point_records,'original_and_refined_FD':fdproofs,
        'initial_three_way_gradient':[wire(x) for x in initial_gradient],
        'full_gradient_intersections':[wire(x) for x in final_gradient],
        'candidates':candidates,'selection':selection,'eligible_count':len(eligible),
        'hold_count':12-len(eligible),'original_explicit_operations':saved['arithmetic_operations'],
        'operation_count_scope':'2792 is the frozen consumer helper count, cross-joined, not this independent checker arithmetic count',
        'parent_mathematical_admissions':ADMISSIONS}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--report',required=True)
    args=parser.parse_args(); report=Path(args.report).resolve()
    for protected in [ROOT]+list(PARENT_ROOT.values()):
        require(not report.is_relative_to(protected),'review-output-outside-input:'+str(protected))
    require(report.parent.is_dir() and not report.exists(),'fresh-review-output')
    started=time.monotonic_ns()
    outcome={'schema':'ndu.q4.candidate-independent-actual-peer.v1r1','passed':False,
        'actual_root_admission':None,'input_root':str(ROOT),'checker_source':pin(read(Path(__file__).resolve())),
        'independent_scope':'complete bytes/provenance plus new exact Fraction interval algebra; no parent mathematical replay',
        'imported_ce_modules':False,'parent_model_calls':0,'root_solver_calls':0,'parent_verifier_calls':0,
        'parameter_updates':0,'H_calls':0,'Git_calls':0}
    exit_code=1
    try:
        raw,sourcebytes,parentraw,meta=metadata()
        evidence=parse(raw['ADMITTED_EVIDENCE.json'])
        fixed=parent_joins(parentraw,sourcebytes,evidence)
        algebra=arithmetic(raw,fixed)
        for path, old in list(READSET.items()):
            equal(token(Path(path).lstat()),old['token'],'end-token-unchanged:'+path)
        equal(names(ROOT/'actual')[0],set(raw),'end-actual-exact-namespace')
        equal(names(ROOT/'source_verified')[0],set(sourcebytes),'end-source-exact-namespace')
        outcome.update(passed=True,status='VERIFIED_COMPLETE_SAVED_ALGEBRA_ACTUAL',metadata=meta,
                       independent_algebra=algebra)
        exit_code=0
    except BaseException as exc:
        outcome.update(status='FAILED_INDEPENDENT_CHECK',error=repr(exc),traceback=traceback.format_exc())
    outcome.update(elapsed_ns=time.monotonic_ns()-started,check_count=len(CHECKS),checks=CHECKS,readset=READSET)
    data=encode(outcome)
    fd=os.open(report,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f:
            f.write(data);f.flush();os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({'passed':outcome['passed'],'status':outcome['status'],'check_count':len(CHECKS),
        'report':str(report),'report_pin':pin(data),'error':outcome.get('error'),
        'selected_id':outcome.get('independent_algebra',{}).get('selection',{}).get('selected_id')},sort_keys=True))
    return exit_code


if __name__=='__main__':
    sys.exit(main())
