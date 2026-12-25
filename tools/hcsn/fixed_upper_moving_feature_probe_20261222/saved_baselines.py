"""Strict reuse of pinned, already evaluated history-probe baseline endpoints."""
import io
import json
from pathlib import Path
import zipfile
import numpy as np
from assembly import HERE, BASE, array_identity, design
from prepare import ensure, sha
from readout import classification

NAMES = ('reservoir_last6', 'reservoir_history48', 'input_flat40')
MEMBERS = ('RESULTS.json', 'TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz')
LIMIT = 16*1024*1024


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            ensure(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError('nonfinite JSON constant: '+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def checked_zip(raw, *, expected=None, member_limit=4096):
    ensure(len(raw) <= LIMIT, 'compressed archive exceeds fixed limit')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        items = archive.infolist()
        names = [i.filename for i in items]
        ensure(len(items) <= member_limit and len(set(names)) == len(names), 'member count or duplicates')
        ensure(sum(i.file_size for i in items) <= LIMIT, 'expanded archive exceeds fixed limit')
        ensure(all(not i.is_dir() and '/' not in i.filename and '\\' not in i.filename
                   and not i.flag_bits & 1 for i in items), 'unexpected archive member')
        if expected is not None:
            ensure(set(names) == set(expected) and len(names) == len(expected), 'archive inventory differs')
        return {name: archive.read(name) for name in names}


def selected_npz(raw, identities):
    members = checked_zip(raw)
    result = {}
    for key, identity in identities.items():
        ensure(key+'.npy' in members, 'missing selected baseline array')
        array = np.load(io.BytesIO(members[key+'.npy']), allow_pickle=False, max_header_size=16384)
        ensure(isinstance(array, np.ndarray) and array.dtype.kind in 'fiu'
               and np.isfinite(array).all(), 'invalid selected baseline numeric array')
        ensure(array_identity(array) == identity, 'selected baseline array identity differs')
        result[key] = array
    return result


def contract(record, settings):
    history = BASE/'fixed_upper_history_probe_20261222'
    path = (history/'protocol_versions'/'PROTOCOL_V2.json' if record['original_route'] == 'Colab qiqian v2'
            else history/'PROTOCOL.json')
    raw = path.read_bytes()
    ensure(sha(raw) == record['protocol_sha256'], 'saved baseline protocol identity differs')
    old = strict_json(raw)
    for key in ('lambda', 'max_iterations', 'stationarity_relative', 'armijo_c', 'shrink', 'max_backtracks'):
        ensure(old['frozen_ce'][key] == settings[key], 'baseline/new head optimization contracts differ')
    ensure(old['frozen_ce']['lambda'] == 1 and
           old['frozen_ce']['prior'] == 'all-zero head of shape(features+1,10), including intercept',
           'baseline zero prior or lambda differs')
    ensure(old['standardization']['formula'] == '(x-mean)/max(population_std,1e-4)'
           and old['standardization']['intercept'] is True, 'baseline normalization differs')


def load(seed, data, spec, budget):
    """Called only after the four new fit endpoints are locked; never invokes a solver."""
    budget.check()
    raw_ids = (HERE/'BASELINE_IDENTITIES.json').read_bytes()
    ensure(sha(raw_ids) == spec['baselines']['identities_sha256'], 'baseline identity manifest changed')
    document = strict_json(raw_ids)
    record = document['records'][str(seed)]
    contract(record, spec['frozen_ce'])
    path = BASE.parent.parent/record['artifact_path']
    raw = path.read_bytes()
    ensure(len(raw) == record['artifact_bytes'] and sha(raw) == record['artifact_sha256'],
           'saved baseline artifact differs')
    members = checked_zip(raw, expected=MEMBERS, member_limit=4)
    ensure({key: sha(value) for key, value in members.items()} == record['member_sha256'],
           'saved baseline member identity differs')
    old = strict_json(members['RESULTS.json'])
    ensure(old['status'] == 'completed' and old['seed'] == seed and
           old['frozen_commit'] == record['frozen_commit'] and
           old['protocol_sha256'] == record['protocol_sha256'] and
           old['source_sha256'] == record['source_sha256'], 'saved baseline result identity differs')
    ensure({key: sha(members[key]) for key in old['output_sha256']} == old['output_sha256'],
           'saved baseline payload identity differs')
    parameters = selected_npz(members['PARAMETERS.npz'], record['selected_arrays']['PARAMETERS.npz'])
    outputs = selected_npz(members['OUTPUTS.npz'], record['selected_arrays']['OUTPUTS.npz'])
    for key in ('fit_x', 'fit_y', 'fit_ids', 'development_x', 'development_y', 'development_ids'):
        ensure(array_identity(outputs[key]) == array_identity(data[key]), 'old/new selected data differ')
    raw_features = {}
    for split, rows in (('fit', 128), ('development', 256)):
        history = outputs['reservoir_'+split+'_history']
        ensure(history.shape == (rows, 8, 6), 'saved reservoir time axis differs')
        raw_features[split] = dict(reservoir_last6=history[:, -1],
                                  reservoir_history48=history.reshape(rows, 48),
                                  input_flat40=outputs[split+'_x'].reshape(rows, 40))
    descriptors, metrics, logits = {}, {}, {}
    for name in NAMES:
        budget.check()
        mean, scale = parameters['mean_'+name], parameters['scale_'+name]
        prior, head = parameters['prior_'+name], parameters['head_'+name]
        width = raw_features['fit'][name].shape[1]
        ensure(prior.shape == head.shape == (width+1, 10) and not np.count_nonzero(prior),
               'baseline zero prior shape differs')
        fit = raw_features['fit'][name]
        ensure(np.allclose(mean, fit.mean(axis=0), atol=2e-13, rtol=2e-13)
               and np.allclose(scale, np.maximum(fit.std(axis=0), 1e-4), atol=2e-13, rtol=2e-13),
               'saved baseline standardizer does not match current fit rows')
        metrics[name], descriptors[name] = {}, {}
        for split in ('fit', 'development'):
            budget.check()
            values = raw_features[split][name]
            computed = design(values, mean, scale)@head
            saved = outputs[name+'_'+split+'_logits']
            ensure(np.allclose(computed, saved, atol=2e-11, rtol=2e-11), 'baseline endpoint/logit mismatch')
            logits[name+'_'+split+'_logits'] = saved
            metrics[name][split], _ = classification(saved, data[split+'_y'])
            expected = record['retained_metrics'][name][split]
            for key, value in metrics[name][split].items():
                ensure(np.isclose(value, expected[key], atol=2e-11, rtol=2e-11), 'baseline metric mismatch')
            descriptors[name][split] = array_identity(values)
    receipt = dict(artifact_sha256=record['artifact_sha256'], frozen_commit=record['frozen_commit'],
                   protocol_sha256=record['protocol_sha256'], original_route=record['original_route'],
                   original_environment=record['environment'], original_phases=record['original_phases'],
                   original_compute_envelope=record['original_compute_envelope'],
                   selected_arrays=record['selected_arrays'], representation_arrays=descriptors,
                   source_sha256=record['source_sha256'], optimizer_status=record['retained_optimizer_status'],
                   new_optimizer_calls=0, new_neural_forward_calls=0, new_bp_calls=0,
                   timing_scope='Saved baseline timing is contextual provenance, not a contemporaneous speed comparison.')
    return raw_features, parameters, logits, metrics, receipt
