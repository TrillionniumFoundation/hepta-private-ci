"""Two matched trees fitted only to the original first 384 bank rows."""
import hashlib
from pathlib import Path
import time
import numpy as np
from fee_dependencies import sha, write_json
from fee_fit import fit
import fee_model_io
from fee_tree import KINDS


def fit_models(bank, run_identity, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    if bank['root_features'].shape != (512, 15) or bank['indices'].shape != (512,):
        raise ValueError('The complete fixed original bank is required')
    binding = {'run_identity': run_identity, 'fit_rows': 384,
               'fit_index_words_sha256': hashlib.sha256(bank['indices'][:384].tobytes()).hexdigest(),
               'bank_sha256': run_identity['prior_bank_sha256']}
    models, records, statistics = {}, {}, {}
    for kind, target in zip(KINDS, ('static_moments', 'static_mean_loss')):
        started = time.perf_counter()
        tree, stats, candidates = fit(bank['root_features'][:384], bank[target][:384], kind)
        stats['fit_seconds'] = time.perf_counter()-started
        record = fee_model_io.save(folder/(kind+'.json'), tree, binding)
        models[kind] = fee_model_io.load(folder/record['file'], record, binding)
        np.savez_compressed(folder/(kind+'_candidates.npz'), candidates=candidates)
        stats['candidate_ledger_sha256'] = sha(folder/(kind+'_candidates.npz'))
        write_json(folder/(kind+'_fit.json'), stats)
        records[kind], statistics[kind] = record, stats
    summary = {'schema': 'hepta.fee-aware-tree.fit.v1', 'run_identity': run_identity,
               'model_binding': binding, 'models': records, 'statistics': statistics,
               'fit_rows': 384, 'calibration_fit_rows': 0, 'validation_fit_rows': 0,
               'new_counterfactual_generator_calls': 0, 'new_generator_updates': 0,
               'new_linear_solves': 0, 'new_backpropagation_calls': 0,
               'hyperparameter_search': False}
    write_json(folder/'FIT_SUMMARY.json', summary)
    return models, summary
