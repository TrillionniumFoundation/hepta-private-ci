"""Use the already frozen create-only retainer, with explicit NEW completion."""
import os
from pathlib import Path
import sys
import traceback

from eval_common import *

PREFIX_BYTES=120*1024**2
PREFIX_FILES=176
TOTAL_BYTES=128*1024**2
TOTAL_FILES=192


def initialize(output,bound,admission):
    # The caller owns the retainer before the first write, including a failed prefix.
    output.write('REQUEST.original.json',bound['originals']['request'],65536)
    names=dict(archive='originals/scientific.zip',configuration='originals/configuration.json',
        build_receipt='originals/build_receipt.json',native_precollect_gate='originals/native_precollect_gate.json')
    for key,name in names.items():
        output.write(name,bound['originals'][key],98041856 if key=='archive' else 65536)
    for name,raw in sorted(admission['originals'].items()):
        output.write('source/'+name,raw,262144)
    output.json('SOURCE_BEFORE.json',admission['identities'],262144)
    output.json('INPUTS_BEFORE.json',bound['records'],65536)
    need(output.total<=PREFIX_BYTES and len(output.attempts)<=PREFIX_FILES,'Predeclared finite finalization reserve')
    return output


def error_record(output,label,error):
    rendered=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
        max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format(chain=True))
    sys.stderr.write(rendered);sys.stderr.flush()
    raw=rendered.encode('utf-8')
    # Never truncate or replace any original traceback. Oversize is a retention failure.
    item=output.write('errors/'+label+'.traceback.original.txt',raw,8*1024**2)
    value=dict(stage=label,type=type(error).__name__,full_original_traceback=item,
        no_traceback_truncation=True)
    output.json('errors/'+label+'.json',value,65536)
    return value


def failure_override(output,error):
    """No success can survive a later finalization failure; preserve every prefix."""
    try:
        rendered=''.join(traceback.format_exception(type(error),error,error.__traceback__))
        sys.stderr.write(rendered);sys.stderr.flush()
        trace=dict(bytes=len(rendered.encode()),sha256=sha(rendered.encode()))
    except BaseException:
        trace=None
    value=dict(schema='fixed-eval-independent-finalization-failure-v1',passed=False,
        completion_invalid=True,error_type=type(error).__name__,traceback_identity=trace,
        original_stderr_must_be_retained=True)
    try:
        observed=output.inventory()
        value['complete_existing_namespace_observation']=observed
    except BaseException as caught:
        value['inventory_failure_type']=type(caught).__name__
    raw=canonical(value)
    need(len(raw)<=262144,'Bounded complete failure-override metadata')
    path=output.root/'FINALIZATION_FAILURE.private.json'
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:
        need(f.write(raw)==len(raw),'Complete failure override')
        f.flush();os.fsync(f.fileno())
    directory=os.open(output.root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory)
    finally:os.close(directory)


def finish(output,result,passed):
    need(type(passed) is bool,'Explicit terminal success flag')
    need(output.total<=PREFIX_BYTES and len(output.attempts)<=PREFIX_FILES,
         'Finite finalization reserve remains before result/manifest')
    result=dict(result,passed=False,completion_state='pending_finalization',
        numerical_checks_passed=passed,
        independent_model_or_encoder_or_actor_execution=False,
        original_native_gate_reexecuted=False)
    result_item=output.json('RESULT.private.json',pack(result),2*1024**2)
    listing=output.finish(require_complete=True)
    terminal=dict(schema='fixed-eval-independent-complete-audit-terminal-v1',
        passed=passed,mode=MODE,source_manifest_sha256=result['source_manifest_sha256'],
        request_sha256=result['request_sha256'],original_archive_sha256=result['original_archive_sha256'],
        result=result_item,output_manifest=listing,
        complete_private_originals=True,original_upstream_outcome_modified=False,
        output_cap_bytes=TOTAL_BYTES,output_cap_files=TOTAL_FILES,
        real_process_exit_and_native_logs_still_required=True)
    output.json('TERMINAL.private.json',terminal,65536)
    final=output.inventory()
    need(final['all_attempts_complete_and_unchanged'],'Final marker and all original bytes durable and complete')
    directory=os.open(output.root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory)
    finally:os.close(directory)
    return terminal
