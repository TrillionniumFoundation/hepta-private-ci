"""New full94 host/worker/F admission, preserving all original source/evidence gates."""
from hashlib import sha256
import importlib
from pathlib import Path
import sys
import ascii94_contract as R
from ascii94_sources import descriptor, parse, pin


def canonical(value):
    import json
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def input_identity(binding):
    return sha256(canonical({k: v for k, v in binding.items() if k != 'root_review'})).hexdigest()


def admit(binding, source_sha, output, emit):
    fields = {'schema', 'profile', 'source_manifest_sha256', 'normal_key', 'output_root', 'resources',
        'projection_root', 'projection_source_manifest_sha256', 'observed', 'checkpoint',
        'forwards', 'target_exports', 'native_binding', 'native_binary', 'native_compatibility',
        'current_environment', 'root_review', 'terminal_semantics', 'parent_point_binding', 'execution', 'parent_root'}
    if (type(binding) is not dict or set(binding) != fields
            or binding['schema'] != 'ndu.ascii94.actual-binding.v1'
            or binding['profile'] != R.PROFILE or binding['terminal_semantics'] != R.SEMANTICS
            or binding['source_manifest_sha256'] != source_sha
            or binding['normal_key'] != R.KEY or binding['output_root'] != str(output)
            or binding['resources'] != R.resources()):
        raise ValueError('New explicitly bound source, normal key, actual input profile and limits')
    execution = binding['execution']
    if (type(execution) is not dict or set(execution) != {'host', 'python', 'cwd'}
            or execution['host'] != 'desktop'
            or str(Path(sys.executable).absolute()) != execution['python']
            or not Path(execution['python']).is_absolute()
            or str(Path.cwd()) != execution['cwd']):
        raise ValueError('This explicitly declared desktop interpreter invocation and working directory')
    raw = descriptor(binding['root_review']); emit('ROOT_REVIEW.original.json', raw)
    review = parse(raw)
    if (review.get('schema') != 'ndu.ascii94.root-review.v1'
            or review.get('source_manifest_sha256') != source_sha
            or review.get('input_identity') != input_identity(binding)
            or any(review.get(k) is not True for k in ('source_review_passed',
                'both_actual_F_normals_archives_and_originals_admitted',
                'actual_provider_source_and_environment_admitted',
                'new_current_environment_resources_admitted', 'actual_native_worker_compatibility_admitted',
                'old_exposed_three_exports_after_new_full94_authorized', 'same_key_attempts_reconciled'))
            or review.get('global_first_run_assertion') is not None
            or review.get('new_targets_authorized') is not False):
        raise ValueError('Real root review of these inputs; templates/null/old profile PASS cannot execute')
    raw = descriptor(binding['parent_point_binding']); emit('PARENT_POINT_BINDING.original.json', raw)
    parent = parse(raw)
    if (parent.get('schema') != 'ndu.encoder-GC.actual-binding.v1'
            or parent.get('source_manifest_sha256') != R.SAME_POINT_SOURCE):
        raise ValueError('Exact original same-point input binding, not an old PASS for the new law')
    for name in ('projection_root', 'projection_source_manifest_sha256', 'observed', 'checkpoint',
                 'forwards', 'target_exports', 'native_binding', 'native_binary', 'native_compatibility'):
        if parent.get(name) != binding[name]:
            raise ValueError('This predeclared initial owner/F/native/data source must match: ' + name)
    if binding['projection_source_manifest_sha256'] != R.PROVIDER_SOURCE:
        raise ValueError('Actual successful V5 F source; failed V4 F is excluded')
    originals = review.get('evidence')
    if (type(originals) is not list or not 8 <= len(originals) <= 64
            or any(type(x) is not dict or type(x.get('bytes')) is not int or x['bytes'] < 0 for x in originals)
            or sum(x['bytes'] for x in originals) > 16 << 20):
        raise ValueError('Bounded complete root-review evidence including both F normal four-pieces')
    for i, record in enumerate(originals):
        emit('root_review_originals/%02d.original' % i, descriptor(record, 4 << 20))
    # Current observation is supplied independently. We do not call or rewrite
    # the old provider current_record, nor turn historical inode metadata into a
    # new interpreter observation. Full old F readers and source gates stay intact.
    raw = descriptor(binding['current_environment']); emit('ENVIRONMENT.original.json', raw)
    env = parse(raw)
    if (env.get('schema') != 'ndu.encoder-GC.current-environment.v1'
            or env.get('python_version') != sys.version or env.get('implementation') != sys.implementation.name
            or str(Path(sys.executable).resolve()) != env['python_executable']['path']):
        raise ValueError('Exact actual current Python, not a claimed ROG 3.14 environment')
    descriptor(env['python_executable'], 64 << 20)
    import numpy as np
    actual = {'numpy': np, 'numpy_core': importlib.import_module('numpy._core._multiarray_umath')}
    if np.__version__ != env['numpy_version'] or set(env['modules']) != set(actual):
        raise ValueError('Declared current NumPy/core version and file domain')
    for name, module in actual.items():
        wanted = env['modules'][name]
        if str(Path(module.__file__).resolve()) != wanted['path']:
            raise ValueError('Actual loaded numerical module location')
        descriptor(wanted, 64 << 20)
    if 'torch' in sys.modules:
        raise ValueError('NDU stage is separate from the foundation/replay process')
    raw = descriptor(binding['native_compatibility']); emit('NATIVE_COMPATIBILITY.original.json', raw)
    worker = parse(raw)
    if (worker.get('schema') != 'ndu.encoder-GC.worker-admission.v1'
            or worker.get('actual_binding') != binding['native_binding']
            or worker.get('binary') != binding['native_binary']
            or worker.get('passed') is not True
            or worker.get('kind') not in ('exact-historical-binary', 'new-build-same-wire-qualification')
            or worker.get('full_originals_independently_admitted') is not True
            or type(worker.get('originals')) is not list or not 1 <= len(worker['originals']) <= 16
            or any(type(x) is not dict or type(x.get('bytes')) is not int or x['bytes'] < 0
                   for x in worker['originals'])
            or sum(x['bytes'] for x in worker['originals']) > 16 << 20):
        raise ValueError('Actual historical or newly qualified worker, with explicit build distinction')
    for n, record in enumerate(worker['originals']):
        body = descriptor(record, 16 << 20)
        emit('native_originals/%02d.original' % n, body)
    if worker['kind'] == 'exact-historical-binary' and binding['native_binding']['binary_sha256'] != (
            '45713b4fdfe2fdb8d786a70ab63fb60b18548be93d9fa88633789fcb79bb9972'):
        raise ValueError('New worker cannot impersonate the historical executable')
    return {'input_identity': input_identity(binding), 'root_review': binding['root_review'],
        'environment': binding['current_environment'], 'native_compatibility': binding['native_compatibility'],
        'actual_foundation_forward_or_native_computation_in_this_admission': 0,
        'global_first_run_or_new_holdout_claim': False,
        'parent_point_binding': binding['parent_point_binding'],
        'old_point_completion_does_not_certify_new_objective': True}
