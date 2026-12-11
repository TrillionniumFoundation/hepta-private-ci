"""Bundle the fixed public source for one HeptaRuntime Kaggle request."""

import base64
import hashlib
import json
from pathlib import Path
import zlib

root = Path(__file__).resolve().parent
files = {name: (root/name).read_text() for name in
         ['reset_mixture.py', 'gpu_experiment.py', 'PROTOCOL.md']}
payload = base64.b64encode(zlib.compress(json.dumps(files).encode(), 9)).decode()
program = '''import base64, json, os, pathlib, runpy, shutil, sys, tempfile, zlib
original = pathlib.Path.cwd()
files = json.loads(zlib.decompress(base64.b64decode(PAYLOAD)))
with tempfile.TemporaryDirectory(prefix="hcsn-reset-", dir=original) as directory:
    target = pathlib.Path(directory)
    for name, content in files.items():
        (target / name).write_text(content)
    sys.path.insert(0, str(target))
    os.chdir(target)
    runpy.run_path(str(target / "gpu_experiment.py"), run_name="__main__")
    for name in ["result.json", "observations.npz"]:
        shutil.copyfile(target / name, original / name)
    os.chdir(original)
'''.replace('PAYLOAD', repr(payload))
(root/'launch.py').write_text(program)
seal_names = ['reset_mixture.py', 'gpu_experiment.py', 'test_reset_mixture.py',
              'PROTOCOL.md', 'build_launch.py', 'launch.py']
seal = {'status': 'source_seal_before_gpu_submission',
        'files': {n: hashlib.sha256((root/n).read_bytes()).hexdigest() for n in seal_names},
        'cuda_executed': False, 'numpy_behavior_tests': 10,
        'main_base': '494689d10dde0883f9140b9ed6c42f1c97833fac'}
(root/'SOURCE_SEAL.json').write_text(json.dumps(seal, indent=2)+'\n')
print(json.dumps({'launch_sha256': seal['files']['launch.py'],
                  'launch_bytes': (root/'launch.py').stat().st_size}))
