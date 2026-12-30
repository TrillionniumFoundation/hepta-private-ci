"""Native CPU replay of every sealed GELU candidate; no fitting or selection."""
import json
from pathlib import Path
import time
import numpy as np
from run_gelu_protocol import (array_sha, cost, export_parameters, load_verified,
                               metrics, parser, prepare, sha, write_json)


def main():
    p = parser()
    p.add_argument('--fit-seal', type=Path, required=True)
    p.add_argument('--fit-seal-sha256', required=True)
    args = p.parse_args(); started = time.perf_counter()
    output = args.out / 'GELU_NATIVE_RESULTS.json'
    if output.exists():
        raise ValueError('preserve existing native result')
    protocol, manifest, data = load_verified(args)
    listed = {(args.source_root / x['path']).resolve() for x in json.loads(args.source_manifest.read_text())['files']}
    if Path(__file__).resolve() not in listed or sha(args.fit_seal) != args.fit_seal_sha256:
        raise ValueError('native source or fit seal identity mismatch')
    seal = json.loads(args.fit_seal.read_text())
    for key, expected in [('input_sha256', protocol['input_sha256']), ('protocol_sha256', args.protocol_sha256),
                          ('source_manifest_sha256', args.source_manifest_sha256)]:
        if seal[key] != expected:
            raise ValueError('fit seal does not bind this frozen task')
    fit_path = args.fit_seal.parent / 'GELU_F64_RESULTS.json'
    candidate_path = args.fit_seal.parent / 'GELU_CANDIDATES.private.npz'
    if sha(fit_path) != seal['results_sha256'] or sha(candidate_path) != seal['candidate_archive_sha256']:
        raise ValueError('sealed candidates or fixed F64 report changed')
    fit = json.loads(fit_path.read_text())
    expected_ids = [f'{family}_r{radius:g}_eta{eta:g}' for family in protocol['families']
                    for radius in protocol['radii'] for eta in protocol['etas']]
    if (not fit['complete'] or [row['id'] for row in fit['records']] != expected_ids
            or len(expected_ids) != protocol['candidate_count']
            or seal['all_planned_candidates_recorded'] != len(expected_ids)):
        raise ValueError('frozen planned candidate coverage changed')
    with np.load(candidate_path, allow_pickle=False) as archive:
        candidates = {key: archive[key].copy() for key in archive.files}
    expected_arrays = {row['id']+'__'+key for row in fit['records'] if row['status'] == 'exported'
                       for key in ['u', 'a1', 'a3', 'ideal_logits', 'stored_f64_logits']}
    if set(candidates) != expected_arrays:
        raise ValueError('sealed candidate array coverage changed')
    model, scales, masses, _, _ = prepare(data, protocol)
    import torch
    from torch.nn import functional as functional
    if str(torch.__version__) != '2.13.0+cpu' or torch.version.cuda is not None or torch.version.hip is not None:
        raise ValueError('original native CPU Torch profile mismatch')
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    def tensor(value):
        return torch.from_numpy(np.array(value, dtype=np.float32, copy=True, order='C'))
    native = {key: tensor(data[key]) for key in ['base_ln_weight', 'base_ln_bias', 'base_w1', 'base_b1',
              'b1', 'base_w3', 'base_b3', 'b3']}
    body_rows, head_rows = torch.arange(4), torch.tensor([0])
    width = data['h1'].shape[-1]

    def replay(a1, a3):
        outputs = {'h1': [], 'z': [], 'h3': [], 'logits': []}
        aa1, aa3 = tensor(a1), tensor(a3)
        with torch.no_grad():
            for m in data['marker_m']:
                h1 = functional.layer_norm(tensor(m[None]), (width,), native['base_ln_weight'], native['base_ln_bias'], 1e-5)
                z = functional.linear(h1, native['base_w1'], native['base_b1']).index_add(
                    -1, body_rows, functional.linear(functional.linear(h1, aa1), native['b1']))
                h3 = functional.gelu(z, approximate='none')
                logits = functional.linear(h3, native['base_w3'][None], native['base_b3']).index_add(
                    -1, head_rows, functional.linear(functional.linear(h3, aa3), native['b3'])).squeeze(-1)
                for key, value in [('h1', h1), ('z', z), ('h3', h3), ('logits', logits)]:
                    if value.dtype != torch.float32 or value.device.type != 'cpu':
                        raise ValueError('native dtype or device changed')
                    outputs[key].append(value[0].detach().numpy().copy())
        return {key: np.stack(value) for key, value in outputs.items()}

    baseline = replay(data['a1'], data['a3'])
    baseline_checks = {}
    for key, source in [('h1', 'h1'), ('z', 'native_z'), ('h3', 'captured_h3'), ('logits', 'captured_logits')]:
        target = data[source].astype(np.float32)
        finite = bool(np.isfinite(baseline[key]).all())
        baseline_checks[key] = {'bitwise_equal': bool(np.array_equal(baseline[key].view(np.uint32), target.view(np.uint32))),
            'finite': finite,
            'max_abs_error': float(np.max(np.abs(baseline[key].astype(np.float64) - target.astype(np.float64)))) if finite else None,
            'actual_sha256': array_sha(baseline[key]), 'captured_sha256': array_sha(target)}
    records = []
    for row in fit['records']:
        cid = row['id']
        if row['status'] != 'exported':
            records.append({'id': cid, 'status': 'not_exported_in_frozen_fit', 'original_error_type': row.get('error_type')})
            continue
        try:
            a1, a3, u = [candidates[cid+'__'+key] for key in ['a1', 'a3', 'u']]
            for key, value in [('a1', a1), ('a3', a3), ('u', u)]:
                if array_sha(value) != row['candidate_array_sha256'][key]:
                    raise ValueError('stored candidate array identity changed')
            ea1, ea3, storage = export_parameters(model, scales, u, data, row['radius'], protocol)
            if not np.array_equal(a1.view(np.uint32), ea1.view(np.uint32)) or not np.array_equal(a3.view(np.uint32), ea3.view(np.uint32)):
                raise ValueError('physical reconstruction differs from sealed parameters')
            actual = replay(a1, a3)
            finite = all(np.isfinite(x).all() for x in actual.values())
            if not finite:
                raise ValueError('nonfinite native output')
            reference, ideal = candidates[cid+'__stored_f64_logits'], candidates[cid+'__ideal_logits']
            records.append({'id': cid, 'status': 'replayed', 'native_outputs_finite': finite,
                'stored_budget': storage, 'native_logits_sha256': array_sha(actual['logits']),
                'native_metrics': metrics(actual['logits'].astype(np.float64), data['targets'], data['target_slots'], masses),
                'max_abs_native_vs_stored_f64': float(np.max(np.abs(actual['logits']-reference))),
                'max_abs_native_vs_ideal_f64': float(np.max(np.abs(actual['logits']-ideal))),
                'native_argmax_equals_stored_f64': bool(np.array_equal(actual['logits'].argmax(1), reference.argmax(1))),
                'native_adoption_authorized': False})
        except Exception as error:
            records.append({'id': cid, 'status': 'replay_failed', 'error_type': type(error).__name__, 'error': str(error)})
    unchanged = (sha(args.fit_seal) == args.fit_seal_sha256 and sha(args.inputs) == protocol['input_sha256']
        and sha(args.input_manifest) == protocol['input_manifest_sha256']
        and sha(fit_path) == seal['results_sha256'] and sha(candidate_path) == seal['candidate_archive_sha256']
        and sha(args.protocol) == args.protocol_sha256 and sha(args.source_manifest) == args.source_manifest_sha256)
    for item in json.loads(args.source_manifest.read_text())['files']:
        unchanged = unchanged and sha(args.source_root / item['path']) == item['sha256']
    if not unchanged or torch.cuda.is_initialized():
        raise ValueError('frozen input or CPU-only invariant changed')
    exported = [r for r in records if r['status'] != 'not_exported_in_frozen_fit']
    result = {'schema': 'hepta.gelu.frozen_native_replay.v1', 'complete': True,
        'input_sha256': protocol['input_sha256'], 'protocol_sha256': args.protocol_sha256,
        'source_manifest_sha256': args.source_manifest_sha256, 'fit_seal_sha256': args.fit_seal_sha256,
        'torch': str(torch.__version__), 'dtype': 'torch.float32', 'device': 'cpu',
        'groups_concatenated_for_execution': False, 'population': protocol['population'],
        'baseline': baseline_checks, 'baseline_all_bitwise_equal': all(x['bitwise_equal'] for x in baseline_checks.values()),
        'records': records, 'actual_candidate_count': len(records), 'planned_candidate_count': protocol['candidate_count'],
        'exported_candidates': len(exported),
        'all_exported_candidates_replayed_finite': bool(exported) and all(r.get('native_outputs_finite', False) for r in exported),
        'all_exported_stored_budgets_passed': bool(exported) and all(r.get('stored_budget', {}).get('stored_budget_passed', False) for r in exported),
        'cross_library_accuracy_threshold_imposed': False, 'sources_and_inputs_unchanged': unchanged,
        'encoder_forwards': 0, 'fitting_steps': 0, 'production_writes': 0, 'no_winner_selected': True,
        'cost': cost(started), 'cost_includes_lazy_torch_import': True}
    args.out.mkdir(parents=True, exist_ok=True)
    write_json(output, result)
    print(json.dumps({'native_result_sha256': sha(output), 'records': len(records),
                      'baseline_all_bitwise_equal': result['baseline_all_bitwise_equal'], 'cost': result['cost']}))


if __name__ == '__main__':
    main()
