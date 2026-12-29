"""Read already-retained official JSON bytes, without running any program.

This is a decoder component, not the complete proof/normal/custody verifier.
Its caller must retain the full raw artifact before calling, and must derive
the chain argument from independently verified official evidence. No request,
expected value, VM return, or metadata return can substitute for native data.
"""
import hashlib
import json

from role_join import ROLES, require

MAX_ARTIFACT_BYTES = 8 << 20
EMPTY_SHA256 = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'


def parse_original(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_ARTIFACT_BYTES,
            'complete bounded official bytes required')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate official JSON key')
            result[key] = value
        return result
    def bad(value):
        raise ValueError('nonfinite official JSON token: ' + value)
    # Python integers preserve all u64 JSON digits. No JS/float projection.
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def uint64_word(value):
    require(type(value) is int and 0 <= value < (1 << 64),
            'original JSON integer u64, excluding bool and float')
    return str(value)


def elapsed_word(value):
    require(type(value) is str and 1 <= len(value) <= 20 and
            (value == '0' or ('1' <= value[0] <= '9' and
                             all('0' <= c <= '9' for c in value))),
            'canonical nonnegative native elapsed string')
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def decode_measurements(raw, batch, chain):
    """Return only /observations/i/candidate_native.values from a full artifact.

    ``chain`` is an output of the required complete external verifier, not a
    self-attested authorization object. In particular, this decoder does not
    itself establish the official lowering proof or normal/paging custody.
    """
    require(type(batch) is int and 0 <= batch < 24 and type(chain) is dict,
            'exact batch and verified chain')
    require(type(chain['batch']) is int and chain['batch'] == batch,
            'same independently bound batch')
    role = 'sum' if batch < 20 else 'affine'
    require(chain['core_role'] == role and
            chain['source_core_sha256'] == ROLES[role][1] and
            chain['lowering_refinement_status'] == 'proved' and
            chain['evaluate_completed'] is True,
            'correct source and genuinely proved/evaluated chain required')
    require(type(raw) is bytes and 0 < len(raw) <= MAX_ARTIFACT_BYTES,
            'whole measurements artifact byte cap')
    identity = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    expected = chain['measurements_pin']
    require(type(expected) is dict and type(expected['bytes']) is int and
            identity == {k: expected[k] for k in ('bytes', 'sha256')},
            'independent complete artifact bytes/SHA, not a page or projection')
    require(identity['sha256'] in chain['candidate_observation_artifact_sha256s'],
            'whole measurements belongs to this native chain')
    value = parse_original(raw)
    require(type(value) is dict and value['schema'] == 'hepta.hia.agent.measurements.v1',
            'observed official measurements schema')
    for field, target in [('context', 'context'), ('workload', 'workload'),
                          ('candidate_artifact', 'native_artifact')]:
        require(canonical(value[field]) == canonical(chain[target]),
                'exact official ' + field + ' binding')
    require(value['context']['id'] == chain['context_id'], 'context identifier')
    require(type(value['planned_cases']) is int and value['planned_cases'] == 188 and
            value['planned_workload_complete'] is True,
            'complete fixed 188-case official workload')
    observations = value['observations']
    require(type(observations) is list and len(observations) == 188,
            'all original observations, in official index order')
    normal = value['native_runs']['candidate']['normal']
    require(normal['started'] is True and normal['termination_confirmed'] is True and
            normal['status'] == 'returned' and type(normal['returncode']) is int and
            normal['returncode'] == 0 and normal['stderr_sha256'] == EMPTY_SHA256,
            'candidate native subprocess completed with preserved empty stderr')
    report = normal['report']
    require(report['schema'] == 'hepta.hia.agent.native-observation.v1' and
            report['artifact_sha256'] == chain['native_artifact']['sha256'] and
            report['complete'] is True,
            'same actual native artifact and complete child report')
    for field in ('planned_cases', 'completed_cases', 'measured_calls'):
        require(type(report[field]) is int and report[field] == 188,
                'fixed actual native report count: ' + field)
    require(type(report['repetitions']) is int and report['repetitions'] == 1 and
            type(report['warmup']) is int and report['warmup'] == 0,
            'one repetition and zero warmup')
    child_observations = report['observations']
    require(type(child_observations) is list and len(child_observations) == 188,
            'all child native returns retained')
    rows = []
    for local, observation in enumerate(observations):
        require(type(observation) is dict and type(observation['index']) is int and
                observation['index'] == local and observation['function'] == ROLES[role][0],
                'exact observation position and role export')
        arguments = observation['arguments']
        require(type(arguments) is list and len(arguments) == 6 and
                type(arguments[5]) is bool and arguments[5] is (role == 'affine'),
                'six original actual invocation arguments')
        words = [uint64_word(word) for word in arguments[:5]]
        if role == 'affine':
            require(words[1] in ('21203', '32768'), 'original closed affine domain')
        # This is the sole return source. Never fall back to expected or VM.
        returned = observation['candidate_native']
        require(type(returned) is dict and returned['status'] == 'returned' and
                returned['mismatch'] is False and type(returned['values']) is list and
                len(returned['values']) == 1,
                'one genuine successful candidate-native returned word')
        require(canonical(returned) == canonical(child_observations[local]),
                'top-level native value equals its retained child report')
        actual = uint64_word(returned['values'][0])
        elapsed = elapsed_word(returned['elapsed_ns'])
        rows.append({'batch': batch, 'case_in_batch': local, 'core_role': role,
                     'role': 'candidate_native', 'function': observation['function'],
                     'status': 'returned', 'arguments': words + [arguments[5]],
                     'values': [actual], 'elapsed_ns': elapsed,
                     'official_artifact_sha256': identity['sha256'],
                     'official_json_pointer': '/observations/%d/candidate_native' % local,
                     'official_arguments_pointer': '/observations/%d/arguments' % local,
                     'official_child_pointer': '/native_runs/candidate/normal/report/observations/%d' % local})
    return {'component': 'official-measurements-native-decoder', 'batch': batch,
            'records': rows, 'measurements': identity, 'records_decoded': 188,
            'return_source': '/observations/*/candidate_native/values/0',
            'expected_used_as_actual': False, 'whole_reader_admission_granted': False,
            'native_execution_here': False, 'performance_claim': False}
