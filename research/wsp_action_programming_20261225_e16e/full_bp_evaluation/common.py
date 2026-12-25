from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time

import numpy as np


def identity(payload):
    return dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())


def read(path, expected=None):
    before = path.stat()
    payload = path.read_bytes()
    after = path.stat()
    assert (before.st_size, before.st_mtime_ns, before.st_ino) == (after.st_size, after.st_mtime_ns, after.st_ino)
    if expected is not None:
        assert all(identity(payload)[key] == expected[key] for key in ('bytes', 'sha256')), str(path)
    return payload


def document(path, expected=None):
    payload = read(path, expected)
    return json.loads(gzip.decompress(payload) if payload[:2] == b'\x1f\x8b' else payload)


def load_member(root, entry):
    relative = Path(entry['file'])
    assert not relative.is_absolute() and '..' not in relative.parts
    return document(root / relative, entry)


def module(path, name):
    specification = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(loaded)
    return loaded


class Evidence:
    def __init__(self, root, limit):
        self.root, self.limit, self.used = root, limit, 0

    def save(self, filename, value, binary=False):
        payload = value if binary else (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
        if filename.endswith('.gz'):
            payload = gzip.compress(payload, mtime=0)
        assert len(payload) <= 4 << 20 and self.used + len(payload) <= self.limit
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        self.used += len(payload)
        return dict(file=filename, **identity(payload))


def admit(root, descriptor, frozen, evidence):
    started = time.process_time()
    for filename, expected in frozen['sources'].items():
        read(root / filename, expected)
    for name, expected in frozen['external'].items():
        read(Path(descriptor['external'][name]), expected)
    release = document(root / 'ACCESS_RELEASE.json')
    for relative, expected in release['pins'].items():
        read(root.parent / relative, expected)
    baseline_root = root.parent / 'full_bp_baseline'
    fit_freeze = document(baseline_root / 'SOURCE_FREEZE.json')
    for filename, expected in fit_freeze['source_pins'].items():
        read(baseline_root / filename, expected)
    fit_inputs = document(baseline_root / 'INPUTS.private.json', fit_freeze['input_manifest'])
    fit_result = document(baseline_root / 'run1/RESULT.private.json')
    parameter_freeze = document(baseline_root / 'run1/PARAMETERS_FROZEN.json')
    assert fit_result['completed'] and fit_result['completed_updates'] == fit_result['training_encoder_backward_calls'] == 4096
    assert datetime.fromisoformat(parameter_freeze['frozen_at_UTC']) <= datetime.fromisoformat(release['released_at_UTC'])
    artifacts = {name: read(baseline_root / 'run1' / name, expected) for name, expected in parameter_freeze['artifacts'].items()}
    core = module(baseline_root / 'core.py', 'bp_frozen_core')
    original_model = document(Path(fit_inputs['files']['e6']['path']), fit_inputs['files']['e6']['pin'])
    checkpoint = json.loads(gzip.decompress(artifacts['CHECKPOINT.private.json.gz']))
    assert {key: value for key, value in original_model.items() if key != 'network'} == {key: value for key, value in checkpoint.items() if key != 'network'}
    assert checkpoint['network']['w2'][3] == original_model['network']['w2'][3]
    assert checkpoint['network']['b2'][3] == original_model['network']['b2'][3]
    parameters = np.frombuffer(artifacts['PARAMETERS.f64le'], dtype='<f8').copy()
    risk_weights = np.frombuffer(artifacts['RISK_COEFFICIENTS.f64le'], dtype='<f8').reshape(3, 4)
    reconstructed = core.initial_parameters(checkpoint)
    reconstructed[-12:] = risk_weights.ravel()
    assert reconstructed.tobytes() == parameters.tobytes()
    baseline = core.initial_parameters(original_model)
    assert (parameters - baseline).astype('<f8').tobytes() == artifacts['DELTA.f64le']
    exact_squared = sum(((Fraction(float(value)) - Fraction(float(parent))) ** 2
                         for value, parent in zip(parameters, baseline, strict=True)), Fraction())
    fit_protocol = document(baseline_root / 'PROTOCOL.json')
    assert exact_squared <= Fraction(fit_protocol['radius']) ** 2
    reference_loader = module(Path(descriptor['external']['reference_data']), 'bp_reference_loader')
    scientific = document(Path(fit_inputs['files']['scientific_protocol']['path']))
    reference = reference_loader.load_reference(Path(fit_inputs['roots']['reference']),
        dict(scientific_protocol_sha256=fit_inputs['files']['scientific_protocol']['pin']['sha256'],
             prior_evaluation_protocol_sha256=fit_inputs['files']['evaluation_protocol']['pin']['sha256']))
    interface = module(Path(fit_inputs['files']['interface']['path']), 'bp_original_interface')
    interfaces = interface.load_interfaces(np, Path(fit_inputs['files']['source_identity']['path']).parent)
    actor = interfaces.Actor(checkpoint)
    audit = dict(accepted=True, changed_words=int(np.count_nonzero(parameters != baseline)), editable_words=4287,
        delta_transport_bytes=len(artifacts['DELTA.f64le']), checkpoint_bytes=len(artifacts['CHECKPOINT.private.json.gz']),
        extra_coefficient_bytes=96, original_checkpoint=fit_inputs['files']['e6']['pin'], artifacts=parameter_freeze['artifacts'],
        exact_norm_squared=str(exact_squared), exact_radius_squared=str(Fraction(fit_protocol['radius']) ** 2),
        fixed_nonnetwork_fields=True, original_fourth_head_words_unchanged=True, analytic_terminal_decoder_required=True,
        fit_CPU_seconds=fit_result['CPU_seconds'], fitting_backward_calls=4096, evaluation_backward_calls=0,
        physical_edit_price='UNKNOWN', production_adoption=False, CPU_seconds=time.process_time() - started,
        admitted_at_UTC=datetime.now(timezone.utc).isoformat())
    evidence.save('CHECKPOINT_ADMISSION.json', audit)
    return reference, actor, core, parameters, risk_weights, audit
