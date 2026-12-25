"""Read-only artifact and process-custody checks, independent of scientific modules."""
import hashlib
import json
from pathlib import Path

PUBLICATION = '569457c6228035d18fb0c4bfd80e0d13538eab03'
FREEZE = 'bdbb9c93e789c5ae5ae465008a1376d464c769b52636553ebedc259be39171cd'
INVENTORY = '750b3bf5ac695e417edd53afb83897b2983263585a281bd0a028d3fed251706a'
ARCHIVE = 'f5b39e4988b643937cf2320418c2a565e4c24a7d2ae2674f2bb6137b605f6dd0'
PREFIX = 'research/ndu_completion_20261219/low_cost_control_20261220/'
SOURCE = 'source/repo/' + PREFIX + 'raw_f64_actor_native_20261221/'
REMOTE = '/home/qian-qi/hepta-raw96-282018167c22/r2/raw_f64_actor_native_run_20261221'
COMMIT = 'a2bc7dd6d479ca667098b83bc4c9fcce87e92580'
TREE = '483bd62aa58ceab2330a82b7c8ecf1a1ebfb511c'
ARMS = ('confidence', 'state', 'blind')
COUNTS = dict(builds=24, build_api_calls=48, workers=24, calls_attempted=32236,
              calls_returned=32236, calls_verified=32236, diagnostic_calls=8050,
              actor_calls=24186, successes=8496, declared_refusals=23740,
              trace_rows=64472, actor_linear_macs=1835136)
STATUSES = {'0': 8496, '10': 96, '11': 156, '12': 9328, '13': 13000,
            '14': 208, '15': 544, '16': 144, '4294967296': 96,
            '8589934592': 72, '17179869184': 96}


def identity(path):
    h, size = hashlib.sha256(), 0
    with Path(path).open('rb') as stream:
        for data in iter(lambda: stream.read(1 << 20), b''):
            size += len(data)
            h.update(data)
    return dict(bytes=size, sha256=h.hexdigest())


def snapshot(root, check):
    result = {}
    for path in sorted(root.rglob('*')):
        check(not path.is_symlink(), 'No symbolic archive members')
        if path.is_dir():
            continue
        check(path.is_file(), 'Only regular archive members')
        result[path.relative_to(root).as_posix()] = identity(path)
    return result


class Custody:
    def __init__(self, root, inventory, check):
        self.root, self.check = root, check
        check(identity(inventory)['sha256'] == INVENTORY, 'Fixed declared archive inventory')
        self.declared = json.loads(inventory.read_bytes())
        self.before = snapshot(root, check)
        check(self.before == self.declared['files'] and len(self.before) == 1138,
              'Exactly all 1138 original archive members and their byte identities')
        check(sum(v['bytes'] for v in self.before.values()) == self.declared['bytes'] == 91149536,
              'Complete uncompressed byte inventory')
        self.manifests, self.owner_events = 0, 0

    def raw(self, name):
        self.check(name in self.before, 'Read only declared archive members')
        data = (self.root / name).read_bytes()
        self.check(dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()) == self.before[name],
                   'Parsed bytes remain pinned: ' + name)
        return data

    def read(self, name):
        return json.loads(self.raw(name))

    def bound(self, name, expected):
        self.check(self.before[name] == expected, 'Cross-artifact byte binding: ' + name)

    def closed(self, prefix):
        manifest = self.read(prefix + '/MANIFEST.json')
        listed = manifest.get('files', manifest)
        actual = {k[len(prefix) + 1:]: v for k, v in self.before.items()
                  if k.startswith(prefix + '/') and k != prefix + '/MANIFEST.json'}
        self.check(actual == listed, 'Complete nested manifest: ' + prefix)
        if 'output_complete' in manifest:
            self.check(manifest['output_complete'] is True and not manifest.get('snapshot_only', False),
                       'Closed manifest, not a growing snapshot')
        self.manifests += 1

    def successful(self, record, schema, source_identity=None, owned=False):
        c = self.check
        c(record['schema'] == schema and record['passed'] is True and record['exit_code'] == 0,
          'Successful scientific record schema')
        c(record['source_freeze_sha256'] == FREEZE, 'Fixed R2 freeze')
        if source_identity is not None:
            c(record['identity_before'] == record['identity_after'] == source_identity,
              'All 1303 recorded identities are unchanged')
        if owned:
            cleanup = record['descendant_cleanup']
            c(record['output_complete'] is True and record['timed_out'] is False
              and cleanup['complete'] is True and cleanup['final_waitid'] == 'ECHILD'
              and cleanup['observed'] == [], 'Owned process has a closed zero-child terminal')

    def events(self, prefix, final_name):
        c = self.check
        events = [json.loads(line) for line in self.raw(prefix + '/events.jsonl').splitlines()]
        names = ['owner_prepared', 'leader_created', 'leader_observed_unreaped',
                 'group_signal_precondition', 'group_signal_attempt', 'group_signal_result',
                 'leader_reaped', 'adopted_final', final_name]
        c([x['event'] for x in events] == names, 'Complete owner lifecycle order')
        c(all(a['elapsed_seconds'] <= b['elapsed_seconds'] for a, b in zip(events, events[1:])),
          'Monotonic owner event timestamps')
        first, created, seen, pre, signal, delivered, reaped, adopted, final = events
        pid = created['pid_from_popen']
        c(first['initial_waitid'] == 'ECHILD' and first['sigchld_flags'] == 0 and first['subreaper'] is True
          and first['namespace']['pid'] == first['namespace']['pid_for_children'], 'Owner wait prerequisites')
        c(seen['info'] == pre['info'] and seen['info']['si_pid'] == pid and seen['info']['si_code'] == 1
          and seen['info']['si_status'] == 0 and seen['timed_out'] is False, 'Kernel-observed successful leader')
        c(pre['group_from_getpgid'] == pre['session_from_getsid'] == pre['leader_pid_from_popen'] == pid
          and pre['leader_unreaped'] is True and pre['namespace'] == first['namespace'], 'Owned process group')
        c(signal['pgid'] == pid and signal['signal'] == 'SIGKILL'
          and delivered['result'] in ('syscall_success', 'ESRCH_after_terminal_leader')
          and reaped['exit_code'] == 0, 'Final group cleanup and reap')
        c(adopted['complete'] is True and adopted['final_waitid'] == 'ECHILD' and adopted['observed'] == []
          and final['passed'] is True and final['output_complete'] is True, 'No uncollected descendants')
        self.owner_events += len(events)

    def sources_and_outer(self):
        c = self.check
        c(self.before[SOURCE + 'SOURCE_FREEZE.json']['sha256'] == FREEZE, 'Published freeze bytes')
        frozen = self.read(SOURCE + 'SOURCE_FREEZE.json')
        ids = frozen['identity']
        c(len(ids) == 1303, 'Fixed recorded dependency closure')
        materialized = 0
        helpers = {'native_identity.py': 'quantized_actor_native_20261221/', 'ownership.py': 'hia_wrapper_v2_20261221/'}
        for name, expected in ids.items():
            if name.startswith('source/'):
                target = SOURCE + name.removeprefix('source/')
            elif name.startswith('helper/'):
                short = name.removeprefix('helper/')
                target = 'source/repo/' + PREFIX + helpers[short] + short
            elif name.startswith('compiler/'):
                target = 'compiler_frozen_subset/' + name.removeprefix('compiler/')
            elif name.startswith('profiles/'):
                target = name
            else:
                continue
            self.bound(target, expected)
            materialized += 1
        c(materialized == 48, '18 sources, two helpers, eight compiler files, 20 profile files')
        for prefix in ('run', 'execution', 'run/qualification'):
            self.closed(prefix)
        outer, collector = self.read('run/RESULT.json'), self.read('execution/RESULT.json')
        self.successful(outer, 'hepta.raw-f64-actor-native.overall.v1', ids, owned=True)
        self.events('run', 'outer_final')
        c(outer['publication'] == PUBLICATION and outer['driver_exit_code'] == 0, 'Fixed successful outer publication')
        published = outer['published_before']
        c(published == outer['published_after'] and len(published) == 21, '21 published blobs stay unchanged')
        for name, expected in published.items():
            self.bound('source/repo/' + name, expected)
        c(collector['passed'] is True and collector['collector_exit_code'] == collector['actual_outer_exit_code'] == 0
          and collector['actual_outer_wait_confirmed'] is True and collector['outer_closed_confirmed'] is True
          and collector['output_complete'] is True and collector['snapshot_only'] is False
          and collector['publication'] == PUBLICATION and collector['source_freeze_sha256'] == FREEZE,
          'True collector wait and closed-output gates')
        c(collector['identity_before'] == collector['identity_after'] == {'repo/' + k: v for k, v in published.items()},
          'Collector source-byte closure')
        for name in ('manifest', 'result'):
            self.bound('run/' + name.upper() + '.json', collector['outer_' + name])
        terminal = self.read('execution/OUTER_TERMINAL.json')
        c(terminal['publication'] == PUBLICATION and terminal['actual_popen_wait_return'] == 0
          and terminal['kernel_expected_returncode'] == collector['kernel_expected_returncode'] == 0
          and terminal['kernel_terminal'] == collector['outer_waitid_terminal']
          and terminal['kernel_terminal']['si_pid'] == terminal['pid']
          and terminal['kernel_terminal']['si_code'] == 1 and terminal['kernel_terminal']['si_status'] == 0,
          'WNOWAIT observation and actual Popen.wait agree')
        for stream in ('stdout', 'stderr'):
            self.bound('execution/outer.' + stream, terminal[stream])
        tool = self.read('source/transport/TOOL_SCIENCE_TERMINAL.json')
        c(not tool.get('isError'), 'Authoritative terminal tool succeeded')
        status = json.loads(next(x['text'] for x in tool['content'] if x['type'] == 'text'))
        c(status['job_id'] == '1a298d9718c-d253-3c15' and status['state'] == 'succeeded' and status['exit_code'] == 0
          and status['output_complete'] is True and status['output_durable'] is True
          and status['terminal_publication_confirmed'] is True and status['timed_out'] is False,
          'Durable upstream true terminal')
        tool = self.read('source/transport/TOOL_SCIENCE_READ.json')
        c(not tool.get('isError'), 'Authoritative read tool succeeded')
        logs = json.loads(next(x['text'] for x in tool['content'] if x['type'] == 'text'))
        c(logs['job_id'] == status['job_id'], 'Raw tool log job binding')
        for stream in ('stdout', 'stderr'):
            value = logs[stream]
            data = bytes.fromhex(value['bytes_hex'])
            c(value['offset'] == 0 and value['eof'] is True and len(data) == value['size'] == value['next_offset']
              and data.decode() == value['text'] and status['log_bytes'][stream]['stored'] == len(data),
              'Complete lossless tool log stream')
        c(logs['stderr']['size'] == 0, 'No upstream stderr')
        r1 = self.read('r1_failure_link/raw_f64_actor_native_run_20261221/RESULT.json')
        c(r1['passed'] is False and r1['exit_code'] == r1['driver_exit_code'] == 1
          and r1['publication'] == 'ae5daf37c6e5bd1ef532db27e03d8fafd9df0c82', 'R1 failure retained separately')
        r1_wait = self.read('r1_failure_link/execution/science_v1/OUTER_TERMINAL.json')
        c(r1_wait['actual_popen_wait_return'] == r1_wait['kernel_expected_returncode'] == 1
          and r1_wait['kernel_terminal']['si_code'] == 1 and r1_wait['kernel_terminal']['si_status'] == 1,
          'R1 actual failing waiter is preserved')
        r1_driver = json.loads(self.raw('r1_failure_link/raw_f64_actor_native_run_20261221/stdout.log'))
        c(r1_driver['passed'] is False and r1_driver['exit_code'] == 1
          and r1_driver['counts']['calls_verified'] == 5412 and r1_driver['counts']['actor_calls'] == 0
          and r1_driver['counts']['actor_linear_macs'] == 0, 'R1 completed prefix and zero actor work')
        return frozen, outer, collector

    def stage(self, role, name, driver, ids):
        c = self.check
        prefix = 'run/qualification/stages/' + role + '_' + name
        completion = 'run/qualification/completions/' + role + '_' + name + '.json'
        self.bound(completion, driver['caller_receipts'][role + '_' + name])
        caller = self.read(completion)
        c(caller['schema'] == 'hepta.raw-f64-actor-native.stage-caller.v1' and caller['passed'] is True
          and caller['actual_exit_code'] == 0 and caller['timed_out'] is False
          and caller['role'] == role and caller['target_id'] == name and caller['source_freeze_sha256'] == FREEZE
          and caller['stage_directory'] == REMOTE + '/qualification/stages/' + role + '_' + name
          and caller['child_directory'] == caller['stage_directory'] + '/inner', 'Actual stage caller termination')
        for stream in ('stdout', 'stderr'):
            self.bound('run/qualification/logs/' + role + '_' + name + '.' + stream + '.log', caller[stream])
        self.closed(prefix)
        self.closed(prefix + '/inner')
        stage, child = self.read(prefix + '/RESULT.json'), self.read(prefix + '/inner/RESULT.json')
        self.successful(stage, 'hepta.raw-f64-actor-native.owned-stage.v1', ids, owned=True)
        self.successful(child, 'hepta.raw-f64-actor-native.' + role + '.v1', ids)
        self.events(prefix, 'owned_stage_final')
        c(stage['child_exit_code'] == 0 and stage['role'] == role and stage['target_id'] == child['target_id'] == name
          and child['target'] == driver['targets'][name] and stage['command'] == caller['command'][2:]
          and child['command'] == stage['child_command'][2:], 'Stage, child and command bindings')
        for part in ('manifest', 'result'):
            self.bound(prefix + '/' + part.upper() + '.json', caller['stage_' + part])
            self.bound(prefix + '/inner/' + part.upper() + '.json', caller['child_' + part])
            c(stage['child_' + part] == caller['child_' + part], 'Owner child binding')
        return prefix + '/inner', caller, child
