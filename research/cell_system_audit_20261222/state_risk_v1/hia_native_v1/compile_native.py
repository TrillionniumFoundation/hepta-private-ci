"""Use the unmodified pinned Hepta direct backend and GNU ld."""
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'compiler'))
destination = root / 'native_build_v1'
destination.mkdir(exist_ok=False)
commands = []
started, cpu = time.perf_counter(), time.process_time()
report = {'schema': 'hepta.state-risk.direct-build.v1',
          'compiler_source_commit': '1e72dae6b52f52ff2fe67fdc3dbd02d76e54fcfa',
          'input_sha256': hashlib.sha256((root / 'state_risk_q24.core.json').read_bytes()).hexdigest(),
          'execution_host': 'local-x86_64', 'native_qualification_run': False,
          'remote_setup_job': '1a2a067458c-d253-df1a',
          'remote_admission_job': '1a2a0683c7f-d253-df3b',
          'remote_admission_observation': 'unknown after read timeouts; not resubmitted'}
try:
    from hepta.hia_program import verify_program
    from hepta.hia_program_native import build_program_machine
    document = json.loads((root / 'state_risk_q24.core.json').read_text())
    checked = verify_program(document)
    report['admitted_core_sha256'] = checked.sha256
    built = build_program_machine(document, destination / 'state_risk.so',
                                  kind='shared', linker='ld', command_log=commands)
    report.update(status='built', build=built)
    symbols = {name: name for name in document['exports']}
    (destination / 'SYMBOLS.json').write_text(json.dumps(symbols, sort_keys=True, indent=2) + '\n')
except Exception as error:
    report.update(status='failed', error={'type': type(error).__name__, 'message': str(error)},
                  traceback=traceback.format_exc())
finally:
    report['commands'] = commands
    report['wall_seconds'] = time.perf_counter() - started
    report['cpu_seconds'] = time.process_time() - cpu
    modules = {}
    for name, module in sorted(sys.modules.items()):
        path = getattr(module, '__file__', None)
        if name.startswith('hepta.') and path and Path(path).is_file():
            modules[str(Path(path).relative_to(root / 'compiler'))] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    report['loaded_compiler_modules'] = modules
    (destination / 'BUILD_RESULT.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
print(json.dumps(report, sort_keys=True))
raise SystemExit(0 if report['status'] == 'built' else 1)
