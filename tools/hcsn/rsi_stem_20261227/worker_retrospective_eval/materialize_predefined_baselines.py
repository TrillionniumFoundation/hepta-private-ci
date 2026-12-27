"""Serialize two already-defined TRAIN-only baseline formulas; no search/test/GPU."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import sys
import numpy as np

PLAN_SHA = 'f38776908f6915a60f5413c04f0819e8483766160bbcd6674907cc88593ac393'
PHASE_HASHES = {'common.py': 'a16e1282c1747409203c6175a7a271df18e99ec6f90c9456a847842d2967591b', 'data.py': '6f5c32a76aca28e1986ef79fd9808a7487dd8a4acd5b82acf8dd2331ee2b15d5', 'fit.py': '18ea33b015c5155cde0376afa9376d90b867b3db85e152eecddeacc039ab4d67', 'phase.py': '0c8f7c11718db8ac06375ec466a2e2540521b1ecc0001a2d6f89556a8ff5bcc4'}


def fixed_patches(train, compressed, pack):
    """Exact constant/exe_shrink20 formulas from frozen fit.candidate_heads."""
    x, inverse, count, sumy, positives = compressed(train)
    n = count.sum()
    width = x.shape[1]
    if width != 16 or not 0 < positives.sum() < n:
        raise ValueError('fixed baseline TRAIN schema/class population invalid')
    mean = float(sumy.sum() / n)
    rate = float(positives.sum() / n)
    logit = float(np.log(rate / (1 - rate)))
    zero = np.zeros(width)
    patches = {'constant': pack(zero, mean, zero, logit)}
    cost_w = np.zeros(width)
    failure_w = np.zeros(width)
    category_counts = []
    for cls in range(8):
        take = x[:, cls] == 1
        cn = count[take].sum()
        cm = (sumy[take].sum() + 20 * mean) / (cn + 20)
        cp = (positives[take].sum() + 20 * rate) / (cn + 20)
        cost_w[cls] = cm
        failure_w[cls] = np.log(cp / (1 - cp))
        category_counts.append(int(cn))
    patches['exe_shrink20'] = pack(cost_w, 0., failure_w, 0.)
    return patches, x, inverse, dict(physical_train_rows=int(n), unique_train_inputs=len(x), width=width, category_physical_counts=category_counts,
                                    mean_log1p_seconds=mean, conditional_nonzero_exit_rate=rate, shrinkage_pseudocount=20)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('phase-root', 'phase-source', 'output'):
        p.add_argument('--' + key, required=True)
    args = p.parse_args()
    import hashlib
    def sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    source = Path(args.phase_source).resolve()
    if {name: sha(source / name) for name in PHASE_HASHES} != PHASE_HASHES:
        raise ValueError('original four source hashes changed')
    sys.path.insert(0, str(source))
    import torch
    from common import load_plan, sha_file, write_json
    from data import load_view
    from fit import compressed, infer, metrics, pack
    torch.set_num_threads(2)
    root = Path(args.phase_root)
    if sha_file(root / 'plan.json') != PLAN_SHA:
        raise ValueError('wrong original plan')
    plan = load_plan(root)
    destination = Path(args.output)
    if destination.exists() and any(destination.iterdir()):
        raise FileExistsError('new baseline output must be empty')
    selection_path = root / 'fit' / 'metadata' / 'selection.json'
    selection_sha = sha_file(selection_path)
    selection = json.loads(selection_path.read_text())
    if selection['plan_sha256'] != PLAN_SHA or selection['phase_sources'] != PHASE_HASHES or selection['worker_test_used'] or selection['development_used_for_selection']:
        raise ValueError('metadata selection is not the frozen TRAIN selection')
    original_path = root / 'fit' / 'metadata' / 'predefined_baselines.json'
    original_sha = sha_file(original_path)
    original = json.loads(original_path.read_text())
    if original['plan_sha256'] != PLAN_SHA or original['metadata_selection_sha256'] != selection_sha or original['worker_test_used']:
        raise ValueError('old fixed-baseline aggregate source changed')
    train = load_view(plan, 'final', 'fit')
    patches, inputs, inverse, stats = fixed_patches(train, compressed, pack)
    values = {}
    for name, patch in patches.items():
        pred = infer(inputs, patch)
        expanded = {key: (value[inverse] if isinstance(value, np.ndarray) else value) for key, value in pred.items()}
        actual = metrics(train, expanded)
        if actual != original['results'][name]['train']:
            raise ValueError('full TRAIN aggregate dictionary does not exactly reproduce original baseline: ' + name)
        values[name] = actual
    if sha_file(selection_path) != selection_sha or sha_file(original_path) != original_sha or sha_file(root / 'plan.json') != PLAN_SHA:
        raise ValueError('original sources changed during baseline serialization')
    bindings = {}
    destination.mkdir(parents=True, exist_ok=True)
    for name, patch in patches.items():
        target = destination / (name + '.npz')
        with open(target, 'xb') as f:
            np.savez_compressed(f, **patch, selection_sha256=np.asarray(selection_sha), baseline_kind=np.asarray(name))
            f.flush()
            os.fsync(f.fileno())
        bindings[name] = dict(path=str(target.resolve()), sha256=sha_file(target), bytes=target.stat().st_size)
    report = dict(schema='hepta.worker.fixed-baseline-parameter-serialization.v1', created_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                  source_sha256=sha_file(__file__), phase_sources=PHASE_HASHES, plan_sha256=PLAN_SHA, train_view=plan['views']['final']['fit'],
                  metadata_selection_sha256=selection_sha, original_predefined_baselines_report_sha256=original_sha,
                  parameters=bindings, formulas_previously_defined_in_frozen_fit_source=True, baseline_hyperparameters_reselected=False,
                  parameter_bytes_previously_saved=False, parameter_serialization_now=True, train_sufficient_statistics_recomputed_now=True,
                  no_candidate_search_or_svd_or_irls=True, full_train_metric_dictionaries_exactly_reproduced=True,
                  worker_test_used=False, future_metrics_used=False, development_rows_loaded=False, development_metrics_used_for_validation=False,
                  gpu_used=False, original_six_models_and_metadata_head_modified=False, statistics=stats, train_metrics=values,
                  parameter_profile='pack FP32 cost weights/bias and symmetric two-logit weights/bias; original fit.infer CPU threads=2',
                  cpu_profile=dict(python=sys.version.split()[0], torch=str(torch.__version__), threads=torch.get_num_threads()))
    write_json(destination / 'materialization.json', report)
    print(json.dumps(dict(event='fixed_train_baseline_parameters_serialized', path=str((destination / 'materialization.json').resolve()), sha256=sha_file(destination / 'materialization.json'), parameter_bindings=bindings, test_read=False, gpu_used=False, full_train_metric_equality=True)), flush=True)


if __name__ == '__main__':
    main()
