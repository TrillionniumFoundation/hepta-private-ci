"""Standard-library identity gate; scientific imports occur only after capture."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SOURCES = ('THEORY_ZH.md', 'shared_objective.py', 'QUALIFICATION_PROTOCOL.md',
           'shared_identity.py', 'shared_qualification.py', 'shared_gradients.py', 'qualify_shared.py')
HELPER_FREEZE = dict(bytes=4748, sha256='02a1b7ced37f204aef2627ef05e61d2c143fd94c25aed92ec019c81b64f5d766')
REFERENCE = dict(bytes=9383, sha256='a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891')
PYTHON_SHA256 = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
PLAN = dict(seeds=[1103, 2207, 3301], rows=[0, 1], ids=[1059, 205], dtype='float64',
    instances=['dense', 'complete', 'shared'], objectives=['utility', 'h', 'lower'], parameters=18,
    gradient_tensor_comparisons=324, difference_comparisons=216, perturbed_forwards=216,
    difference_steps=[1e-5, 3e-6], direction_seed_offset=1300000,
    probability_atol=2e-10, feature_atol=2e-11, reward_atol=2e-12, objective_atol=2e-10,
    mass_atol=2e-13, gradient_atol=2e-9, gradient_rtol=2e-8,
    difference_atol=5e-9, difference_rtol=2e-5, fee=5e-6, span=1.04208, budget=18000,
    forward_macs_per_input=dict(dense=646432, complete=202912, shared=153632),
    anchor_forwards=9, forward_macs=72386880, optimizer_updates=0, categorical_draws=0,
    qualification_wait_seconds=900, intraop_threads=2, interop_threads=1)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Expected regular source/artifact: '+str(path))
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''):
            h.update(chunk)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def dump(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def options():
    p = argparse.ArgumentParser(__doc__)
    for name in ('inputs', 'helpers', 'reference-model', 'runtime-prefix', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--freeze-sha256', required=True)
    p.add_argument('--publication', required=True)
    args = p.parse_args()
    for name in ('inputs', 'helpers', 'reference_model', 'runtime_prefix', 'output'):
        require(getattr(args, name).is_absolute(), 'Absolute path required: '+name)
    require(len(args.publication) == 40 and all(c in '0123456789abcdef' for c in args.publication),
            'Exact publication commit required')
    for protected in (HERE, args.helpers, args.inputs, args.reference_model.parent, args.runtime_prefix):
        a, b = args.output.resolve(), protected.resolve()
        require(not a.is_relative_to(b) and not b.is_relative_to(a), 'Output must be isolated')
    args.output.mkdir(parents=True, exist_ok=False)
    return args


def capture(args):
    own_file, helper_file = HERE/'SOURCE_FREEZE.json', args.helpers/'SOURCE_FREEZE.json'
    require(identity(own_file)['sha256'] == args.freeze_sha256, 'Candidate freeze changed')
    require(identity(helper_file) == HELPER_FREEZE, 'Wrong fixed helper freeze')
    own, helper = json.loads(own_file.read_bytes()), json.loads(helper_file.read_bytes())
    require(own['schema'] == 'hepta.factorized-exact-qualification.freeze.v1' and own['plan'] == PLAN
            and set(own['sources']) == set(SOURCES) and own['helper_freeze'] == HELPER_FREEZE
            and own['reference_model'] == REFERENCE and own['inputs'] == helper['inputs'],
            'Different shared qualification contract')
    require(helper['schema'] == 'hepta.selected-trajectory-training.freeze.v1'
            and len(helper['sources']) == 15 and helper['reference_model'] == REFERENCE,
            'Wrong immutable helper contract')
    result = dict(freeze=identity(own_file), helper_freeze=identity(helper_file), sources={}, helpers={}, inputs={})
    for key, root, expected in (('sources', HERE, own['sources']),
                                ('helpers', args.helpers, helper['sources']), ('inputs', args.inputs, helper['inputs'])):
        for name, wanted in expected.items():
            result[key][name] = identity(root/name)
            require(result[key][name] == wanted, 'Changed '+key+': '+name)
    result['reference_model'], result['interpreter'] = identity(args.reference_model), identity(Path(sys.executable).resolve())
    require(result['reference_model'] == REFERENCE, 'Wrong dense reference model')
    require(sys.version_info[:3] == (3, 14, 4) and Path(sys.prefix).resolve() == args.runtime_prefix.resolve()
            and result['interpreter']['sha256'] == PYTHON_SHA256, 'Wrong isolated Python runtime')
    return result


def import_origins(args):
    helper = json.loads((args.helpers/'SOURCE_FREEZE.json').read_bytes())
    expected = {Path(n).stem: args.helpers/n for n in helper['sources'] if n.endswith('.py')}
    expected.update({Path(n).stem: HERE/n for n in SOURCES if n.endswith('.py') and n != 'qualify_shared.py'})
    observed = {}
    for name, path in expected.items():
        if name in sys.modules:
            actual = Path(sys.modules[name].__file__).resolve()
            require(actual == path.resolve(), 'Wrong imported module: '+name)
            observed[name] = str(actual)
    return observed
