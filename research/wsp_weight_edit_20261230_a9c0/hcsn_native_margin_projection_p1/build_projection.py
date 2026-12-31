"""Build the frozen projection source with the existing direct HIA backend."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
COMPILER = Path(os.environ['HEPTA_HIA_COMPILER_ROOT'])
ENTRY = 'margin_project10_q28'

def pin(path):
    raw = path.read_bytes()
    return {'path': str(path.resolve()), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def save(path, value):
    with path.open('xb') as f:
        f.write((json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode())
        f.flush(); os.fsync(f.fileno())

def main():
    out = ROOT / 'build_p2'; out.mkdir(exist_ok=False)
    before = {n: pin(ROOT/n) for n in ['METHOD_ZH.md', ENTRY+'.hepta', 'build_projection.py']}
    save(out/'PRE_BUILD_FROZEN.json', {'source_records': before, 'native_calls': 0})
    sys.path.insert(0, str(COMPILER))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    started, cpu = time.monotonic(), time.process_time()
    commands = []
    result = {'schema': 'hepta.wsp.projection10.build.p1', 'status': 'FAILED', 'native_calls': 0}
    try:
        core = assemble_program((ROOT/(ENTRY+'.hepta')).read_text(), source_name=ENTRY+'.hepta')
        (out/'core.json').write_text(core.canonical_json+'\n')
        receipt = build_program_machine(core, out/(ENTRY+'.so'), linker='/usr/bin/x86_64-linux-gnu-ld.bfd',
                                        command_log=commands, foreign_buffer_exports=((ENTRY, 65536),))
        result.update(status='BUILT_NOT_EXECUTED', receipt=receipt, core_sha256=core.sha256,
                      elf=pin(out/(ENTRY+'.so')))
    except BaseException as e:
        result['error'] = repr(e)
        raise
    finally:
        result.update(wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu,
                      linker_commands=commands, sources_before=before,
                      sources_unchanged=all(pin(ROOT/n)==v for n,v in before.items()),
                      imported_hepta_modules={n: pin(Path(m.__file__)) for n,m in sorted(sys.modules.items())
                                             if n.startswith('hepta.') and getattr(m,'__file__',None) and
                                             Path(m.__file__).is_file()})
        save(out/'BUILD_RESULT.private.json', result)
    print(json.dumps({k: result[k] for k in ['status','elf','wall_seconds','cpu_seconds']}))

if __name__ == '__main__':
    main()
