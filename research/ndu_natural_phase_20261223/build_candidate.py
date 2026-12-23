"""Build a private source/binding package; no bank read or remote execution."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

UP = {'neural_media_model.py': '54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c',
      'neural_media_tree.py': 'ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179',
      'neural_media_codecs.py': '434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f',
      'neural_media_worker.py': 'f599aed6e3ebc1e331f2180c7048fcbe8b158128d8a650548b641b8187349a1f',
      'empirical_entropic_interval.py': 'bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a',
      'SOURCE_MANIFEST.json': '26a11676201a90b53355bdba0ddf482b7f5032b39b540760e7e8a5939a87aea1'}
LOCAL = ('model_bridge.py', 'bank_input.py', 'output_store.py', 'tree_records.py',
         'source_bootstrap.py', 'run_worker.py')
PHASE = {name: 'ndu_hcsn_bridge_20261223' for name in
         ('bridge.py', 'source_loader.py', 'SOURCE_MANIFEST.json')}
PHASE.update({'vectorized.py': 'ndu_hcsn_vectorized_20261223',
              'backward.py': 'ndu_hcsn_vectorized_20261223',
              'phase_initial.py': 'ndu_hcsn_torch_20261223'})


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def main():
    ap = argparse.ArgumentParser()
    for name in ('pinned-source-root', 'environment-json', 'output', 'remote-root',
                 'bank-root', 'python-executable', 'host', 'idempotency-key', 'phase-sha256',
                 'dependency-overlay-site'):
        ap.add_argument('--'+name, required=True)
    args = ap.parse_args()
    here = Path(__file__).resolve().parent
    research = here.parent
    cache, output = Path(args.pinned_source_root), Path(args.output)
    environment = json.loads(Path(args.environment_json).read_bytes())
    if (set(environment) != {'python', 'packages'}
            or set(environment['packages']) != {'torch', 'numpy', 'scipy', 'mpmath'}
            or not isinstance(environment['python'], str)
            or any(not isinstance(v, str) or not v for v in environment['packages'].values())
            or environment['packages']['torch'] != '2.14.1+cpu'):
        raise ValueError('Observed, externally reviewed environment values required')
    reference_manifest = json.loads((research/'ndu_hcsn_bridge_20261223/SOURCE_MANIFEST.json').read_bytes())
    bodies = {name: (here/name).read_bytes() for name in LOCAL}
    for name, digest in UP.items():
        raw = (cache/'upstream'/name).read_bytes()
        if sha(raw) != digest:
            raise ValueError('Pinned typed_v2 source differs: '+name)
        bodies['upstream/'+name] = raw
    for name, package in PHASE.items():
        raw = (research/package/name).read_bytes()
        if name == 'phase_initial.py' and sha(raw) != args.phase_sha256:
            raise ValueError('Externally reviewed phase candidate differs')
        bodies['phase/'+name] = raw
    for name, item in reference_manifest['files'].items():
        raw = (cache/'reference'/name).read_bytes()
        if len(raw) != item['bytes'] or sha(raw) != item['sha256']:
            raise ValueError('Pinned main phase reference differs')
        bodies['reference/'+name] = raw
    for name, raw in bodies.items():
        if name.endswith('.py'):
            ast.parse(raw.decode('utf-8'), filename=name)
    manifest = dict(schema='natural-phase-source-closure-v1', environment=environment,
                    files={n: dict(bytes=len(b), sha256=sha(b)) for n, b in bodies.items()})
    closure = canonical(manifest)
    if sum(map(len, bodies.values()))+len(closure) > 512*1024:
        raise ValueError('Source-copy budget exceeded')
    bodies['SOURCE_MANIFEST.json'] = closure
    remote = Path(args.remote_root)
    if not all(Path(p).is_absolute() for p in
               (args.remote_root, args.bank_root, args.python_executable, args.dependency_overlay_site)):
        raise ValueError('Explicit absolute private host paths required')
    binding = dict(schema='natural-phase-run-binding-v1', mode='pilot', arm='phase_trainable',
        source_root=str(remote/'source'), source_manifest_sha256=sha(closure),
        bank_root=args.bank_root,
        bank_manifest_sha256='c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc',
        output=str(remote/'pilot_01'), seconds=576, memory_bytes=4294967296,
        expected_initial_sha256=None, expected_base_sha256=None)
    stdin = canonical(binding)
    request = dict(host=args.host, executable=args.python_executable,
        args=[str(remote/'source/run_worker.py'), '--binding-sha256', sha(stdin)],
        cwd=str(remote), stdin=stdin.decode(), cpu_quota_percent=100,
        memory_max_bytes=4294967296, timeout_seconds=600, nice=5,
        idempotency_key=args.idempotency_key,
        env={'PYTHONHASHSEED': '0', 'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1',
             'PYTHONPATH': args.dependency_overlay_site,
             'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
             'NUMEXPR_NUM_THREADS': '1', 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'})
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in bodies.items():
        path = output/'source'/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        path.chmod(0o600)
    for name, raw in [('PILOT_BINDING.private.json', stdin),
                      ('PILOT_PROCESS.private.json', canonical(request))]:
        (output/name).write_bytes(raw)
        (output/name).chmod(0o600)
    receipt = dict(schema='natural-phase-pilot-build-v1', source_files=len(bodies),
        source_bytes=sum(map(len, bodies.values())), source_manifest_sha256=sha(closure),
        binding=dict(bytes=len(stdin), sha256=sha(stdin)),
        process=dict(bytes=len(canonical(request)), sha256=sha(canonical(request))),
        source_identities=manifest['files'], phase_source_sha256=args.phase_sha256,
        scientific_code_executed=False, natural_bank_read=False, remote_write=False,
        runtime_qualification_asserted_by_builder=False, execution_authorized=False,
        qualified_dependency_overlay_required=True)
    (output/'BUILD_RECEIPT.json').write_bytes(canonical(receipt))
    print(json.dumps({k:v for k,v in receipt.items() if k != 'source_identities'}, sort_keys=True))


if __name__ == '__main__':
    main()
