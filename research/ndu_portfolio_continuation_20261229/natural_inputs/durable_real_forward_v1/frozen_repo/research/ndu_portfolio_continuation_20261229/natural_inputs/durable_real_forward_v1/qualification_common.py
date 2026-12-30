"""Fixed identities and read-only comparisons for the durable real-model run."""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path

from durable_state_v1.budget_types import Cost
from durable_state_v1.durable_owner import DurableOwner
from durable_real_forward_v1.durable_bridge import DurableProcess, make_adapter
from real_adapters import canonical_digest

MANIFEST_SHA256 = 'b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998'
KINDS = ('text', 'image', 'speech')
RAW_FILES = ('text.tokens.u8', 'image.pixels.u8', 'speech.pcm.s16le', 'speech.valid.u32le')
WEIGHT_FILES = ('INPUT_MANIFEST.json', 'text.pt', 'image.pt', 'speech.pt',
                'image.config.json', 'speech.config.json')
LIMITS = Cost(dense_macs=2532864, neural_calls=20, events=171, output_bytes=19536)
EXPECTED_PREFIX = dict(dense_macs=2023936, neural_calls=7, events=160)
EXPECTED_SUFFIX = dict(dense_macs=508928, neural_calls=13, events=11)
LOST_OPERATION = 'text:009'
CRASH_CODE = 61
OBJECTIVE = dict(schema='hepta.durable-real-forward-objective.v1',
    required_modalities=list(KINDS), same_context_multimodal_claim=False,
    objective='recover committed tensor state and output after an actual process exit',
    output_unit='newly produced logical tensor bytes committed once to durable outbox',
    external_delivery_acknowledged=False, training_updates=0,
    ndu_utility_or_global_optimality_claim=False)
OBJECTIVE_DIGEST = canonical_digest(OBJECTIVE)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as handle:
        handle.write(raw)
    return raw


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=sha(raw))


def meter_totals(rows):
    return {axis:sum(row[axis] for row in rows.values())
            for axis in ('dense_macs', 'neural_calls', 'events')}


def register(owner, run_id, store, input_digests):
    owner.create_run(run_id, LIMITS, OBJECTIVE_DIGEST, maximum_operations=64,
                     maximum_retained_bytes=64*1024*1024)
    result = {}
    for kind in KINDS:
        adapter, binding = make_adapter(store, kind, input_digests[kind], OBJECTIVE_DIGEST)
        result[kind] = DurableProcess.register(owner, run_id, kind, adapter, binding)
    return result


def restore(owner, run_id, store, input_digests):
    result = {}
    for kind in KINDS:
        adapter, binding = make_adapter(store, kind, input_digests[kind], OBJECTIVE_DIGEST)
        result[kind] = DurableProcess.restore(owner, run_id, kind, adapter, binding)
    return result


def causal_projection(observation):
    result = []
    for event in observation['events']:
        kind, payload = event['kind'], event['payload']
        if kind == 'admit':
            result.append(dict(kind=kind, process_id=event['process_id'],
                operation_id=payload['operation_id'], action=payload['action'],
                revision=payload['frontier']['revision'],
                state_digest=payload['frontier']['state_digest'], cost=payload['cost']))
        elif kind == 'complete_state':
            result.append(dict(kind=kind, process_id=event['process_id'],
                operation_id=payload['operation_id'], outcome=payload['outcome'],
                revision=payload['frontier']['revision'], state_digest=payload['frontier']['state_digest']))
    return result


def request_check(args, store):
    raw = Path(args.request).read_bytes()
    if len(raw) > 65536 or sha(raw) != args.request_sha256:
        raise ValueError('bounded exact child request')
    request = json.loads(raw)
    keys = {'schema', 'owner_path', 'run_id', 'input_digests', 'model_generation',
            'objective_digest', 'resource_profile_digest', 'parent_pid', 'source_freeze_sha256'}
    if (set(request) != keys or request['schema'] != 'hepta.durable-real-resume-request.v1'
            or request['run_id'] != 'crash-resume' or set(request['input_digests']) != set(KINDS)
            or request['model_generation'] != store.generation
            or request['objective_digest'] != OBJECTIVE_DIGEST
            or request['source_freeze_sha256'] != args.freeze_sha256
            or request['parent_pid'] == os.getpid()):
        raise ValueError('fresh process and immutable child request')
    from durable_real_forward_v1.durable_bridge import resource_profile
    if request['resource_profile_digest'] != canonical_digest(resource_profile()):
        raise ValueError('durable resource profile differs')
    return request


def owner_final(owner, run_id):
    view = owner.inspect(run_id)
    if (view['run']['used_operations'] != 36 or any(view['run']['remaining'].values())
            or len(view['operations']) != 36 or len(view['processes']) != 3
            or any(p['status'] != 'stopped' or p['pending_operation'] is not None for p in view['processes'])):
        raise ValueError('complete 36-action owner accounting')
    return view


def write_payloads(path, payloads):
    from durable_real_forward_v1.durable_bridge import encode
    raw = encode(payloads)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as handle:
        handle.write(raw)
    return dict(bytes=len(raw), sha256=sha(raw))
