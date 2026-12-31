"""Typed input evidence and genuine synthetic source preimages."""
from fractions import Fraction
import hashlib
import json
from .qb_limits import QualificationFailure


def canonical(value, budget):
    budget.charge('wire_serializations')
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'),
                     ensure_ascii=True, allow_nan=False).encode('ascii')
    budget.charge('wire_serialized_bytes', len(raw))
    if len(raw) > 2097152:
        raise QualificationFailure('QUALIFICATION_WIRE_BYTES')
    return raw


def digest(raw, budget):
    budget.charge('wire_hashes')
    budget.charge('wire_hashed_bytes', len(raw))
    return hashlib.sha256(raw).hexdigest()


def rational(n, d):
    return {'type': 'fraction', 'numerator': str(n), 'denominator': str(d)}


def typed(value, budget):
    budget.charge('fixture_nodes')
    if type(value) is Fraction:
        return rational(value.numerator, value.denominator)
    if type(value) is tuple:
        return {'type': 'tuple', 'items': [typed(v, budget) for v in value]}
    if type(value) is list:
        return {'type': 'list', 'items': [typed(v, budget) for v in value]}
    if type(value) is dict:
        return {'type': 'dict', 'items': [[k, typed(v, budget)] for k, v in sorted(value.items())]}
    if type(value) is float:
        return {'type': 'float', 'hex': value.hex()}
    if type(value) is bool:
        return {'type': 'bool', 'value': value}
    if value is None:
        return {'type': 'none'}
    if type(value) is int:
        return {'type': 'int', 'value': str(value)}
    if type(value) is str:
        return {'type': 'str', 'value': value}
    raise QualificationFailure('UNSUPPORTED_FIXTURE_TYPE')


def construct(spec, budget):
    budget.charge('fixture_nodes')
    if type(spec) is dict and set(spec) == {'type', 'numerator', 'denominator'}:
        if spec['type'] != 'fraction':
            raise QualificationFailure('FIXTURE_FRACTION_TAG')
        budget.charge('fixture_fraction_constructions')
        return Fraction(int(spec['numerator']), int(spec['denominator']))
    if type(spec) is dict and set(spec) == {'type', 'hex'}:
        if spec['type'] != 'float':
            raise QualificationFailure('FIXTURE_FLOAT_TAG')
        budget.charge('fixture_float_constructions')
        return float.fromhex(spec['hex'])
    if type(spec) is tuple:
        return tuple(construct(v, budget) for v in spec)
    if type(spec) is list:
        return [construct(v, budget) for v in spec]
    if type(spec) is dict:
        return {k: construct(v, budget) for k, v in spec.items()}
    if spec is None or type(spec) in (str, int, bool):
        return spec
    raise QualificationFailure('UNSUPPORTED_FIXTURE_SPEC')


def source(value, budget):
    raw = canonical(value, budget)
    return {'canonical_ascii': raw.decode('ascii'), 'bytes': len(raw),
            'sha256': digest(raw, budget)}


def bind_sources(request, declaration, plan_sha, budget):
    math = {k: typed(request[k], budget) for k in (
        'hidden_states', 'actions', 'outcomes', 'prior', 'kernel')}
    records = {
        'prior': source({'schema': 'synthetic.prior.v1',
            'hidden_states': math['hidden_states'], 'prior': math['prior']}, budget),
        'kernel': source({'schema': 'synthetic.joint-kernel.v1',
            **{k: math[k] for k in ('hidden_states', 'actions', 'outcomes', 'kernel')}}, budget),
        'task': source({'schema': 'synthetic.case-task.v1', 'declaration': declaration,
                        'case_plan_sha256': plan_sha, 'natural_data': False}, budget),
        'history': source({'schema': 'synthetic.visible-history.v1',
            'case_id': declaration['id'], 'visible_state': 's0', 'step': 0,
            'real_episode': False}, budget),
    }
    records['model'] = source({'schema': 'synthetic.kernel-generation.v1',
        'kernel_sha256': records['kernel']['sha256'], 'learned_model': False}, budget)
    records['action'] = source({'schema': 'synthetic.action-source.v1',
        'case_id': declaration['id'], 'actions': math['actions'],
        'selected_action': typed(request['selected_action'], budget),
        'history_sha256': records['history']['sha256']}, budget)
    records['observation'] = source({'schema': 'synthetic.observation-source.v1',
        'case_id': declaration['id'], 'outcomes': math['outcomes'],
        'observed_outcome': typed(request['observed_outcome'], budget),
        'real_observation': False}, budget)
    request['context'] = dict(task_sha256=records['task']['sha256'],
        model_generation_sha256=records['model']['sha256'],
        history_sha256=records['history']['sha256'], visible_state='s0', step=0)
    request['origins'] = dict(prior_sha256=records['prior']['sha256'],
        kernel_sha256=records['kernel']['sha256'], action_sha256=records['action']['sha256'],
        observation_sha256=None if request['observed_outcome'] is None
        else records['observation']['sha256'])
    return records


def mathematical_record(request):
    def pair(v):
        return [str(v.numerator), str(v.denominator)]
    return dict(schema=request['schema'], hidden_states=request['hidden_states'],
        actions=request['actions'], outcomes=request['outcomes'],
        prior=[pair(v) for v in request['prior']],
        kernel=[[[[pair(v) for v in column] for column in row]
                 for row in action_rows] for action_rows in request['kernel']],
        selected_action=request['selected_action'], observed_outcome=request['observed_outcome'],
        context=request['context'].copy(), origins=request['origins'].copy())
