"""One real owned fixed-lambda solve of sealed TRAIN bytes. No new fitting or TEST."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import sqlite3
import stat
import sys
import time
import traceback
import types
import zipfile
import io

sys.dont_write_bytecode = True


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def checked_file(path, expected, maximum=8 << 20):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and path.resolve(strict=True) == path
         and before.st_uid in (0, os.getuid()) and before.st_nlink == 1
         and not before.st_mode & 0o022 and before.st_size <= maximum,
         'ordinary pinned input: ' + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
         == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         'input changed during read: ' + str(path))
    need(pin(raw) == expected, 'input pin: ' + str(path))
    return raw


def package_identity(root):
    hashes, total = {}, 0
    package = root / 'hepta'
    need(package.is_dir() and package.resolve(strict=True) == package, 'fixed Hepta source')
    for path in sorted(package.rglob('*')):
        need(not path.is_symlink() and '__pycache__' not in path.parts
             and path.suffix != '.pyc', 'source bytecode or symlink')
        if path.is_dir():
            continue
        raw = path.read_bytes()
        total += len(raw)
        need(path.is_file() and len(hashes) < 2048 and total <= 64 << 20,
             'Hepta source extent')
        hashes[str(path.relative_to(root))] = hashlib.sha256(raw).hexdigest()
    return hashlib.sha256(canonical(hashes)).hexdigest()


def snapshot_files(root):
    result = {}
    for path in sorted(root.rglob('*')):
        need(not path.is_symlink(), 'unexpected output symlink')
        if path.is_dir():
            continue
        need(path.is_file() and path.stat().st_size <= 8 << 20, 'output file limit')
        result[str(path.relative_to(root))] = pin(path.read_bytes())
    return result


def extract_service(archive, manifest, destination):
    expected = {name: value for name, value in manifest['members'].items()
                if name.startswith('run_q1/service/')}
    need(len(expected) == 68 and sum(v['bytes'] for v in expected.values()) == 6938890,
         'original complete service extent')
    need(set(n for n in expected if '/artifacts/' not in n)
         == {'run_q1/service/state.sqlite3'}, 'original closed SQLite namespace')
    destination.mkdir(mode=0o700, exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        need(len(z.namelist()) == len(set(z.namelist())) == 155
             and set(z.namelist()) == set(manifest['members']) | {'MANIFEST.json'},
             'complete archive member set')
        for name, identity in expected.items():
            info = z.getinfo(name)
            need(not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16),
                 'ordinary archived service file')
            suffix = name[len('run_q1/service/'):]
            path = PurePosixPath(suffix)
            need(not path.is_absolute() and all(s not in ('', '.', '..') for s in path.parts),
                 'relative service member')
            raw = z.read(info)
            need(pin(raw) == identity, 'service member pin')
            target = destination.joinpath(*path.parts)
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            target.chmod(0o600)
    restored = snapshot_files(destination)
    need(restored == {n[len('run_q1/service/'):]: v for n, v in expected.items()},
         'complete service restored byte identity')
    db = sqlite3.connect('file:' + str(destination / 'state.sqlite3') + '?mode=ro&immutable=1', uri=True)
    try:
        need(all(db.execute('SELECT count(*) FROM ' + table).fetchone()[0] == 0
                 for table in ('slots', 'versions', 'leases')), 'original empty slot namespace')
        need(list(db.execute('SELECT state,count(*) FROM requests GROUP BY state'))
             == [('completed', 10)], 'all original tool requests completed')
        need(not list(db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'hia_owned_%'")),
             'no original owned owner or invocation')
        need(list(db.execute('SELECT used_native_ns,owner FROM execution_budgets'))
             == [('1302320096', None)], 'original budget ledger preserved')
    finally:
        db.close()
    return restored


def owned_rows(service, owner):
    result = {}
    with service.store.lock:
        for table in ('hia_owned_lease_owners_v1', 'hia_owned_leases_v1', 'hia_owned_lease_calls_v1'):
            present = service.store.db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
            result[table] = ([dict(row) for row in service.store.db.execute(
                'SELECT * FROM ' + table + ' WHERE owner=?', (owner,)).fetchall()] if present else [])
    return result


def check_complete_owned(rows, p, lease, arguments, response):
    owners = rows['hia_owned_lease_owners_v1']
    leases = rows['hia_owned_leases_v1']
    calls = rows['hia_owned_lease_calls_v1']
    need(len(owners) == len(leases) == len(calls) == 1, 'exactly one owned owner/lease/call')
    row = calls[0]
    expected = {'acquire_request_id': p['acquire_request_id'], 'lease': lease,
                'function': 'ldl159_rne', 'arguments': arguments}
    need(row['request_id'] == p['native_request_id']
         and row['acquire_request_id'] == p['acquire_request_id']
         and row['state'] == 'complete' and row['request'].encode() == canonical(expected)
         and row['result'].encode() == canonical(response)
         and row['started_ns'] is not None and row['completed_ns'] is not None,
         'genuine complete owned invocation record')
    need(leases[0]['request_id'] == p['acquire_request_id']
         and leases[0]['lease'].encode() == canonical(lease)
         and leases[0]['state'] == 'active' and owners[0]['state'] == 'open',
         'original owned lease active during result capture')


def main():
    need(sys.flags.isolated and sys.flags.no_site and len(sys.argv) == 4,
         'isolated no-site invocation: protocol SHA, approval SHA and approval bytes')
    need(sys.argv[3].isascii() and sys.argv[3].isdecimal()
         and 0 < int(sys.argv[3]) <= 65536, 'bounded approval extent')
    here = Path(__file__).resolve().parent
    protocol_raw = (here / 'PROTOCOL.json').read_bytes()
    need(pin(protocol_raw)['sha256'] == sys.argv[1], 'protocol byte identity')
    p = json.loads(protocol_raw)
    need(p['schema'] == 'hepta.native-lsq159-TRAIN-fixed-lambda-owned-protocol.v1'
         and p['status'] == 'frozen_not_run', 'frozen protocol')
    os.umask(0o077)
    limits = p['resources']
    resource.setrlimit(resource.RLIMIT_AS, (limits['address_space_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limits['CPU_seconds']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits['per_file_bytes'],) * 2)
    start, cpu, child_cpu = time.monotonic(), time.process_time(), resource.getrusage(resource.RUSAGE_CHILDREN)
    def expire(_signal, _frame):
        raise TimeoutError('frozen whole-operation alarm')
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(limits['alarm_seconds'])
    output = here / 'run_q1'
    output.mkdir(mode=0o700, exist_ok=False)
    result = {'schema': 'hepta.native-lsq159-TRAIN-fixed-lambda-owned-result.v1',
              'passed': False, 'phase': 'preflight', 'protocol': pin(protocol_raw),
              'owner_invocation_attempts': 0, 'confirmed_native_returns': 0,
              'actual_native_call_count': 0, 'new_Core_calls': 0,
              'new_compile_emit_evaluate_calls': 0, 'new_fixed_lambda_solves': 0,
              'new_lambda_searches': 0, 'new_model_forwards': 0, 'new_backward': 0,
              'new_training_stages': 0, 'new_teacher_queries': 0, 'new_PMFs': 0,
              'TEST_reads': 0, 'model_parameter_writes': 0,
              'production_adoption': False, 'quality_evaluated': False,
              'decision': None, 'adoption_authority': None,
              'numeric_receipt_calls': 0, 'isolated_kernel_slot_adoptions': 0,
              'process_limits': {name: list(resource.getrlimit(which)) for name, which in
                 [('AS', resource.RLIMIT_AS), ('CPU', resource.RLIMIT_CPU), ('FSIZE', resource.RLIMIT_FSIZE)]}}
    service = owner = journal = None
    originals, source, dependency_root, inventory = {}, None, None, None
    qualified = None
    owner_binding = expected_acquisitions = None
    def write(name, value):
        raw = value if type(value) is bytes else canonical(value) + b'\n'
        need(len(raw) <= limits['per_file_bytes'], 'artifact byte limit')
        path = output / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return pin(raw)
    def verify_environment():
        need(not any(name.startswith('HEPTA_HIA_') for name in os.environ),
             'no ambient native selectors before or after')
        need(package_identity(source) == qualified['hepta_package_sha256'], 'qualified package identity')
        for name, identity in qualified['hepta_support_sources'].items():
            checked_file(source / name, identity)
        expected = set(qualified['dependencies']['active_files'])
        found = set()
        for path in dependency_root.rglob('*'):
            info = path.lstat()
            need(path.resolve(strict=True) == path and info.st_uid == os.getuid()
                 and (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)),
                 'private dependency entry')
            if path.is_file():
                found.add(str(path.relative_to(dependency_root)))
        need(found == expected, 'exact private dependency file set')
        for name in sorted(expected):
            identity = {k: inventory['files'][name][k] for k in ('bytes', 'sha256')}
            checked_file(dependency_root / name, identity)
            # The unchanged native child uses -E -s at the original source cwd.
            # Bind the same active system dependency bytes as well as the coordinator copy.
            checked_file(Path(inventory['base']) / name, identity)
        checked_file(Path(sys.executable).resolve(strict=True), p['python_executable'])
    def verify_inputs_after():
        for name, raw in originals.items():
            need(checked_file(here / name, pin(raw)) == raw, 'input after: ' + name)
        need((here / 'PROTOCOL.json').read_bytes() == protocol_raw, 'protocol after')
        checked_file(p['qualified_archive']['path'], p['qualified_archive']['pin'])
        verify_environment()
    try:
        for name, identity in p['inputs'].items():
            originals[name] = checked_file(here / name, identity)
        approval_raw = checked_file(here / 'ROOT_SCIENTIFIC_ENTRY_APPROVAL.json',
                                    {'bytes': int(sys.argv[3]), 'sha256': sys.argv[2]}, maximum=65536)
        approval = json.loads(approval_raw)
        need(approval['approved'] is True and approval['operation_key'] == p['operation_key']
             and approval['protocol'] == pin(protocol_raw)
             and approval['source'] == pin(originals['RUN.py']), 'root scientific entry approval')
        originals['ROOT_SCIENTIFIC_ENTRY_APPROVAL.json'] = approval_raw
        qualified = json.loads(originals['reference/kernel_qualification/PROTOCOL.json'])
        need(pin(originals['reference/kernel_qualification/LDL159.hia'])
             == qualified['new_sources']['LDL159.hia']
             and p['kernel']['source_sha256'] == qualified['new_sources']['LDL159.hia']['sha256'],
             'exact previously qualified HIA source')
        previous = json.loads(originals['reference/kernel_qualification/RESULT.json'])
        terminal = json.loads(originals['reference/kernel_qualification/TRUSTED_STATUS.json'])
        need(previous['passed'] is True and previous['phase'] == 'complete'
             and previous['Core_top_level_cases'] == 24 and previous['native_top_level_calls'] == 24
             and terminal['state'] == 'succeeded' and terminal['exit_code'] == 0
             and terminal['output_complete'] and terminal['output_durable']
             and terminal['terminal_publication_confirmed'], 'qualified kernel and trusted terminal')
        gen = json.loads(originals['reference/receipt_v2/RESULT.json'])
        gen_terminal = json.loads(originals['reference/receipt_v2/TRUSTED_STATUS.json'])
        gen_protocol = json.loads(originals['reference/receipt_v2/PROTOCOL.json'])
        need(gen['passed'] is True and gen['test_methods'] == 6 and gen['review_calls'] == 22
             and gen['all_inputs_after_match'] is True and gen['native_calls'] == 0
             and gen['operation_key'] == gen_protocol['operation_key']
             and pin(originals['numeric_receipt.py']) == gen_protocol['inputs']['numeric_receipt.py']
             and gen_terminal['state'] == 'succeeded' and gen_terminal['exit_code'] == 0
             and gen_terminal['output_complete'] and gen_terminal['output_durable']
             and gen_terminal['terminal_publication_confirmed'], 'qualified string-generation receipt')
        need(not any(name.startswith('HEPTA_HIA_') for name in os.environ), 'no ambient native selectors')
        source = Path(qualified['hepta_source'])
        dependency_root = Path(qualified['dependencies']['root'])
        inventory = json.loads(originals['reference/COORDINATOR_SYSTEM_DEPENDENCIES.json'])
        need(sys.executable == '/usr/bin/python3' and sys.version == inventory['python'],
             'original qualified interpreter')
        verify_environment()
        packet = originals['inputs/INPUT.f64le']
        need(packet == originals['inputs/train/GRAM/G.f64le'] + originals['inputs/train/GRAM/b.f64le']
             + bytes.fromhex(p['lambda_hex']) and pin(packet) == p['packet'] and len(packet) == 68696,
             'sealed packet is byte concatenation only')
        prior_direct = json.loads(originals['inputs/fit_direct/RESULT.json'])
        need(prior_direct['certificate']['common_lambda'] == p['lambda_fraction'], 'same original lambda')
        archive = checked_file(p['qualified_archive']['path'], p['qualified_archive']['pin'])
        manifest_raw = originals['reference/kernel_qualification/MANIFEST.json']
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            need(z.read('MANIFEST.json') == manifest_raw, 'qualified archive manifest')
        manifest = json.loads(manifest_raw)
        restored = extract_service(archive, manifest, output / 'service')
        write('SERVICE_INITIAL_MANIFEST.json', restored)
        write('INPUTS_BEFORE.json', {name: pin(raw) for name, raw in originals.items()})
        temporary = output / 'tmp'
        temporary.mkdir(mode=0o700)
        os.environ['TMPDIR'] = str(temporary)
        import tempfile
        need(Path(tempfile.gettempdir()) == temporary, 'task-private temporary root')
        sys.path[:0] = [str(dependency_root), str(source)]
        from hepta.hia_agent_service import HIAAgentService
        from hepta.hia_owned_leases import OwnedSlotLeases
        from tools.hia_agent_native_qualification import ToolClient
        need('numpy' not in sys.modules and 'torch' not in sys.modules, 'no numerical framework')
        result['phase'] = 'open_qualified_service_copy'
        service = HIAAgentService(output / 'service', artifact_roots=(str(output),),
                                  core_step_profile=qualified['core_step_profile'])
        need(service.identities == qualified['expected_research_installation']
             and all(getattr(service, field) is None for field in
                     ('producer', 'scalar_call_execution', 'hosted_scalar', 'typed_workspace',
                      'complete_pipeline_source', '_slot_ledger', '_candidate_budget', '_slot_result')),
             'original qualified direct backend and ownership implementation')
        write('INSTALLATION_BEFORE.json', service.identities)
        build = json.loads(originals['reference/kernel_qualification/BUILD_RECEIPT.json'])
        evaluation = json.loads(originals['reference/kernel_qualification/EVALUATION.json'])
        core_check = json.loads(originals['reference/kernel_qualification/CORE_VERIFICATION.json'])
        encoding = json.loads(originals['reference/kernel_qualification/ENCODING.json'])
        image_ref = build['native_artifact']
        image, metadata = service.store.get(image_ref, kind='native')
        need(pin(image) == p['kernel']['image'] and build['core_sha256'] == p['kernel']['core_sha256']
             and hashlib.sha256(canonical(metadata)).hexdigest() == p['kernel']['metadata_sha256']
             and evaluation['candidate_artifact'] == image_ref
             and evaluation['baseline_artifact'] == image_ref and evaluation['outcome'] == 'unchanged',
             'unchanged qualified kernel and original evaluation')
        write('KERNEL_METADATA_BEFORE.json', metadata)
        journal = (output / 'HIA_TOOL_JOURNAL.jsonl').open('xb')
        def record(value):
            journal.write(canonical(value) + b'\n')
            journal.flush()
            os.fsync(journal.fileno())
        client = ToolClient(service.call, validate=True, journal=record)
        plan = {'schema': 'hepta.research-owned-fixed-lambda-plan.v1',
                'operation_key': p['operation_key'], 'protocol': pin(protocol_raw),
                'owner': p['owner'], 'slot': p['slot'], 'function': 'ldl159_rne',
                'packet': p['packet'], 'kernel': p['kernel'], 'native_calls': 1,
                'model_parameter_writes': 0, 'TEST_reads': 0}
        write('PLAN.json', plan)
        result['phase'] = 'isolated_kernel_adoption'
        adoption = client.result('hia_adopt', {
            'catalog_sha256': service.catalog_sha256, 'request_key': p['operation_key'] + '/adopt',
            'context': build['context'], 'target_slot': p['slot'],
            'expected_current': {'generation': '0', 'epoch': '0'},
            'candidate_artifact': image_ref, 'evaluation_receipt': evaluation['evaluation_receipt'],
            'verification_receipts': [core_check['verification_receipt'], encoding['verification_receipt']]})
        write('KERNEL_ADOPTION.json', adoption)
        need(adoption['current'] == {'generation': '1', 'epoch': '1'}
             and adoption['active_artifact'] == image_ref, 'new isolated kernel generation')
        result['isolated_kernel_slot_adoptions'] = 1
        owner_binding = {'schema': 'hepta.research-owned-fixed-lambda-binding.v1',
                         'plan_sha256': hashlib.sha256(canonical(plan)).hexdigest(),
                         'protocol': pin(protocol_raw), 'packet': p['packet'], 'kernel': p['kernel']}
        write('OWNER_BINDING.json', owner_binding)
        expected_acquisitions = {p['acquire_request_id']: {
            'target_slot': p['slot'], 'expected_generation': '1', 'expected_artifact': image_ref}}
        write('ACQUISITION_INTENT.json', expected_acquisitions)
        owner = service.owned_slot_leases(p['owner'], owner_binding)
        lease = owner.acquire(p['acquire_request_id'], p['slot'], expected_generation='1',
                              expected_artifact=image_ref)
        write('ACQUISITION_DONE.json', lease)
        need(lease['generation'] == '1' and type(lease['generation']) is str
             and lease['artifact'] == image_ref and lease['slot'] == p['slot'], 'actual original lease')
        arguments = [{'bytes_hex': raw.hex()} for raw in
                     (packet, bytes([0xa5]) * 13144, bytes.fromhex('a55ac33c969669a5') * 159)]
        intent = {'request_id': p['outer_request_id'], 'session_id': p['session_id'],
                  'plan_sha256': owner_binding['plan_sha256'],
                  'params': {'role': p['role'], 'function': 'ldl159_rne', 'arguments': arguments}}
        intent_pin = write('CALL.intent.json', intent)
        native_start, native_cpu = time.monotonic(), time.process_time()
        result.update(phase='one_owned_native_call', owner_invocation_attempts=1,
                      actual_native_call_count=None)
        write('BEFORE_NATIVE.json', result)
        response = owner.invoke(p['acquire_request_id'], p['native_request_id'], 'ldl159_rne', arguments)
        result['owned_call_wall_seconds'] = time.monotonic() - native_start
        result['owned_call_coordinator_CPU_seconds'] = time.process_time() - native_cpu
        done = {'request_sha256': hashlib.sha256(canonical(intent)).hexdigest(), 'result': response}
        done_pin = write('CALL.done.json', done)
        rows = owned_rows(service, p['owner'])
        write('OWNED_ROWS_AFTER_CALL.json', rows)
        check_complete_owned(rows, p, lease, arguments, response)
        if response.get('status') == 'returned' and response.get('termination_confirmed') is True:
            values = response.get('values')
            completed_solve = (type(values) is list and len(values) == 1
                               and type(values[0]) is int and values[0] == 0)
            result.update(confirmed_native_returns=1, actual_native_call_count=1,
                          new_fixed_lambda_solves=int(completed_solve))
        for item in response.get('buffers', []):
            raw, meta = service.store.get(item['artifact'], kind='invocation-buffer')
            need(type(item['argument']) is int and item['argument'] in (0, 1, 2), 'captured argument')
            write('buffers/' + str(item['argument']) + '.bin', raw)
            write('buffers/' + str(item['argument']) + '.metadata.json', meta)
        result['phase'] = 'independent_exact_numeric_receipt'
        need('numeric_receipt_actual_train' not in sys.modules, 'fresh receipt module')
        numeric = types.ModuleType('numeric_receipt_actual_train')
        numeric.__file__ = str(here / 'numeric_receipt.py')
        sys.modules[numeric.__name__] = numeric
        exec(compile(originals['numeric_receipt.py'], numeric.__file__, 'exec'), numeric.__dict__)
        gram_raw, c_raw = originals['inputs/train/GRAM/GRAM.json'], originals['inputs/train/GRAM/c.f64le']
        gram = json.loads(gram_raw)
        contract = {'schema': 'hepta.lsq159.numeric-receipt-contract.v2', 'origin': 'recorded_owned_receipt',
                    'fit_constraints': gram['binding']['fit_constraints'], 'gram_manifest': pin(gram_raw),
                    'c': pin(c_raw), 'packet': p['packet'], 'lambda_hex': p['lambda_hex'],
                    'intent': intent_pin, 'done': done_pin, 'lease': lease, 'role': p['role'],
                    'kernel': {'function': 'ldl159_rne', 'source_sha256': p['kernel']['source_sha256'],
                               'image': p['kernel']['image'],
                               'metadata_sha256': p['kernel']['metadata_sha256']}}
        write('NUMERIC_CONTRACT.json', contract)
        exact_start, exact_cpu = time.monotonic(), time.process_time()
        result['numeric_receipt_calls'] = 1
        reviewed = numeric.review_numeric_receipt(contract, gram_raw, c_raw,
            (output / 'CALL.intent.json').read_bytes(), (output / 'CALL.done.json').read_bytes(), service.store)
        result['exact_receipt_wall_seconds'] = time.monotonic() - exact_start
        result['exact_receipt_CPU_seconds'] = time.process_time() - exact_cpu
        write('NUMERIC_RECEIPT.json', reviewed)
        result['numeric_status'] = reviewed['status']
        result['numeric_reason'] = reviewed.get('reason')
        result['candidate'] = reviewed.get('candidate')
        need(reviewed['decision'] is None and reviewed['adoption_authority'] is None
             and reviewed['quality_evaluated'] is False and reviewed['production_eligible'] is False,
             'numeric receipt is not adoption authority')
        result['numeric_certified'] = reviewed['status'] == 'NUMERIC_CERTIFIED_PROPOSAL'
        result['phase'] = 'cleanup_and_after'
    except BaseException as error:
        result.update(passed=False, phase='failed', error_type=type(error).__name__, error=str(error))
        write('FAILURE.txt', traceback.format_exc().encode())
    finally:
        if owner is not None:
            try:
                cleanup = owner.close(expected_acquisitions=expected_acquisitions)
                write('OWNER_CLOSE.json', cleanup)
                observed = OwnedSlotLeases.observe(service, p['owner'], owner_binding)
                write('OWNER_AFTER.json', observed)
                result['cleanup_confirmed'] = cleanup['closed'] is True and observed['closed'] is True
                write('OWNED_ROWS_FINAL.json', owned_rows(service, p['owner']))
            except BaseException as error:
                result['cleanup_confirmed'] = False
                result['cleanup_error'] = {'type': type(error).__name__, 'message': str(error)}
        else:
            result['cleanup_confirmed'] = None
        if service is not None:
            try:
                result['active_leases_after'] = service.store.db.execute(
                    'SELECT count(*) FROM leases WHERE active=1').fetchone()[0]
                write('INSTALLATION_AFTER.json', service.identities)
                service.store.close()
            except BaseException as error:
                result['store_close_error'] = {'type': type(error).__name__, 'message': str(error)}
        if journal is not None:
            journal.close()
        try:
            verify_inputs_after()
            result['all_original_inputs_after_match'] = True
            write('INPUTS_AFTER.json', {name: pin(raw) for name, raw in originals.items()})
            if (output / 'service').exists():
                write('SERVICE_FINAL_MANIFEST.json', snapshot_files(output / 'service'))
        except BaseException as error:
            result['all_original_inputs_after_match'] = False
            result['after_error'] = {'type': type(error).__name__, 'message': str(error)}
        signal.alarm(0)
        after_child = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_seconds=time.monotonic()-start, CPU_seconds=time.process_time()-cpu,
                      finished_child_CPU_seconds=(after_child.ru_utime+after_child.ru_stime
                                                  -child_cpu.ru_utime-child_cpu.ru_stime),
                      maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        result['passed'] = (result.get('phase') == 'cleanup_and_after'
            and result.get('numeric_certified') is True and result.get('cleanup_confirmed') is True
            and result.get('active_leases_after') == 0 and result.get('all_original_inputs_after_match') is True
            and 'store_close_error' not in result)
        result['phase'] = 'complete' if result['passed'] else 'failed_or_inadmissible'
        output_manifest = snapshot_files(output)
        result['output_bytes_before_RESULT'] = sum(x['bytes'] for x in output_manifest.values())
        need(result['output_bytes_before_RESULT'] <= limits['total_output_bytes'], 'total output byte limit')
        write('ARTIFACTS_BEFORE_RESULT.json', output_manifest)
        write('RESULT.json', result)
    print(canonical({'passed': result['passed'], 'phase': result['phase'],
                     'result': pin((output / 'RESULT.json').read_bytes())}).decode())
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
