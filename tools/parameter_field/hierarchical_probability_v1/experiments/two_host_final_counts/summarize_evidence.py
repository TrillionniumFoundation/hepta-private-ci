"""Build a cost account from retained runtime receipts without new science."""
from datetime import datetime, timezone
from pathlib import Path
from fractions import Fraction
import hashlib
import json

directory = Path(__file__).resolve().parent


def read(name):
    return json.loads((directory/name).read_bytes())


def text_json(raw):
    return json.loads('\n'.join(x['text'] for x in raw['content'] if x['type']=='text'))


def timestamp(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')).timestamp()


launches = {host: read('launch_'+host+'.json') for host in ('rog','desktop')}
statuses = {host: read('status_'+host+'.json') for host in launches}
downloads = {host: read('download_'+host+'.json') for host in launches}
workers = {host: read('collected/'+host+'/shard_receipt.json') for host in launches}
bootstraps = {host: read('collected/'+host+'/bootstrap_receipt.json') for host in launches}
frozen = read('FROZEN.json')
collector = read('collector_verification.json')
collector_execution = read('collector_execution_receipt.json')
files = read('download_verification.json')
hardware = read('hardware_receipts.json')
protocol = read('PROTOCOL.json')
for host in launches:
    status = text_json(statuses[host]['raw'])
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert status['output_complete'] and status['output_durable']
    assert not status['automatic_retry'] and not status['cancelled'] and not status['timed_out']
    assert bootstraps[host]['worker_returncode'] == 0
    assert bootstraps[host]['stdin_bytes'] == frozen['requests'][host]['bytes']
    assert bootstraps[host]['stdin_sha256'] == frozen['requests'][host]['sha256']
    assert bootstraps[host]['bundle_manifest_sha256'] == frozen['bundle_manifest_sha256']
first_launch = min(timestamp(r['request_started']) for r in launches.values())
last_launch = max(timestamp(r['request_ended']) for r in launches.values())
first_download = min(timestamp(r['request_started']) for r in downloads.values())
last_download = max(timestamp(r['request_ended']) for r in downloads.values())
science_begin = min(timestamp(r['start_utc']) for r in workers.values())
science_end = max(timestamp(r['end_utc']) for r in workers.values())
overlap = max(0, min(timestamp(r['end_utc']) for r in workers.values())
                 - max(timestamp(r['start_utc']) for r in workers.values()))
end = timestamp(collector_execution['end_utc'])
account = {'schema': 'hepta.two-host-digits.end-to-end-cost.v1', 'status': 'verified',
    'task': protocol['task'],
    'observed_interval_start_utc': hardware['task_started'],
    'verified_end_utc': collector_execution['end_utc'],
    'first_hardware_request_to_verified_seconds': end-timestamp(hardware['task_started']),
    'frozen_protocol_to_verified_seconds': end-timestamp(frozen['frozen_at_utc']),
    'launch_dispatch_to_collector_verified_seconds': end-first_launch,
    'parallel_launch_call_window_seconds': last_launch-first_launch,
    'parallel_download_call_window_seconds': last_download-first_download,
    'launch_dispatch_to_last_artifact_download_seconds': last_download-first_launch,
    'first_worker_start_to_last_worker_end_seconds_cross_host_UTC': science_end-science_begin,
    'worker_science_interval_overlap_seconds_cross_host_UTC': overlap,
    'local_collector_process_wall_seconds': collector_execution['wall_seconds'],
    'programmatic_preparation_wall_seconds_after_imports': frozen['prepare_wall_seconds'],
    'scope': {'hardware_to_verified': 'includes source/protocol preparation, ENOSPC recovery and orchestration gaps',
              'launch_to_verified': 'includes upload, dispatch, remote work, observation, download and full collector',
              'roundtrip': 'application tool roundtrip, not pure network-transfer time',
              'cross_host_clock': 'host UTC stamps not independently clock-synchronized; local request elapsed is authoritative',
              'byte_scope': 'logical stdin/artifact/tool-text bytes; TCP/TLS/MCP envelope traffic not measured'},
    'bytes': {'decoded_bundle_per_host': frozen['decoded_bundle_bytes'],
              'decoded_bundle_both_hosts': 2*frozen['decoded_bundle_bytes'],
              'base64_request_stdin_total': sum(r['bytes'] for r in frozen['requests'].values()),
              'bootstrap_source_argv_total_utf8': 2*len((directory/'bootstrap.py').read_bytes()),
              'raw_count_download_total': sum(r['raw_count_bytes'] for r in files.values()),
              'raw_counts_and_receipts_download_total': sum(r['downloaded_file_bytes'] for r in files.values()),
              'download_response_text_total': sum(r['logical_tool_response_text_bytes'] for r in files.values()),
              'duplicate_stdout_download_total': sum(len((directory/'collected'/h/'stdout.log').read_bytes()) for h in launches)},
    'hosts': {host: {
       'job_id': text_json(launches[host]['raw'])['job']['id'],
       'idempotency_key': launches[host]['idempotency_key'],
       'durable_state': text_json(statuses[host]['raw'])['state'],
       'automatic_retry': False, 'science_executions': 1,
       'cpu': workers[host]['cpu_model'], 'python': workers[host]['python'],
       'samples': workers[host]['rows_assigned'], 'raw_W': workers[host]['raw_weight'],
       'launch_with_upload_roundtrip_seconds': launches[host]['roundtrip_seconds'],
       'remote_bootstrap_total_wall_seconds': bootstraps[host]['bootstrap_wall_seconds'],
       'remote_input_prepare_wall_seconds': bootstraps[host]['preparation_wall_seconds'],
       'worker_admission_wall_seconds': workers[host]['cost']['admission_wall_seconds'],
       'worker_count_wall_seconds': workers[host]['cost']['count_wall_seconds'],
       'worker_count_cpu_seconds': workers[host]['cost']['count_cpu_seconds'],
       'worker_total_wall_seconds_after_imports': workers[host]['cost']['worker_wall_seconds_after_imports'],
       'status_roundtrip_seconds': statuses[host]['roundtrip_seconds'],
       'raw_artifact_download_roundtrip_seconds': downloads[host]['roundtrip_seconds'],
       'budgeted_operations_including_admission': workers[host]['budget']['arithmetic_operations'],
       'stdin_bytes': frozen['requests'][host]['bytes'],
       'raw_count_bytes': files[host]['raw_count_bytes'],
       'decoded_bundle_bytes': bootstraps[host]['decoded_bundle_bytes']} for host in launches},
    'claims': {'real_two_host_heterogeneous_CPU_shards': True,
               'complete_fixed_data_count_aggregation_verified': True,
               'simultaneous_scientific_execution_demonstrated': overlap > 0,
               'end_to_end_speedup_demonstrated': False,
               'privacy_preserving_decentralization_demonstrated': False,
               'native_HIA_execution': False},
    'blockers_observed': [
      {'item':'shared_workspace_ENOSPC','resolution':'coordinator-authorized independent /tmp tmpfs; originals retained'},
      {'item':'first_ROG_hardware_snapshot_connection_closed','resolution':'read-only retry succeeded; no science retried'},
      {'item':'dispatch_cost_dominates_subsecond_shard','status':'open for efficient production execution'},
      {'item':'unequal_hardware_static_1_to_3_partition','status':'correctness established; optimal balance unproven'},
      {'item':'full_dataset_disclosure_and_recomputing_verifier','status':'privacy/performance requirements remain separate'}]}
with (directory/'cost_account.json').open('x') as stream:
    json.dump(account,stream,indent=2)
print(json.dumps(account,indent=2))
