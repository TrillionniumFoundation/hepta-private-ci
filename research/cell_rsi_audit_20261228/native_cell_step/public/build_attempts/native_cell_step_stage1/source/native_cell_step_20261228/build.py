"""Build the full channel-input step using the unchanged pinned direct emitter."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from core import document
from numeric import PHI, SYMBOL

COMPILER_COMMIT = '321daf28ef230a532f0f382469a9f6fc4f4fa249'
IMPLEMENTATION = '929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe'


def pin(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--compiler-root', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    compiler, out = Path(args.compiler_root).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    command = ['git', '-C', str(compiler)]
    if subprocess.check_output(command+['rev-parse', 'HEAD'], text=True).strip() != COMPILER_COMMIT:
        raise ValueError('compiler checkout is not the pinned commit')
    if subprocess.check_output(command+['status', '--porcelain', '--untracked-files=no']):
        raise ValueError('compiler tracked source is modified')
    names = subprocess.check_output(command+['ls-files', 'hepta'], text=True).splitlines()
    pins = {name: pin(compiler/name) for name in names if name.endswith('.py')}
    if 'hepta' in sys.modules:
        raise RuntimeError('fresh process without a preloaded compiler required')
    sys.path.insert(0, str(compiler))
    from hepta.hia_program import verify_program
    from hepta.hia_program_native import emit_program_machine, compile_program_machine, _implementation_hash
    if _implementation_hash() != IMPLEMENTATION:
        raise ValueError('compiler implementation differs from existing exp builder')
    source = json.dumps(document(), sort_keys=True, separators=(',', ':')).encode()
    (out/'SOURCE.core.json').write_bytes(source+b'\n')
    checked = verify_program(source)
    image = emit_program_machine(checked)
    (out/'CANONICAL.core.json').write_bytes(checked.canonical_bytes)
    (out/'CELL.o').write_bytes(image.object_bytes)
    (out/'CELL.text.bin').write_bytes(image.text_bytes)
    linker, commands = Path(shutil.which('ld')).resolve(), []
    result = compile_program_machine(image, program=checked, output=out/'CELL.so', kind='shared',
        linker=str(linker), command_log=commands, timeout_seconds=30)
    unchanged = all(pin(compiler/name) == item for name, item in pins.items())
    receipt = dict(schema='hepta.hcsn.native-cell-step-build.v1', compiler_commit=COMPILER_COMMIT,
        compiler_pins=pins, implementation_sha256=IMPLEMENTATION,
        symbols=[f["name"] for f in document()["functions"]], artifacts={p.name: pin(p) for p in out.iterdir()},
        generator=pin(Path(__file__).with_name('core.py')), numeric_specification=pin(Path(__file__).with_name("numeric.py")),
        reused_phi_generator=pin(PHI.__file__), reused_exp_generator=pin(PHI.EXP.__file__),
        build_source=pin(__file__), linker=dict(name=linker.name, identity=pin(linker)),
        build_result=result, commands=commands, wall_seconds=time.perf_counter()-started,
        compiler_sources_unchanged=unchanged,
        independent_machine_refinement_proved=False, production_slot_changed=False)
    (out/'BUILD_RECEIPT.json').write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
    print(json.dumps({k: receipt[k] for k in ('symbols','wall_seconds','compiler_sources_unchanged')}))
    if not unchanged:
        raise RuntimeError('compiler sources changed during build')


if __name__ == '__main__':
    main()
