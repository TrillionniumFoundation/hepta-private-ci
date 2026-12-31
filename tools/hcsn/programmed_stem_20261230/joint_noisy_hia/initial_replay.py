"""Replay the archived Q40 reader with the same floating comparator as the extended test."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

D = Path(__file__).resolve().parent
E = D.parent


def read(work):
    if not __debug__:
        raise RuntimeError('tests require assertions')
    # The archived files assume they are one directory below the engine root.
    # Mirror only the pinned files they need. Archive.load reads fields from the real checkout.
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        os.environ['TMPDIR'] = tempfile.tempdir = tmp
        mirror = Path(tmp)
        folder = mirror/'joint_noisy_hia'
        folder.mkdir()
        for filename in ('noisy.hepta','native.py','check.py'):
            shutil.copyfile(D/'initial'/filename,folder/filename)
        for rel in ('action_native/probe.py','action_native/DEPENDENCIES.json',
                    'joint_consumers/archive.py','joint_replay/operator_edit.py',
                    'joint_noisy/policy.py','joint_noisy/robust.py','joint_noisy/WRITE.json',
                    'joint_noisy/REPLAY.json','joint_noisy/DENSE.json','joint_noisy/ENUMERATION.json',
                    'joint_expiry/field.py','joint_expiry/host.py'):
            target = mirror/rel
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(E/rel,target)
        assert hashlib.sha256((E/'joint_consumers/archive.py').read_bytes()).hexdigest() == (
            'ae4b53ed4dcaaede7f9c2a852b2f608a3b384416fefbaadb9ed477fc10c8571a')
        sys.path.insert(0,str(E/'joint_consumers'))
        import archive
        sys.path.insert(0,str(folder))
        import check as original
        from native import Kernel
        assert original.D == folder and Path(archive.__file__).resolve().parent == E/'joint_consumers'
        spec = importlib.util.spec_from_file_location('portable',D/'check.py')
        current = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(current)
        kernel = Kernel(work/'deps',mirror)
        cells = original.pages(work,kernel)
        model, floating, comparison = current.checked_ancestor(work,mirror/'ancestor')
        result = dict(deployed=False,build=kernel.identity,comparison=comparison)
        result['replay'] = original.replay(cells,model,floating)
        result['nodes'] = original.all_nodes(cells[0],floating)
        result['deadlines'] = original.all_deadlines(cells[0])
        result['guards'] = original.guards(cells)
        result['integer_hia_calls'] = kernel.calls
        result['reference_hia_calls'] = floating.calls
        return result


if __name__ == '__main__':
    print(json.dumps(read(Path(sys.argv[1]).resolve()),indent=1,sort_keys=True))
