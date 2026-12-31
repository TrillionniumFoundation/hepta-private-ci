"""Fixed cases from the unchanged manual plan. No fixtures are built at import."""
from .qb_wire import rational, construct, bind_sources, typed, canonical, digest
from .qb_limits import CASE_IDS, QualificationFailure

SCHEMA = 'hepta.exact-finite-belief.request.v1'


def base_spec(name):
    n, a, y = {'P01': (1, 1, 1), 'P02': (2, 1, 1),
        'P03': (2, 1, 2), 'P04': (1, 1, 2), 'P05': (1, 1, 2),
        'P06': (2, 1, 2), 'P07': (2, 1, 2), 'P08': (8, 8, 16)}[name]
    hidden = tuple('x%d' % i for i in range(n))
    actions = tuple('a%d' % i for i in range(a))
    outcomes = tuple(('s1', 'y%d' % i) for i in range(y))
    if name in ('P03', 'P07'):
        outcomes = (('s1', 'joint0000'), ('s1', 'joint1111'))
    prior = tuple(rational(1, n) for _ in range(n))
    if name == 'P02':
        prior = (rational(1, 3), rational(2, 3))
    if name == 'P06':
        prior = (rational(1, 9223372036854775808),
                 rational(9223372036854775807, 9223372036854775808))
    def coefficient(x, xp, obs):
        if name == 'P08':
            return rational(1, 128)
        if name == 'P02':
            return rational(int(xp != x), 1)
        if name in ('P03', 'P07'):
            return rational((3 if obs == x else 1) if xp == x else 0, 4)
        if name == 'P06':
            return rational(int(xp == x and obs == x), 1)
        return rational(int(xp == x and obs == 0), 1)
    kernel = tuple(tuple(tuple(tuple(coefficient(x, xp, obs) for obs in range(y))
        for xp in range(n)) for x in range(n)) for _ in range(a))
    observed = None if name == 'P04' else outcomes[-1]
    if name == 'P06':
        observed = outcomes[0]
    return dict(schema=SCHEMA, hidden_states=hidden, actions=actions, outcomes=outcomes,
        prior=prior, kernel=kernel, selected_action=actions[-1], observed_outcome=observed)


def replace_coefficient(spec, value=None, shorten=False):
    rows = [[list(column) for column in row] for row in spec['kernel'][0]]
    if shorten:
        rows[0][0] = rows[0][0][:-1]
    else:
        rows[0][0][0] = value
    spec['kernel'] = (tuple(tuple(tuple(c) for c in row) for row in rows),)


def mutate_math(spec, case_id):
    if case_id == 'R01':
        spec['unexpected'] = 'frozen-negative-field'
    elif case_id == 'R02':
        spec['selected_action'] = 'unknown_action'
    elif case_id == 'R03':
        spec['observed_outcome'] = ('s1', 'unknown_observation')
    elif case_id == 'R04':
        spec['prior'] = ({'type': 'float', 'hex': '0x1.0000000000000p-1'}, spec['prior'][1])
    elif case_id == 'R05':
        replace_coefficient(spec, True)
    elif case_id == 'R06':
        spec['prior'] = (rational(-1, 2), spec['prior'][1])
    elif case_id == 'R07':
        spec['prior'] = (rational(1, 4), rational(1, 2))
    elif case_id == 'R08':
        replace_coefficient(spec, rational(1, 2))
    elif case_id == 'R09':
        replace_coefficient(spec, shorten=True)
    elif case_id == 'R10':
        spec['hidden_states'] = tuple('x%d' % i for i in range(9))
    elif case_id == 'R11':
        spec['outcomes'] = tuple(('s1', 'y%d' % i) for i in range(17))
    elif case_id == 'R12':
        spec['actions'] = tuple('a%d' % i for i in range(9))
    elif case_id == 'R13':
        spec['outcomes'] = (spec['outcomes'][0], spec['outcomes'][0])
    elif case_id == 'R14':
        spec['prior'] = (rational(1, 18446744073709551616), spec['prior'][1])
    elif case_id == 'R18':
        spec['prior'] = list(spec['prior'])


def mutate_metadata(request, records, case_id):
    if case_id == 'R15':
        request['origins']['kernel_sha256'] = None
    elif case_id == 'R16':
        request['origins']['observation_sha256'] = records['observation']['sha256']
    elif case_id == 'R17':
        request['context']['step'] = True
    elif case_id == 'R19':
        request['origins']['prior_sha256'] = 'A' + records['prior']['sha256'][1:]
    elif case_id == 'R20':
        request['origins']['observation_sha256'] = None


def prepare(plan, plan_sha, evidence, budget):
    declarations = plan['positive_or_contract_result_cases'] + plan['rejections']
    budget.require(tuple(row['id'] for row in declarations) == CASE_IDS, 'FIXED_CASE_IDS')
    cases = []
    for declaration in declarations:
        budget.charge('fixture_cases')
        case_id = declaration['id']
        base = case_id if case_id.startswith('P') else ('P04' if case_id == 'R16' else 'P03')
        spec = base_spec(base)
        mutate_math(spec, case_id)
        request = construct(spec, budget)
        records = bind_sources(request, declaration, plan_sha, budget)
        mutate_metadata(request, records, case_id)
        envelope = {'schema': 'hepta.finite-belief.qualification-input.v1',
            'case_id': case_id, 'declaration': declaration, 'manual_plan_sha256': plan_sha,
            'synthetic_source_records': records, 'request_typed': typed(request, budget),
            'source_authentication_claimed': False}
        raw = canonical(envelope, budget)
        row = evidence.put('cases/' + case_id + '/INPUT.json', raw)
        cases.append({'id': case_id, 'declaration': declaration,
            'request': request, 'sources': records, 'input': row})
    seal = evidence.json('INPUT_SEAL.json', {
        'schema': 'hepta.finite-belief.input-seal.v1',
        'stage': 'BEFORE_FIRST_UPDATE', 'update_calls': 0,
        'manual_plan_sha256': plan_sha, 'cases': [c['input'] for c in cases]})
    return cases, seal


def mutate_external_after_call(case, evidence, budget):
    if case['id'] != 'P07':
        raise QualificationFailure('MUTATION_ONLY_P07')
    preimage = canonical({'schema': 'synthetic.post-call-mutation.v1',
        'case_id': 'P07', 'replacement': 'empty prior and kernel; step nineteen'}, budget)
    replacement_sha = digest(preimage, budget)
    request = case['request']
    request['prior'] = ()
    request['kernel'] = ()
    request['context']['step'] = 19
    request['origins']['prior_sha256'] = replacement_sha
    return evidence.json('cases/P07/EXTERNAL_MUTATION.json', {
        'update_calls_added': 0, 'original_input': case['input'],
        'mutation_preimage_ascii': preimage.decode('ascii'),
        'mutation_source_sha256': replacement_sha,
        'request_typed_after': typed(request, budget)})
