"""Exact integer export of the synthetic global-reset ReLU controller.

Each node has its own positive scale. This is an exact rational change of
coordinates, not Q32 rounding. The declared finite input lattice admits an
independent full-grid check against direct two-event utility enumeration.
"""
from fractions import Fraction as F
from hashlib import sha256
from math import lcm
from pathlib import Path
import json

from global_reset import counterexample, compile_threshold, prefix_update, ReluDAG


def integerize(net, outputs, input_scale=15, input_abs_bound=135):
    scales, bounds, nodes = [], [], []
    for node in net.nodes:
        op = node[0]
        if op == 'input':
            scale, bound = input_scale, input_abs_bound
            out = dict(op=op, input=node[1])
        elif op == 'constant':
            scale, bound = node[1].denominator, abs(node[1].numerator)
            out = dict(op=op, value=node[1].numerator)
        elif op == 'relu':
            scale, bound = scales[node[1]], bounds[node[1]]
            out = dict(op=op, source=node[1])
        elif op == 'affine':
            scale = lcm(node[1].denominator,
                        *[(weight / scales[index]).denominator
                          for index, weight in node[2]])
            bias = scale * node[1]
            assert bias.denominator == 1
            terms = []
            for index, weight in node[2]:
                coefficient = F(scale) * weight / scales[index]
                assert coefficient.denominator == 1
                terms.append([index, coefficient.numerator])
            bound = abs(bias.numerator) + sum(abs(w) * bounds[i] for i, w in terms)
            out = dict(op=op, bias=bias.numerator, terms=terms)
        else:
            raise ValueError(op)
        assert scale > 0 and bound < 2 ** 63
        scales.append(scale)
        bounds.append(bound)
        out.update(scale=scale, absolute_bound=bound)
        nodes.append(out)
    return dict(input_scale=input_scale, input_abs_bound=input_abs_bound,
                input_order=['alpha', 'beta'], input_constraint='alpha_int <= beta_int',
                nodes=nodes, outputs=outputs,
                maximum_scale=max(scales), maximum_absolute_bound=max(bounds),
                maximum_integer_coefficient=max(abs(w) for n in nodes
                    if n['op'] == 'affine' for _, w in n['terms']),
                arithmetic='Exact signed i64 on the declared lattice; no division or rounding in forward execution.')


def execute(network, alpha_int, beta_int):
    bound = network['input_abs_bound']
    assert -bound <= alpha_int <= beta_int <= bound
    values = []
    for n in network['nodes']:
        op = n['op']
        if op == 'input':
            value = (alpha_int, beta_int)[n['input']]
        elif op == 'constant':
            value = n['value']
        elif op == 'relu':
            value = max(0, values[n['source']])
        elif op == 'affine':
            value = n['bias'] + sum(w * values[i] for i, w in n['terms'])
        else:
            raise ValueError(op)
        assert abs(value) <= n['absolute_bound']
        values.append(value)
    return values


def direct_oracle_tables(leading_waits=0):
    """Explicit original nested utility; no threshold transition or DAG used."""
    actions = (0, 1, -1)
    first_gross = (-2, 0, 4)
    last_gross = (F(399, 100), F(-3, 10))
    cost, gamma, K = F(1, 100), F(15, 16), F(4)
    clamp = lambda x: min(K, max(-K, x))
    table = []
    last_table = []
    for action in actions:
        rewards = [F(0) if action == 0 else action * g - cost for g in last_gross]
        last_table.append(rewards)
        first = []
        for g0 in first_gross:
            r0 = F(0) if action == 0 else action * g0
            second = []
            for next_action in actions:
                row = []
                for g1 in last_gross:
                    r1 = F(0) if next_action == 0 else next_action * g1 - cost
                    row.append(gamma ** leading_waits * clamp(r0 + gamma * clamp(r1)))
                second.append(row)
            first.append(second)
        table.append(first)
    utility_scale = lcm(15, *(x.denominator for first in table for second in first
                              for row in second for x in row))
    last_scale = lcm(15, *(x.denominator for row in last_table for x in row))
    integers = [[[[int(x * utility_scale) for x in row] for row in second]
                 for second in first] for first in table]
    last_integers = [[int(x * last_scale) for x in row] for row in last_table]
    assert all(F(integers[a][i][b][j], utility_scale) == table[a][i][b][j]
               for a in range(3) for i in range(3) for b in range(3) for j in range(2))
    return dict(actions=list(actions), utility_scale=utility_scale,
                leading_waits=leading_waits,
                terminal_nested_utility=integers,
                first_probability_denominator=3, last_probability_numerators=[2, 23],
                last_probability_denominator=25,
                root_score_scale=utility_scale * 3 * 25,
                second_instant_scale=last_scale, second_instant=last_integers,
                second_score_scale=last_scale * 25)


def oracle_scores(table, alpha_int, beta_int):
    # alpha and beta are exact multiples of 1/15.
    scale = table['utility_scale']
    low, high = alpha_int * (scale // 15), beta_int * (scale // 15)
    clamp = lambda x: min(high, max(low, x))
    root = []
    for first_action in table['terminal_nested_utility']:
        root.append(sum(max(2 * clamp(row[0]) + 23 * clamp(row[1])
                            for row in observed_first)
                        for observed_first in first_action))
    scale = table['second_instant_scale']
    low, high = alpha_int * (scale // 15), beta_int * (scale // 15)
    second = [2 * clamp(row[0]) + 23 * clamp(row[1]) for row in table['second_instant']]
    return root, second


def simplified_eight_network():
    """Only for the declared fixture: three leading/trailing forced-zero ticks."""
    law = counterexample()
    old, old_outputs, _ = compile_threshold(law)
    net, factor = ReluDAG(), law.gamma ** 3
    translated = {old.alpha: net.affine(0, [(1 / factor, net.alpha)]),
                  old.beta: net.affine(0, [(1 / factor, net.beta)])}
    for index, node in enumerate(old.nodes):
        if node[0] == 'input':
            continue
        if node[0] == 'constant':
            current = net.constant(node[1])
        elif node[0] == 'relu':
            current = net.node(('relu', translated[node[1]]))
        else:
            current = net.affine(node[1], [(weight, translated[source])
                                         for source, weight in node[2]])
        translated[index] = current
    value = net.affine(0, [(factor, translated[old_outputs['value']])])
    # At t=0 the fixture has no input and only permits wait; future decisions
    # are already optimized inside this value. The first action occurs at t=3.
    return net, dict(value=value, scores=[(0, value)])


def main():
    law = counterexample()
    root, outputs, _ = compile_threshold(law)
    second, second_outputs, _ = compile_threshold(law, start_t=1, rights=1)
    networks = [integerize(root, outputs), integerize(second, second_outputs)]
    table = direct_oracle_tables()
    eight, eight_outputs = simplified_eight_network()
    eight_integer, eight_table = integerize(eight, eight_outputs), direct_oracle_tables(3)
    original_eight, original_eight_outputs, _ = compile_threshold(counterexample(True), cell=4, rights=2)
    continuous_spots = 0
    for a in (-9, -4, -2, 0, 2, 4, 9):
        for b in (-9, -4, -2, 0, 2, 4, 9):
            if a <= b:
                x, y = original_eight.evaluate(F(a), F(b)), eight.evaluate(F(a), F(b))
                assert x[original_eight_outputs['value']] == y[eight_outputs['value']]
                continuous_spots += 1
    digest = sha256()
    eight_digest = sha256()
    cases, checked = [], 0
    for alpha in range(-135, 136):
        for beta in range(alpha, 136):
            expectations = oracle_scores(table, alpha, beta)
            for network, expected, denominator in zip(networks, expectations,
                    (table['root_score_scale'], table['second_score_scale'])):
                values = execute(network, alpha, beta)
                for (_, index), exact in zip(network['outputs']['scores'], expected):
                    assert values[index] * denominator == exact * network['nodes'][index]['scale']
                index = network['outputs']['value']
                assert values[index] * denominator == max(expected) * network['nodes'][index]['scale']
            row = [alpha, beta] + expectations[0] + expectations[1]
            digest.update((','.join(map(str, row)) + '\n').encode())
            expected_eight = max(oracle_scores(eight_table, alpha, beta)[0])
            vals = execute(eight_integer, alpha, beta)
            index = eight_outputs['value']
            assert vals[index] * eight_table['root_score_scale'] == expected_eight * eight_integer['nodes'][index]['scale']
            eight_digest.update(f'{alpha},{beta},{expected_eight}\n'.encode())
            checked += 1
    initial = (F(0), F(1), -law.K, law.K)
    for instant in (F(-2), F(0), F(4)):
        a, b, low, high = prefix_update(initial, instant, law.K, law.gamma)
        alpha, beta = (low - a) / b, (high - a) / b
        assert (15 * alpha).denominator == (15 * beta).denominator == 1
        pair = [int(15 * alpha), int(15 * beta)]
        values = execute(networks[1], *pair)
        scores = [(action, F(values[index], networks[1]['nodes'][index]['scale']))
                  for action, index in second_outputs['scores']]
        chosen = max(scores, key=lambda x: x[1])[0]
        cases.append(dict(settled_instant=str(instant), alpha_beta_integer=pair,
                          scores=[[action, str(q)] for action, q in scores],
                          global_root_scores=[[action, str(a + b * q)] for action, q in scores],
                          expected_action=chosen))
    assert [c['expected_action'] for c in cases] == [-1, 1, 0]
    out = dict(schema='hepta.wsp.global-reset-integer-network.v1', synthetic=True,
               scope='Exact synthetic finite lattice; no real cross-reset law or new trading policy.',
               networks=dict(global_root=networks[0], after_reset=networks[1],
                             four_slot_two_right_simplified=eight_integer),
               independent_terminal_oracle=table,
               eight_slot_oracle=eight_table,
               full_lattice=dict(input_integer_min=-135, input_integer_max=135,
                    pair_order='alpha ascending; beta from alpha through 135',
                    pairs_checked=checked, heads_checked=2,
                    oracle_sha256=digest.hexdigest(),
                    digest_encoding='UTF-8 comma-separated signed decimal integers: alpha,beta,root_wait,root_Call,root_Put,second_wait,second_Call,second_Put followed by LF; score denominators are declared in oracle table.'),
               eight_slot_verification=dict(pairs_checked=checked,
                    exact_oracle_sha256=eight_digest.hexdigest(),
                    digest_encoding='UTF-8 alpha,beta,optimal_value_integer followed by LF; denominator is eight_slot_oracle.root_score_scale.',
                    simplification='J8(alpha,beta) = gamma^3 J2(alpha/gamma^3,beta/gamma^3); valid for this forced-zero tick fixture only.',
                    simplified_nodes=len(eight.nodes), original_nodes=len(original_eight.nodes),
                    original_vs_simplified_rational_pairs=continuous_spots,
                    unoptimized_naive_integer_bound='exceeds i64; original 1511-node circuit is not certified by this integer export'),
               carried_prefix_cases=cases,
               limits='Node scales and i64 bounds apply only to these exported networks and |input_int|<=135. Longer horizons need new scale and overflow proofs. Inputs outside the lattice need an explicit approximation contract.',
               source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
               bellman_source_sha256=sha256(Path(__file__).with_name('global_reset.py').read_bytes()).hexdigest())
    Path(__file__).with_name('global_reset_native.json').write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(dict(full_lattice=out['full_lattice'], carried_prefix_cases=cases,
                         networks={name: {k: v for k, v in n.items() if k not in ['nodes', 'outputs']}
                                   for name, n in out['networks'].items()}), indent=2))


if __name__ == '__main__':
    main()
