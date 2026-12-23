"""Exact retained a16 auditor process schema; metadata is not a science replay."""
import math
from pathlib import PurePosixPath

from a16_law_types import A16_READER_SHA, digest, need, sha
from a16_tree import parse

CONTROL_SHA = 'cfb54f8745b7223fc200fd6f00575d86949f0359a88031e24989194f1321b35f'
CONTROL_BYTES = 4391
RECEIPT_KEYS = {'schema','argv','exit_code','timed_out','wall_seconds','stdout','stderr',
                'automatic_retry','actual_scientific_model_executed'}
AUDIT_FLAGS = ('--archive','--archive-sha256','--config','--build','--build-sha256',
               '--bank-root','--source-manifest-sha256','--output')
GATE_FLAGS = ('--output','--source-manifest-sha256','--archive-sha256','--original-process-exit-code')


def identity(raw):
    return dict(bytes=len(raw),sha256=sha(raw))


def command(value, script, flags):
    need(type(value) is list and len(value) == 3+2*len(flags)
         and all(type(v) is str and 0 < len(v) <= 4096 for v in value)
         and value[1] == '-B' and PurePosixPath(value[0]).is_absolute()
         and PurePosixPath(value[2]).is_absolute() and PurePosixPath(value[2]).name == script
         and tuple(value[3::2]) == flags,
         'Original complete auditor argv, not a substituted old receipt contract')
    return dict(zip(flags,value[4::2]))


def process(raw, stdout, stderr, script, flags):
    value = parse(raw,65536)
    need(type(value) is dict and set(value) == RECEIPT_KEYS
         and value['schema'] == 'first-independent-proposal-process-original-v1'
         and type(value['exit_code']) is int and value['exit_code'] == 0
         and value['timed_out'] is False and value['automatic_retry'] is False
         and value['actual_scientific_model_executed'] is False
         and type(value['wall_seconds']) in (int,float) and math.isfinite(value['wall_seconds'])
         and value['wall_seconds'] >= 0,
         'Actual original successful process with no timeout, retry or model execution')
    need(value['stdout'] == identity(stdout) and value['stderr'] == identity(stderr),
         'Both entire original standard streams bind the process receipt')
    return value,command(value['argv'],script,flags)


def verify_process_records(raws, spec, terminal, gate, reader_manifest_identity):
    need(identity(raws['control_source']) == dict(bytes=CONTROL_BYTES,sha256=CONTROL_SHA),
         'Complete published actual original once-controller source')
    a, af = process(raws['audit_process'],raws['audit_stdout'],raws['audit_stderr'],
                    'audit_proposal.py',AUDIT_FLAGS)
    g, gf = process(raws['gate_process'],raws['gate_stdout'],raws['gate_stderr'],
                    'audit_proposal_gate.py',GATE_FLAGS)
    need(a['argv'][0] == g['argv'][0]
         and PurePosixPath(a['argv'][2]).parent == PurePosixPath(g['argv'][2]).parent
         and af['--output'] == gf['--output']
         and af['--archive-sha256'] == gf['--archive-sha256'] == spec['archive']['sha256']
         and af['--source-manifest-sha256'] == gf['--source-manifest-sha256'] == A16_READER_SHA
         and af['--build-sha256'] == spec['build']['sha256']
         and gf['--original-process-exit-code'] == '0',
         'Original audit and gate have the same source, archive, build and output contract')
    need(all(PurePosixPath(af[key]).is_absolute() for key in
             ('--archive','--config','--build','--bank-root','--output')),
         'Original absolute path arguments are retained metadata, not current-copy path assertions')
    expected_stdout = {k:terminal[k] for k in
        ('schema','passed','mode','original_files','all_original_files_accounted') if k in terminal}
    need(parse(raws['audit_stdout'],65536) == expected_stdout
         and parse(raws['gate_stdout'],65536) == gate,
         'Original full stdout values bind the exact complete retained audit and gate')
    summary = parse(raws['control_summary'],65536)
    expected = dict(schema='first-proposal-audit-and-output-gate-control-v1',passed=True,
        audit_exit_code=0,gate_exit_code=0,automatic_retry=False,original_science_reexecuted=False,
        all_first_original_logs_and_process_receipts_retained=True,
        runner_source=dict(bytes=CONTROL_BYTES,sha256=CONTROL_SHA),
        archive={key:spec['archive'][key] for key in ('bytes','sha256')},
        source_manifest=reader_manifest_identity)
    need(summary == expected and type(summary['audit_exit_code']) is int
         and type(summary['gate_exit_code']) is int
         and reader_manifest_identity['sha256'] == A16_READER_SHA,
         'Exact original aggregate uses byte/SHA descriptors, not invented source/archive fields')
    return dict(schema='a16-original-audit-process-binding-v1',passed=True,
        audit_process_sha256=sha(raws['audit_process']),gate_process_sha256=sha(raws['gate_process']),
        control_summary_sha256=sha(raws['control_summary']),control_source_sha256=CONTROL_SHA,
        full_original_stdout_stderr_bound=True,actual_successful_original_process_recorded=True,
        original_argv_paths_preserved_as_metadata=True,
        current_copy_paths_are_not_original_runtime_attestation=True,
        scientific_process_or_auditor_math_reexecuted=False)
