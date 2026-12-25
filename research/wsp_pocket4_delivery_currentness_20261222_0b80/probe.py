"""One bounded currentness read of existing state and small checkpoint files."""
import datetime
import hashlib
import json
import os
from pathlib import PurePosixPath
import re
import resource
import signal
import stat
import sys
import time

EVENT = 'wsp0b80-pocket4-currentness-delivery-observation-v2'
ROOT = '/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533'
ARTIFACT = ROOT + '/candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact'
BASE = '/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67'
FILES = (
    ('control', ROOT + '/control/status.json', 131072, '5b7a70291238c836eb2651a94f4ab3d77006b51bde3900897a25674468ac545d'),
    ('input', ROOT + '/input/status.json', 16384, '89cbd4b5d0c04a88570f5dee92b5c98cd31bd458b1ec45e55d6134ac5f49d9bf'),
    ('candidate', ARTIFACT + '/candidate.json', 262144, '4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9'),
    ('base_manifest', BASE + '/base-manifest.json', 4096, '3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701'),
    ('adapter', ARTIFACT + '/adapter.safetensors', 16384, '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'),
)
TOTAL_READ_CAP = 430080
OUTPUT_CAP = 32768
OLD_CANDIDATE = '8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a'
OLD_PARENT = '76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6'
read_bytes = emitted_bytes = 0


class Rejected(Exception):
    pass


def need(value, code):
    if not value:
        raise Rejected(code)


def emit(value):
    global emitted_bytes
    raw = (json.dumps(value, sort_keys=True, allow_nan=False) + '\n').encode()
    need(emitted_bytes + len(raw) <= OUTPUT_CAP, 'STDOUT_CAP')
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    emitted_bytes += len(raw)


def metadata(s):
    return dict(dev=s.st_dev, ino=s.st_ino, bytes=s.st_size, uid=s.st_uid,
                gid=s.st_gid, mode=stat.S_IMODE(s.st_mode), nlink=s.st_nlink,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)


def fixed_open(path, flags):
    parts = PurePosixPath(path).parts
    need(parts[0] == '/' and '..' not in parts and len(parts) <= 24, 'FIXED_ABSOLUTE_PATH')
    parent = os.open('/', os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        for part in parts[1:-1]:
            child = os.open(part, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                            dir_fd=parent)
            os.close(parent)
            parent = child
        return os.open(parts[-1], flags | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
    finally:
        os.close(parent)


def read_fixed(path, cap):
    global read_bytes
    fd = fixed_open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOATIME)
    try:
        before = metadata(os.fstat(fd))
        need(stat.S_ISREG(os.fstat(fd).st_mode) and before['uid'] == 1000
             and before['nlink'] == 1 and not before['mode'] & 2, 'OWNED_REGULAR_FILE')
        need(0 <= before['bytes'] <= cap, 'FILE_EXTENT_CAP')
        remaining = before['bytes']
        chunks = []
        while remaining:
            chunk = os.read(fd, min(remaining, 65536))
            read_bytes += len(chunk)
            need(read_bytes <= TOTAL_READ_CAP and bool(chunk), 'BOUNDED_COMPLETE_READ')
            chunks.append(chunk)
            remaining -= len(chunk)
        after = metadata(os.fstat(fd))
        need(before == after, 'DESCRIPTOR_CHANGED')
        return b''.join(chunks), before
    finally:
        os.close(fd)


def json_object(raw):
    def unique(items):
        result = {}
        for k, v in items:
            need(k not in result, 'DUPLICATE_JSON_KEY')
            result[k] = v
        return result
    value = json.loads(raw, object_pairs_hook=unique,
                       parse_constant=lambda _: need(False, 'NONFINITE_JSON'))
    need(type(value) is dict, 'JSON_OBJECT_REQUIRED')
    return value


def select(obj, specification):
    """Copy only explicit scalar fields. Unknown strings and fields never leave."""
    result = {}
    if type(obj) is not dict:
        return result
    for name, kind in specification.items():
        if name not in obj:
            continue
        value = obj[name]
        if kind == 'integer' and type(value) is int and abs(value) < 1 << 63:
            result[name] = value
        elif kind == 'bool' and type(value) is bool:
            result[name] = value
        elif kind == 'id' and type(value) is str and re.fullmatch('[0-9a-f]{64}', value):
            result[name] = value
        elif kind == 'code' and type(value) is str and re.fullmatch('[A-Z][A-Z0-9_]{0,95}', value):
            result[name] = value
    return result


def project(role, obj):
    if role == 'control':
        out = select(obj, {'at_ms':'integer', 'state':'code', 'last_candidate_id':'id',
            'worker_lease_acquired':'bool', 'old_mlp_training_enabled':'bool',
            'automatic_trading':'bool', 'broker_orders_sent':'integer',
            'training_data_refresh_performed':'bool'})
        out['job_counts'] = select(obj.get('job_counts'),
            {k:'integer' for k in ('ADMITTED','RUNNING','COMPLETED','FAILED')})
        out['latest_candidate_registration'] = select(obj.get('latest_candidate_registration'),
            {'checked_at_ms':'integer','candidate_id':'id','parent_id':'id','state':'code',
             'future_observations':'integer','trial_allocated':'bool','registration_is_performance_result':'bool'})
        out['training_lineage'] = select(obj.get('training_lineage'),
            {'completed_jobs_are_cumulative_updates':'bool','optimizer_reset_each_job':'bool',
             'optimizer_reset_between_epochs':'bool'})
        blockers = obj.get('current_blockers', [])
        need(type(blockers) is list and len(blockers) <= 32, 'BLOCKER_LIST_BOUND')
        out['current_blockers'] = [x for x in blockers if type(x) is str and
                                  re.fullmatch('[A-Z][A-Z0-9_]{0,95}', x)]
        out['redacted_blocker_entries'] = len(blockers) - len(out['current_blockers'])
        return out
    if role == 'input':
        out = select(obj, {'at_ms':'integer','child_pid':'integer','child_exit':'integer',
                          'process_state':'code','broker_orders_sent':'integer','source_data_deleted':'bool'})
        health = obj.get('data_health', {})
        out['data_health'] = select(health, {'at_ms':'integer','data_state':'code',
            'quote_age_ms':'integer','quote_fresh_now':'bool','last_valid_quote_unknown':'bool',
            'prior_regular_session_outage_unrecovered':'bool'})
        if type(health) is dict:
            out['current_segment_counts'] = select(health.get('current_segment_counts'),
                {k:'integer' for k in ('FAILURE','QUOTE')})
            out['collector_progress'] = select(health.get('collector_progress'),
                {'at_ms':'integer','capture_records':'integer','consecutive_failures':'integer',
                 'completed':'bool','quote_fresh_at_snapshot':'bool'})
        return out
    if role == 'candidate':
        out = select(obj, {'candidate_id':'id','parent_id':'id','adapter_sha256':'id','base_id':'id'})
        out['window'] = select(obj.get('window'), {k:'integer' for k in
            ('training_end_ms','validation_start_ms','validation_end_ms')})
        out['objective'] = select(obj.get('objective'),
            {'max_rows':'integer','max_steps':'integer','optimizer_reset_each_job':'bool',
             'optimizer_reset_between_epochs':'bool','primary_horizon_seconds':'integer'})
        out['candidate_id_equal_previous'] = obj.get('candidate_id') == OLD_CANDIDATE
        out['parent_id_equal_previous'] = obj.get('parent_id') == OLD_PARENT
        return out
    return {'projection':'hash_and_metadata_only'}


def alarm_handler(_signum, _frame):
    raise Rejected('WALL_ALARM')


def main():
    started = time.monotonic()
    cpu = time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(5)
    output = {'event':EVENT,'schema':'hepta-pocket4-currentness-metadata-v1',
              'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'files':[], 'failures':[], 'atomic_across_files':False,
              'base_content_bytes':0,'new_memory_probe':False,'systemctl_or_proc_reads':0,
              'Torch_imports':0,'model_calls':0,'training_or_service_actions':0,
              'broker_or_network_actions':0,'production_writes':0,
              'configured_paths_only':True, 'whole_project_future_count_claimed':False}
    try:
        protocol = json.loads(sys.argv[1])
        command_index = sys.orig_argv.index('-c')
        source = sys.orig_argv[command_index + 1].encode()
        need(protocol['event'] == EVENT and protocol['status'] == 'FROZEN_APPROVED_ONCE'
             and protocol['source_sha256'] == hashlib.sha256(source).hexdigest()
             and protocol['source_bytes'] == len(source), 'ACTUAL_SOURCE_AND_APPROVAL')
        need(os.getuid() == os.geteuid() == 1000 and sys.platform == 'linux', 'OPERATOR_IDENTITY')
        emit({'event':EVENT,'kind':'START','source_sha256':hashlib.sha256(source).hexdigest()})
        for role, path, cap, old_sha in FILES:
            row = {'role':role,'path':path,'read_cap':cap}
            try:
                raw, before = read_fixed(path, cap)
                digest = hashlib.sha256(raw).hexdigest()
                row.update(identity=before,sha256=digest,previous_sha256=old_sha,
                           same_bytes_as_previous=digest == old_sha,descriptor_stable=True)
                if role != 'adapter':
                    row['projection'] = project(role, json_object(raw))
            except (OSError, ValueError, Rejected) as exc:
                if type(exc) is Rejected and str(exc) == 'WALL_ALARM':
                    raise
                row['failure'] = (str(exc) if type(exc) is Rejected else
                                  'OS_ERROR_' + str(exc.errno) if isinstance(exc,OSError) else 'JSON_OR_VALUE_ERROR')
                output['failures'].append(role)
            output['files'].append(row)
        by_role = {row['role']:row for row in output['files']}
        latest = by_role.get('control', {}).get('projection', {}).get('last_candidate_id')
        observed = by_role.get('candidate', {}).get('projection', {}).get('candidate_id')
        output['fixed_candidate_matches_latest_recorded_id'] = (
            latest == observed if latest is not None and observed is not None else None)
        path = BASE + '/model.safetensors'
        fd = fixed_open(path, os.O_PATH)
        try:
            s = os.fstat(fd)
            need(stat.S_ISREG(s.st_mode), 'BASE_REGULAR_STAT_ONLY')
            output['base_stat_only'] = dict(path=path,identity=metadata(s),content_bytes=0,
                                           matches_previous_size=s.st_size == 643835514)
        finally:
            os.close(fd)
    except BaseException as exc:
        output['failures'].append('EVENT')
        output['failure_code'] = (str(exc) if type(exc) is Rejected else
                                 'OS_ERROR_' + str(exc.errno) if isinstance(exc,OSError) else type(exc).__name__)
    output.update(complete=not output['failures'],read_bytes=read_bytes,
                  cpu_before_result=time.process_time()-cpu,wall_before_result=time.monotonic()-started)
    emit(output)
    emit({'event':EVENT,'kind':'TERMINAL','complete':output['complete'],
          'read_bytes':read_bytes,'stdout_bytes_before_terminal':emitted_bytes})
    need(time.monotonic()-started < 5 and time.process_time()-cpu <= 3, 'POST_FLUSH_BUDGET')
    return 0 if output['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
