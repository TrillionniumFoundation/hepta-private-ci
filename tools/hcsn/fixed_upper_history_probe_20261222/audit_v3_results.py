"""Mixed-protocol history audit: preserve seed11 v2 and audit four v3 seeds."""
import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OLD_AUDITOR_SHA = '91159cdc4cf0e24d5922312eaa2a3375753cfd6c6a675ad30a1a0b4d26e110bb'
PROVENANCE_SHA = 'd93da177f8118da669d58eb673e5fd8e41e1bcb3d09d975a0a98fc8ee04de4e5'
CONTEXTS = {
    'v2': dict(commit='be0f7beed3ed515a9b572953a54dc1fd088d0419',
        protocol_sha256='22a73c86e8e721b16b03bc3b158d3ba28e30ddc39618b6c19f93d493b67a8673',
        bundle_sha256='3ae956c2cda2b910071db46e8d5adabb172f7562fa0cead1e4de5db89748d578',
        protocol_path='protocol_versions/PROTOCOL_V2.json', route='colab',
        environment=dict(python='3.13.18', numpy='2.4.6', scipy='1.16.3', mpmath='1.3.0')),
    'v3': dict(commit='103a342e116a3747f85b7d304c82658d2f49520e',
        protocol_sha256='1997a3aa33f8a1a240a4ca0fcb0191001fc368da78366d6ff6c67b923e6234c6',
        bundle_sha256='0372b11ce6b5a193d813d59acc9de4e30024990d250832bbabf849cf41518218',
        protocol_path='PROTOCOL.json', route='rog',
        environment=dict(python='3.14.4', numpy='2.3.5', scipy='1.16.3', mpmath='1.3.0'))}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def contexts():
    path = HERE/'audit_results.py'
    if sha(path.read_bytes()) != OLD_AUDITOR_SHA:
        raise ValueError('original v2 auditor identity changed')
    proof_raw = (HERE/'protocol_versions/V2_PROVENANCE.json').read_bytes()
    if sha(proof_raw) != PROVENANCE_SHA:
        raise ValueError('retained v2 protocol provenance changed')
    proof = json.loads(proof_raw)
    modules, specs, sources = {}, {}, {}
    for version, context in CONTEXTS.items():
        loader = importlib.util.spec_from_file_location('history_auditor_'+version, path)
        module = importlib.util.module_from_spec(loader)
        sys.modules[loader.name] = module
        loader.loader.exec_module(module)
        raw = (HERE/context['protocol_path']).read_bytes()
        if sha(raw) != context['protocol_sha256']:
            raise ValueError('retained/frozen protocol identity differs: '+version)
        spec = module.strict_json(raw)
        if spec['status'] != 'sealed_before_new_fitting':
            raise ValueError('unsealed history context')
        module.COMMIT, module.PROTOCOL_SHA = context['commit'], context['protocol_sha256']
        module.BUNDLE_SHA = context['bundle_sha256']
        module.SOURCES = {**module.SOURCES,
            'fixed_upper_history_probe_20261222/PROTOCOL.json': context['protocol_sha256']}
        verified = {}
        for name, expected in module.SOURCES.items():
            actual_path = HERE/context['protocol_path'] if name.endswith('fixed_upper_history_probe_20261222/PROTOCOL.json') else HERE.parent/name
            verified[name] = dict(path=str(actual_path), sha256=sha(actual_path.read_bytes()),
                                  matches=sha(actual_path.read_bytes()) == expected)
        if not all(v['matches'] for v in verified.values()):
            raise ValueError('scientific source identity differs: '+version)
        modules[version], specs[version], sources[version] = module, spec, verified
    if proof['bundle_sha256'] != CONTEXTS['v2']['bundle_sha256'] or proof['v3_bundle_sha256'] != CONTEXTS['v3']['bundle_sha256']:
        raise ValueError('package provenance differs')
    for name, expected in modules['v2'].SOURCES.items():
        if proof['members_sha256']['tools/hcsn/'+name] != expected:
            raise ValueError('v2 verified package source map differs')
    old, new = copy.deepcopy(specs['v2']), copy.deepcopy(specs['v3'])
    amendment = new.pop('execution_amendment_v3')
    if amendment['runnable_seeds'] != [29, 47, 71, 101] or not amendment['seed11_will_not_be_rerun']:
        raise ValueError('remaining-seed transport assignment changed')
    new['cloud']['request_id_template'] = old['cloud']['request_id_template']
    new['limits']['route'] = old['limits']['route']
    if new != old:
        raise ValueError('a field outside the three permitted transport paths changed')
    projection = sha(json.dumps(old, sort_keys=True, separators=(',', ':')).encode())
    evidence = dict(equal_after_removing_only_transport_paths=True,
        transport_paths=['/cloud/request_id_template', '/limits/route', '/execution_amendment_v3'],
        full_normalized_object_sha256=projection, provenance_sha256=PROVENANCE_SHA,
        protocol_contexts=CONTEXTS, source_verification=sources)
    return modules, specs, evidence


def run(results):
    modules, specs, evidence = contexts()
    old = modules['v2']
    raw, manifest_raw = (old.PILOT/'data/DATA.npz').read_bytes(), (old.PILOT/'data/DATA_MANIFEST.json').read_bytes()
    if (sha(raw), sha(manifest_raw)) != (old.base.DATA_SHA, old.base.MANIFEST_SHA):
        raise ValueError('shared selected data identity differs')
    data, manifest = old.numeric_npz(raw), old.strict_json(manifest_raw)
    reports = []
    for seed in old.SEEDS:
        version = 'v2' if seed == 11 else 'v3'
        context, module, spec = CONTEXTS[version], modules[version], specs[version]
        report = module.audit_seed(results/('HISTORY_SEED_'+str(seed)+'.zip'), seed, spec, data, manifest)
        report['execution_context'] = dict(version=version, **context)
        if 'audit' in report:
            audit = old.Audit()
            if seed == 11:
                audit.require('context/preserved_seed11_zip', report.get('archive_sha256') ==
                    '4f378f1ca308dd728168835b7a867e81c10e147d504d48f112010f2f4674cc17')
            if isinstance(report.get('result'), dict):
                environment = report['result'].get('environment', {})
                audit.require('context/observed_software', all(isinstance(environment, dict) and environment.get(k) == value
                              for k, value in context['environment'].items()))
            report['audit']['checks'] += audit.checks
            report['audit']['errors'].extend(audit.errors)
            report['audit']['passed'] = not report['audit']['errors']
            report['audit']['sections']['protocol_route_context'] = dict(passed=not audit.errors,
                detail=dict(version=version, declared_route=context['route'],
                            route_evidence='sealed transport mapping and recorded software; not independent host attestation'))
            report['eligible_for_complete_aggregate'] &= report['audit']['passed']
        reports.append(report)
    aggregate = old.base.aggregate(reports, list(old.DIM))
    aggregate.pop('timing_by_phase')
    aggregate['primary_equal_dimension_comparison'] = dict(left='hcsn_history48', right='reservoir_history48',
        features_each=48, head_parameters_each=490,
        paired=aggregate['paired_differences']['hcsn_history48 minus reservoir_history48'])
    timing = {version: old.base.aggregate([r for r in reports if r['execution_context']['version'] == version],
                                         list(old.DIM))['timing_by_phase'] for version in CONTEXTS}
    return dict(schema='hepta.hcsn.fixed-H.history-probe-mixed-protocol-audit.v1',
        created_utc=datetime.now(timezone.utc).isoformat(), auditor_sha256=sha(Path(__file__).read_bytes()),
        original_v2_auditor_sha256=OLD_AUDITOR_SHA, base_algebra_auditor_sha256=old.BASE_SHA,
        protocol_comparison=evidence, data_sha256=old.base.DATA_SHA,
        data_manifest_sha256=old.base.MANIFEST_SHA,
        status_counts=dict(Counter(r['status'] for r in reports)), seeds=reports,
        aggregate=aggregate, timing_by_protocol_route=timing,
        scope=dict(fitting_performed=False, physics_replayed=False, bp_replayed=False,
            identity='seed11 retains v2 protocol/commit/package/ZIP; other fixed seeds use v3',
            numerical='unchanged pinned auditor: all metrics, Newton algebra, history dimensions, priors and nesting checks',
            sources='both versions checked, with original protocol restored from verified v2 embedded package',
            timing='no pooled cross-host timing statistics',
            inference='retained phase/history values are not independent execution attestation'),
        interpretation=specs['v3']['interpretation']+[
            'Only the three explicitly recorded transport paths differ between protocol versions.',
            'Seed11 Colab and four ROG timings are reported separately; no cross-host speed claim.',
            'All fixed seeds and every missing, failed or partial outcome remain visible.'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=HERE/'results')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--self-check', action='store_true')
    args = parser.parse_args()
    if args.self_check:
        _, _, proof = contexts()
        print(json.dumps(dict(status='passed', context_assignment={11:'v2',29:'v3',47:'v3',71:'v3',101:'v3'},
                              protocol_comparison=proof, numerical_audit_performed=False), indent=2))
    else:
        if args.output is None:
            raise ValueError('a fresh output path is required')
        result = run(args.results)
        with args.output.open('x') as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write('\n')
        print(json.dumps(dict(status_counts=result['status_counts'],
            verified_complete_seeds=result['aggregate']['verified_complete_seeds'],
            complete=result['aggregate']['complete_five_seed_aggregate'])))
        raise SystemExit(any(not r.get('audit', {}).get('passed', True) for r in result['seeds']))
