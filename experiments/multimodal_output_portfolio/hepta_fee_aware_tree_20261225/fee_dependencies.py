"""Version-bound reuse of the completed risk study; importing performs no forward."""
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

HERE = Path(__file__).resolve().parent
RISK = HERE.parent/'hepta_risk_advantage_critic_20261225'
RISK_MANIFEST = 'd744ea7a477ce4c643b85f954e3f60a34e684a65e2c8e319188e91674be69f4e'
ENVIRONMENTS = {
    'colab_cpu_v1': {'python': '3.13.18', 'numpy': '2.4.6', 'pillow': '13.0.0'},
    'local_cpu_fallback_v1': {'python': '3.12.16', 'numpy': '2.3.5', 'pillow': '13.0.0'}}
UNAVAILABLE_SHA = '27622d1b3bf90a7fe4fa253e5f2974efe58c1a09f668c76f9c11aef43dc9dc27'
sys.path.insert(0, str(RISK))


def checked(name):
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != RISK/(name+'.py'):
        raise ValueError('Risk dependency namespace differs: '+name)
    return module


dependencies = checked('frozen_dependencies')
dependencies.verify_manifest(RISK, RISK_MANIFEST)
critic = checked('risk_critic')
prior_io = checked('critic_io')
prior_inference = checked('critic_inference')
core, q, runtime = dependencies.core, dependencies.q, dependencies.runtime
base, inference, validation = dependencies.base, dependencies.inference, dependencies.validation
sha, write_json = dependencies.sha, prior_io.write_json


def source_identity():
    return {'tree_source_manifest_sha256': dependencies.verify_manifest(HERE),
            'risk_source_manifest_sha256': dependencies.verify_manifest(RISK, RISK_MANIFEST),
            'upstream_source_identity': dependencies.source_identity()}


def environment(profile):
    if profile not in ENVIRONMENTS:
        raise ValueError('Unknown execution environment')
    actual = {'python': platform.python_version(),
              **{name: importlib.metadata.version(name) for name in ('numpy', 'pillow')}}
    if actual != ENVIRONMENTS[profile]:
        raise ValueError('Prospectively declared environment differs')
    if profile == 'local_cpu_fallback_v1' and sha(RISK/'CLOUD_RESOURCE_UNAVAILABILITY.json') != UNAVAILABLE_SHA:
        raise ValueError('Local fallback lacks its original cloud refusal')
    names = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')
    if any(os.environ.get(name) != '1' for name in names):
        raise ValueError('All four thread limits must be one')
    return {'runtime_profile': profile, 'versions': actual,
            'thread_limits': {name: os.environ[name] for name in names},
            'cloud_unavailability_receipt_sha256': UNAVAILABLE_SHA}


def qualification(path, digest):
    if sha(path) != digest:
        raise ValueError('Qualification byte identity differs')
    value = json.loads(Path(path).read_text())
    if (value.get('schema') != 'hepta.fee-aware-tree.qualification.v1'
            or value.get('passed') is not True or value.get('source_identity') != source_identity()):
        raise ValueError('The complete source lacks its successful qualification')
    return digest
