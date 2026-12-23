"""Read one externally sealed saved graph; never call its solver or producer."""
import argparse
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True

from path_audit import audit_projection
from path_audit_io import Output, ROOT, read_original, read_sources
from path_audit_model import PREFIXES, canonical, digest, keys, need, parse, read_model, sha

DRIVER_SHA = '56f8c739ebeb7cc63b28e4f2bb80eaa423f7f731a5f6f487cc10cb0f6c682550'
ARMS = ('plain', 'phase_fixed', 'phase_trainable')
CAPS = {'upstream_gate': 1048576, 'binding': 65536, 'model': 4 * 1024**2,
        'baseline': 2 * 1024**2, 'free': 6 * 1024**2}
NAMES = {'binding': 'BINDING.private.json', 'model': 'SOLVER_MODEL.private.json',
         'baseline': 'BASELINE.private.json', 'free': 'FREE.private.json'}
FORBIDDEN = {'solver', 'solver_types', 'solver_adapter', 'posterior_constructor',
             'torch', 'numpy', 'scipy', 'mpmath', 'neural_media_model', 'neural_media_codecs'}


def request(path, expected_sha256):
    raw, identity = read_original(path, 65536)
    need(digest(expected_sha256) and sha(raw) == expected_sha256, 'Externally fixed complete request SHA')
    value = parse(raw, 65536)
    keys(value, ('schema', 'arm', 'graph_index', 'prefix', 'original_output_root', 'upstream_inputs_sha256',
                 'upstream_gate_exit_code', 'upstream_process_exit_code', *CAPS), 'single-graph request')
    need(value['schema'] == 'independent-public-path-audit-request-v1' and value['arm'] in ARMS
         and type(value['graph_index']) is int and 0 <= value['graph_index'] < 5
         and value['prefix'] == PREFIXES[value['graph_index']] and digest(value['upstream_inputs_sha256']),
         'One fixed original arm and one of its five training proposal graphs')
    for name in ('upstream_gate_exit_code', 'upstream_process_exit_code'):
        need(type(value[name]) is int and value[name] == 0, 'Externally bound actual successful upstream exits')
    root = Path(value['original_output_root']) if type(value['original_output_root']) is str else None
    need(root is not None and root.is_absolute() and root.resolve() == root and root.is_dir(),
         'Canonical existing upstream result directory')
    for name, cap in CAPS.items():
        item = value[name]
        keys(item, ('path', 'bytes', 'sha256'), 'original descriptor')
        need(type(item['path']) is str and Path(item['path']).is_absolute()
             and Path(item['path']).resolve() == Path(item['path'])
             and type(item['bytes']) is int and 0 < item['bytes'] <= cap and digest(item['sha256']),
             'Complete bounded external original descriptor')
        if name in NAMES:
            wanted = root / 'graphs' / ('graph_%02d' % value['graph_index']) / NAMES[name]
            need(Path(item['path']) == wanted, 'Exact original graph file path')
    need(len({value[name]['path'] for name in CAPS}) == len(CAPS), 'Distinct original input files')
    need(not (root / 'FINALIZATION_FAILURE.private.json').exists(), 'Upstream failure override is absent')
    return value, raw, identity


def check_bindings(spec, words):
    values = {name: parse(raw, CAPS[name]) for name, raw in words.items()}
    gate, binding = values['upstream_gate'], values['binding']
    need(gate.get('passed') is True and gate.get('arm') == spec['arm']
         and gate.get('training_graphs') == 5 and gate.get('fixed_results') == 10
         and gate.get('original_batches_admitted') == 7
         and type(gate.get('actual_process_exit_code')) is int and gate['actual_process_exit_code'] == 0
         and gate.get('all_complete_original_files_accounted_for') is True,
         'Saved complete upstream gate for the same original arm')
    external = gate['external_identities']
    need(external['driver_source_manifest_sha256'] == DRIVER_SHA
         and external['input_specification_sha256'] == spec['upstream_inputs_sha256'],
         'Exact upstream driver and private input specification')
    index = spec['graph_index']
    need(binding['prefix'] == spec['prefix'] and binding['checkpoint_index'] == index
         and binding['contracts'] == ['free_CE', 'hard_failure_zero']
         and len(binding['candidates']) == 2, 'Same fixed checkpoint graph and fixed requests')
    for role, descriptor in (('model', binding['solver_model']), ('baseline', binding['baseline']),
                             ('free', binding['candidates'][0])):
        keys(descriptor, ('name', 'bytes', 'sha256'), 'saved original member')
        need(descriptor['name'] == 'graphs/graph_%02d/%s' % (index, NAMES[role])
             and descriptor['bytes'] == spec[role]['bytes'] == len(words[role])
             and descriptor['sha256'] == spec[role]['sha256'] == sha(words[role]),
             'Whole saved graph member agrees with the sealed upstream binding')
    model = read_model(words['model'], binding['model_identity'])
    need(model.prefix == spec['prefix'] and model.checkpoint == binding['checkpoint']['descriptor']['sha256']
         and model.original_identity == binding['original_model_identity'], 'Original model/checkpoint identity')
    sources = dict(model.bindings)
    need(sources['original_archive'] == external['original_archive_sha256']
         and sources['original_audit'] == external['original_audit_sha256'], 'Same full original archive and prior audit')
    baseline, free = values['baseline'], values['free']
    need(canonical(baseline) == words['baseline'] and canonical(free) == words['free'],
         'Complete original solver serialization is canonical')
    need(free['schema'] == 'fixed-generator-original-portfolio-candidate-v1'
         and free['contract'] == 'free_CE' and free['model_identity'] == model.identity
         and free['result']['model_identity'] == model.identity
         and free['result']['policy'] is not None
         and free['result']['constraints'] == {'failure_budget': None, 'modal_lower': [None] * 4},
         'The saved FREE policy is from this exact unconstrained request')
    return model, baseline, free


def run(args):
    sys.dont_write_bytecode = True
    started = time.monotonic_ns()
    need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules), 'Independent standard-library process')
    source_words, source_ids = read_sources(args.source_manifest_sha256)
    spec, spec_raw, spec_id = request(args.request, args.request_sha256)
    output = Output(args.output, (spec['original_output_root'], ROOT))
    errors, inputs, identities, proofs = [], {}, {}, {}
    result = dict(schema='independent-public-path-audit-content-v1', passed=False,
        finalization_pending=True, source_manifest_sha256=args.source_manifest_sha256,
        request_sha256=args.request_sha256, arm=spec['arm'], graph_index=spec['graph_index'],
        prefix=spec['prefix'], one_graph_only=True, original_artifact_gate_reexecuted=False,
        independent_optimizer_proof=False, CE_enclosure_recomputed=False,
        private_originals=True, source_occurrence_trajectory_reconstruction_claimed=False)

    def failure(error, stage):
        output.finalizing = True
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        sys.stderr.write(full.decode())
        row = dict(stage=stage, type=type(error).__name__, trace_retained=False)
        errors.append(row)
        try:
            output.write('FAILURE_%02d.txt' % (len(errors) - 1), full, 8 * 1024**2)
            row['trace_retained'] = True
        except BaseException:
            traceback.print_exc(file=sys.stderr)

    try:
        output.write('REQUEST.private.json', spec_raw, 65536)
        output.json('REQUEST_IDENTITY_BEFORE.json', spec_id)
        for name, raw in source_words.items():
            output.write('source/' + name, raw, 262144)
        output.json('SOURCE_IDENTITIES_BEFORE.json', source_ids)
        for role, cap in CAPS.items():
            inputs[role], identities[role] = read_original(spec[role]['path'], cap, spec[role])
            output.write('original/' + role + '.json', inputs[role], cap)
        output.json('INPUT_IDENTITIES_BEFORE.json', identities)
        model, baseline, free = check_bindings(spec, inputs)
        result['model_identity'] = model.identity
        for name, policy, projection, original in (
                ('baseline', baseline['policy'], baseline['projection'], True),
                ('free', free['result']['policy'], free['result']['projection'], False)):
            proof = audit_projection(model, policy, projection, baseline=original)
            descriptor = output.json(name.upper() + '_PATHS.private.json', proof, 4 * 1024**2)
            proofs[name] = dict(descriptor=descriptor, complete_terminal_paths=proof['complete_terminal_paths'],
                               public_states=proof['public_states'], terminal_sources=proof['terminal_sources'],
                               conditional_atoms_covered=proof['conditional_atoms_covered'])
    except BaseException as error:
        failure(error, 'input-binding-or-exact-path-audit')
    finally:
        output.finalizing = True
        try:
            after_words, after_source = read_sources(args.source_manifest_sha256)
            need(after_words == source_words and after_source == source_ids, 'All reader sources unchanged')
            output.json('SOURCE_IDENTITIES_AFTER.json', after_source)
            after_raw, after_id = read_original(args.request, 65536)
            need(after_raw == spec_raw and after_id == spec_id, 'Complete request identity unchanged')
            output.json('REQUEST_IDENTITY_AFTER.json', after_id)
            after_inputs = {}
            for role, identity in identities.items():
                raw, after_inputs[role] = read_original(spec[role]['path'], CAPS[role], spec[role])
                need(raw == inputs[role] and after_inputs[role] == identity, 'Every inspected original remains unchanged')
            output.json('INPUT_IDENTITIES_AFTER.json', after_inputs)
            need(set(identities) == set(CAPS) and set(proofs) == {'baseline', 'free'},
                 'Complete original and both-policy audit coverage')
            need(not (Path(spec['original_output_root']) / 'FINALIZATION_FAILURE.private.json').exists()
                 and not any(name.split('.')[0] in FORBIDDEN for name in sys.modules),
                 'No later upstream failure or scientific module import')
            result['source_and_original_inputs_unchanged'] = True
        except BaseException as error:
            failure(error, 'final-source-and-input-rechecks')
    result.update(arithmetic_completed=not errors, failures=errors, proofs=proofs,
                  wall_nanoseconds=time.monotonic_ns() - started)
    try:
        content = output.json('AUDIT_CONTENT.private.json', result, 1048576)
        manifest = output.finish(require_complete=not errors)
        terminal = dict(schema='independent-public-path-audit-terminal-v1', passed=not errors,
            finalization_complete=True, content=content, manifest=manifest,
            failure_override_must_be_absent='FINALIZATION_FAILURE.json',
            actual_process_exit0_required=True, original_artifact_gate_replaced=False)
        output.json('TERMINAL.json', terminal)
        return dict(result, passed=terminal['passed'], finalization_pending=False, finalization_complete=True)
    except BaseException as error:
        failure(error, 'finalization')
        try:
            output.json('FINALIZATION_FAILURE.json', dict(passed=False, failures=errors))
            output.json('FAILED_INVENTORY.json', output.inventory(), 4 * 1024**2)
        except BaseException:
            traceback.print_exc(file=sys.stderr)
        return dict(result, passed=False, finalization_complete=False, failures=errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--request-sha256', required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    result = run(parser.parse_args())
    print(__import__('json').dumps({key: result[key] for key in
        ('passed', 'arm', 'graph_index', 'prefix', 'proofs')}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
