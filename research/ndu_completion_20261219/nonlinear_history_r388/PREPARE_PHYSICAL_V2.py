"""Change only the retired physical identity and storage root; no science call."""
import hashlib
import json
import os
from pathlib import Path

WORK = Path('/workspace/scratch/282018167c22')
OLD = WORK / 'r387_nonlinear_actual_v1'
NEW = WORK / 'r388_nonlinear_source_v2'
KEY = 'ndu-nonlinear-history-fixed16-282018-r388-v2'
RUN = WORK / 'r388_nonlinear_history_execution_v2'
EXT = WORK / 'r388_nonlinear_history_execution_v2_external'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as output:
        output.write(raw)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def main():
    old_freeze = json.loads((OLD / 'RUN_FREEZE.json').read_bytes())
    old_key = old_freeze['operation_key']
    assert not NEW.exists() and not RUN.exists() and not EXT.exists()
    assert not RUN.is_symlink() and not EXT.is_symlink()
    available = os.statvfs(WORK)
    free = available.f_bavail * available.f_frsize
    assert free >= 256 << 20
    NEW.mkdir()
    files, changed, same_math = {}, [], []
    for name, expected in old_freeze['files'].items():
        raw = (OLD / name).read_bytes()
        assert pin(raw) == expected
        if name == 'RUN_OWNER.py':
            assert raw.count(old_key.encode()) == 1
            raw = raw.replace(old_key.encode(), KEY.encode())
            changed.append(name)
        if name == 'NONLINEAR_HISTORY_QUALIFICATION_BUDGET_ZH.md':
            before = 'create-only /tmp目录'.encode()
            assert raw.count(before) == 1
            raw = raw.replace(before, 'create-only 独立目录'.encode())
            changed.append(name)
        if name.startswith('source/'):
            assert pin(raw) == expected
            same_math.append(name)
        write(NEW / name, raw)
        files[name] = pin(raw)
    assert len(same_math) == 18 and len(files) == 22
    freeze = dict(old_freeze, operation_key=KEY, execution_root=str(RUN), files=files,
                  previous_physical_attempt='ndu-nonlinear-history-fixed16-282018-r386-v1',
                  previous_attempt_outcome='Materialization disk-floor assertion failed before directory creation; subsequent exec process creation failed with ENOENT; zero scientific calls.',
                  previous_source_head='10be7dd34e3e498fd3d8b9b5de6b1eeb38e16640')
    freeze_raw = encode(freeze)
    write(NEW / 'RUN_FREEZE.json', freeze_raw)
    request = json.loads((OLD / 'LOCAL_REQUEST.json').read_bytes())
    request.update(operation_key=KEY, execution_root=str(RUN), freeze=pin(freeze_raw),
                   argv=['-I', '-S', '-B', str(RUN / 'RUN_ONCE.py'), pin(freeze_raw)['sha256']],
                   cwd=str(RUN), fresh_outer_directory=str(EXT))
    write(NEW / 'LOCAL_REQUEST.json', encode(request))
    executable = Path(freeze['interpreter']['path'])
    assert pin(executable.read_bytes()) == freeze['interpreter']['pin']
    result = dict(schema='hepta.nonlinear-history.physical-v2.root-admission.v1',
                  status='READY_FOR_ONE_ORIGINAL_START', operation_key=KEY,
                  original_v1_failed_before_science=True, exact_unchanged_math_modules=same_math,
                  changed_non_math_members=changed, owner_change='operation key string only',
                  budget_change='storage description only; all numerical and physical caps unchanged',
                  frozen_files=files, freeze=pin(freeze_raw), interpreter=freeze['interpreter'],
                  source_entry_calls=0, candidate_imports=0, model_calls=0, provider_calls=0,
                  workspace_free_bytes=free, execution_root=str(RUN), external_root=str(EXT),
                  shared_tmp_storage_avoided=True)
    write(NEW / 'ROOT_ADMISSION.json', encode(result))
    names = list(files) + ['RUN_FREEZE.json', 'LOCAL_REQUEST.json', 'ROOT_ADMISSION.json']
    packet = dict(schema='hepta.nonlinear-history.physical-v2.complete-source.v1',
                  original_packet_blob='47df6155d4a7ae73daa78f8ca168c0e1eca19cc8',
                  status='SOURCE_ONLY_UNRUN', files=[dict(name=name, **pin((NEW/name).read_bytes()),
                  text=(NEW/name).read_text()) for name in names])
    write(NEW / 'COMPLETE_SOURCE_PACKET.json', (json.dumps(packet, ensure_ascii=False, separators=(',', ':'))+'\n').encode())
    print(json.dumps(dict(status='READY_FOR_ONE_ORIGINAL_START', source=str(NEW),
                         freeze=pin(freeze_raw), unchanged_math_modules=18, entry_calls=0)))


if __name__ == '__main__':
    main()
