"""Check only two original native metadata records against the v2 binding API."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

import comparison_inputs as inp


ROOT=Path(__file__).resolve().parent
REQUEST_MAP={'request_id':'/result/request_id','job_id':'/result/adapter_job_id'}
TERMINAL_MAP={
    'job_id':'/job_id','payload_sha256':'/payload_sha256','endpoint':'/endpoint',
    'kernel_id':'/kernel_id','session_id':'/session_id','state':'/cloud_receipt/state',
    'exit_code':'/cloud_receipt/exit_code',
    'execution_stopped':'/cloud_receipt/cloud_execution_stopped',
    'process_group_alive':'/cloud_receipt/cloud_process_group_alive'}


def write_new(path, raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw)


def qualify(args, progress):
    inputs=inp.Inputs()
    manifest_item=inputs.descriptor(ROOT/'SOURCE_MANIFEST.json',args.source_manifest_sha256,32768)
    manifest=inputs.json(manifest_item,32768)
    inp.need(set(manifest['files'])==inp.SOURCES,'Exact four-file comparison closure')
    for name,identity in manifest['files'].items():
        inputs.read(dict(path=str(ROOT/name),**identity),262144)
    own=(ROOT/'qualify_native_binding.py').read_bytes()
    progress.append('exact_current_comparison_source_closure')
    original={
        'request_record':inputs.descriptor(args.request_record,args.request_sha256,2*1024**2),
        'terminal_record':inputs.descriptor(args.terminal_record,args.terminal_sha256,2*1024**2)}
    request=inputs.json(original['request_record'],2*1024**2)
    status=inputs.json(original['terminal_record'],2*1024**2)
    identity={key:status[key] for key in ('job_id','payload_sha256','endpoint','kernel_id','session_id')}
    inp.need(request['result']['request_id']==args.request_id,'Externally fixed request identity')
    inp.need(request['result']['adapter_job_id']==status['job_id'],'Same job in two unchanged originals')
    progress.append('separately_SHA_bound_execute_and_native_status_originals')
    plan=dict(request_id=args.request_id,runtime_pointer_maps=dict(
        request=REQUEST_MAP,dispatch=dict(inp.DISPATCH_MAPPING),terminal=TERMINAL_MAP))
    binding=inp.runtime_binding(inputs,original,plan,args.reference_freeze_utc,identity)
    progress.append('actual_native_field_maps_and_numeric_dispatch_binding')
    try:
        inp.runtime_binding(inputs,original,plan,'2100-01-01T00:00:00Z',identity)
    except ValueError:
        progress.append('late_reference_time_is_rejected')
    else:
        raise ValueError('Late synthetic reference did not reject historical dispatch')
    inputs.postcheck()
    inp.need((ROOT/'qualify_native_binding.py').read_bytes()==own,'Metadata qualifier source unchanged')
    progress.append('source_and_original_metadata_postchecks')
    return dict(
        source_manifest_sha256=args.source_manifest_sha256,
        qualifier_source=dict(bytes=len(own),sha256=inp.sha(own)),
        comparison_sources=manifest['files'],
        original_metadata={key:{k:value[k] for k in ('bytes','sha256')}
                           for key,value in original.items()},
        request_id_sha256=inp.sha(args.request_id.encode()),
        native_identity_sha256=inp.sha(inp.canonical(identity)),
        runtime_pointer_maps=plan['runtime_pointer_maps'],
        qualification_only_reference_freeze_utc=args.reference_freeze_utc,
        recorded_dispatch_unix_seconds=binding['recorded_dispatch_unix_seconds'],
        recorded_dispatch_seconds_exact_ratio=binding['recorded_dispatch_seconds_exact_ratio'],
        recorded_reference_seconds_exact_ratio=binding['recorded_freeze_seconds_exact_ratio'],
        original_record_bytes_modified=False,
        derived_record_misrepresented_as_native=False,
        formal_three_request_freeze_or_dispatch_qualified=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('request-record','terminal-record','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    for name in ('request-sha256','terminal-sha256','request-id','source-manifest-sha256','reference-freeze-utc'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args()
    output=args.output.absolute()
    inp.need(output.resolve()==output and not output.exists(),'New canonical output directory')
    output.mkdir(mode=0o700,parents=False)
    started,progress=time.monotonic(),[]
    report=dict(schema='natural-comparison-native-metadata-qualification-v2',passed=False,
        scientific_archive_or_bank_opened=False,natural_tree_or_quality_read=False,
        ML_or_producer_imported=False,model_or_training_executed=False,
        scope='Only source identities and two original native execution-metadata JSONs; a test reference time is not the prospective three-training-request freeze.')
    try:
        report.update(qualify(args,progress))
        report['passed']=True
    except BaseException as error:
        raw=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
        write_new(output/'FAILURE_TRACEBACK.private.txt',raw)
        report.update(failure_type=type(error).__name__,failure_message_sha256=inp.sha(str(error).encode()))
    report.update(checks_completed=len(progress),checks=progress,wall_seconds=time.monotonic()-started)
    write_new(output/'QUALIFICATION.json',inp.canonical(report))
    print(json.dumps(dict(passed=report['passed'],checks_completed=len(progress)),sort_keys=True))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
