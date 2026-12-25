import argparse
import ast
import copy
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import resource
import time

import numpy as np


PINS = {
    'joint_task.py': dict(bytes=12845, sha256='51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5'),
    'joint_protocol.json': dict(bytes=12063, sha256='1c6ffc51d8d9df8f57bb350dd9d80a264b889a14882da553c63e60c547a18606'),
    'run_kaggle_holdout.py': dict(bytes=17734, sha256='841aad7bf946dd5485760b1883df2ffb6d3a081e56dff9958584f4e23166c484')}


def identity(payload):
    return dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())


def abstract_key(state, reads, repairs, failures):
    pending = state['pending']
    return (state['tick'], state['budget'], state['broken'],
            None if pending is None else (pending['source_tick'], pending['due_tick']),
            reads, repairs, failures, state['charges'].hex(), state['elapsed'].hex())


def source_functions(raw):
    names = {'validate_public', 'initial', 'legal', 'due_request', 'successor'}
    original = ast.parse(raw.decode())
    selected = [node for node in original.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert len(selected) == len(names)
    namespace = dict(np=np, Path=Path, copy=copy, SCHEMA='joint-current-at-due-fixed-deadline-v1')
    exec(compile(ast.Module(body=selected, type_ignores=[]), 'pinned_joint_task_functions', 'exec'), namespace)
    return namespace, identity(ast.dump(ast.Module(body=selected, type_ignores=[]), include_attributes=False).encode())


def control_fixture(functions, domain, delays, rounding_allowance):
    public = dict(schema=functions['SCHEMA'], id='abstract-fee-bound', deadline=6, initial_budget=3,
        target_tick=6, duration=[max(domain['durations'])] * 6, drive=[0] * 6,
        reliability=[min(domain['reliabilities'])] * 6, read_price=[max(domain['prices'])] * 6,
        read_delay=list(delays), prior_distance=0.125, latency_price=domain['latency_price'],
        repair_price=domain['repair_price'], failure_probability=domain['failure_probability'],
        packets=['synthetic_' + str(index) + '.json' for index in range(6)], packet_sha256=['0' * 64] * 6)
    initial = functions['initial'](public)
    queue = [(initial, 0, 0, 0)]
    seen = {abstract_key(initial, 0, 0, 0)}
    transitions = 0
    exact_maximum = Fraction()
    largest_float_error = Fraction()
    maximum_repairs = 0
    for state, reads, repairs, failures in queue:
        assert 0 <= repairs <= failures <= reads <= 3
        assert failures - repairs == int(state['broken'])
        assert state['budget'] == 3 - reads and not state['terminal']
        assert not state['broken'] or state['pending'] is None
        exact = (reads * Fraction(max(domain['prices'])) + repairs * Fraction(domain['repair_price'])
                 + state['tick'] * Fraction(domain['latency_price']) * Fraction(max(domain['durations'])))
        error = abs(Fraction(state['charges']) - exact)
        assert error <= rounding_allowance
        exact_maximum = max(exact_maximum, exact)
        largest_float_error = max(largest_float_error, error)
        maximum_repairs = max(maximum_repairs, repairs)
        legal = functions['legal'](public, state)
        assert legal[0] and legal[4] and legal[5]
        for action in (1, 2, 3):
            if not legal[action]:
                continue
            due = functions['due_request'](public, state, action)
            completions = [None] if due is None else [
                dict(observation_tick=due, observation=0),
                dict(observation_tick=due, observation=1),
                dict(observation_tick=due, failure=True)]
            for completion in completions:
                successor = functions['successor'](public, state, action, completion)
                following = (successor, reads + (action == 2), repairs + (action == 3),
                             failures + int(completion is not None and completion.get('failure', False)))
                key = abstract_key(*following)
                transitions += 1
                if key not in seen:
                    seen.add(key)
                    queue.append(following)
    return dict(control_states=len(seen), transitions=transitions,
                maximum_repairs=maximum_repairs, maximum_exact_charge=str(exact_maximum),
                maximum_actual_charge_error=str(largest_float_error))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    started_cpu, started_wall = time.process_time(), time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    raw = {name: (options.source_root / name).read_bytes() for name in PINS}
    assert {name: identity(value) for name, value in raw.items()} == PINS
    functions, ast_identity = source_functions(raw['joint_task.py'])
    protocol = json.loads(raw['joint_protocol.json'])
    generator_tree = ast.parse(raw['run_kaggle_holdout.py'].decode())
    generator = next(node for node in generator_tree.body if isinstance(node, ast.FunctionDef) and node.name == 'generate_schedules')
    choices = [node for node in ast.walk(generator) if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute) and node.func.attr == 'choice']
    assert len(choices) == 6
    vector_choices = [node for node in choices if len(node.args) == 2]
    assert len(vector_choices) == 5 and all(ast.literal_eval(node.args[1]) == 6 for node in vector_choices)
    categorical_fields = sorted(node.args[0].slice.value for node in vector_choices)
    assert categorical_fields == ['delays', 'drives', 'durations', 'prices', 'reliabilities']
    scalar_choice = next(node for node in choices if len(node.args) == 1)
    assert scalar_choice.args[0].slice.value == 'prior_distances'
    rounding_allowance = Fraction(1, 1 << 40)
    assert 24 * Fraction(1, 1 << 52) < rounding_allowance
    freeze = dict(schema='hepta.wsp.source-fee-bound-freeze.v1', source_files=PINS,
        function_ast=ast_identity, executable=identity(Path(__file__).read_bytes()),
        proof_document=identity((Path(__file__).parent / 'DERIVATION.zh.md').read_bytes()),
        planned_domains=2, delay_schedules_per_domain=64, no_scientific_world_sampling=True)
    (options.output / 'SOURCE_FREEZE.json').write_text(json.dumps(freeze, sort_keys=True, indent=2) + '\n')
    domains = {}
    for label, field in (('iid', 'train_domain'), ('ood', 'ood_domain')):
        domain = protocol[field]
        choices_per_tick = math.prod(len(set(domain[name])) for name in categorical_fields)
        cardinality = len(set(protocol['prior_distances'])) * choices_per_tick ** 6
        maximum_read_fee = Fraction(max(domain['prices']))
        repair_fee = Fraction(domain['repair_price'])
        maximum_duration = Fraction(max(domain['durations']))
        latency_fee = Fraction(domain['latency_price'])
        exact_fee_bound = 3 * maximum_read_fee + 3 * repair_fee + 6 * latency_fee * maximum_duration
        assert 0 <= exact_fee_bound + rounding_allowance < 2
        records = [control_fixture(functions, domain, delays, rounding_allowance)
                   for delays in itertools.product((1, 2), repeat=6)]
        assert max(Fraction(record['maximum_exact_charge']) for record in records) == exact_fee_bound
        assert max(record['maximum_repairs'] for record in records) == 3
        upper_loss = 1 + exact_fee_bound + rounding_allowance
        domains[label] = dict(categorical_schedule_product=cardinality,
            categorical_semantics='Product under independent category selections; PCG seed reachability or uniformity over all products is not established here',
            delay_control_fixtures=len(records), abstract_states=sum(record['control_states'] for record in records),
            legal_completion_edges=sum(record['transitions'] for record in records),
            maximum_reads=3, maximum_repairs=3, maximum_continuation_actions=6,
            exact_fee_bound_before_rounding=str(exact_fee_bound),
            rounding_allowance=str(rounding_allowance), loss_lower='-1', loss_upper=str(upper_loss),
            paired_mean_width=str(2 * (upper_loss + 1)),
            maximum_actual_float_charge_error=str(max(Fraction(record['maximum_actual_charge_error']) for record in records)),
            maximum_fee_attained_by_legal_path=True)
    result = dict(schema='hepta.wsp.source-fee-bound-result.v1', completed=True,
        domains=domains, source_files=PINS, source_freeze=identity((options.output / 'SOURCE_FREEZE.json').read_bytes()),
        total_abstract_control_fixtures=128, original_task_definitions_executed_unchanged=True,
        history_symbols_merged_only_for_control_equivalent_states=True, actual_charge_words_part_of_key=True,
        invariant='repairs <= failed completions <= reads <=3; failures-repairs equals broken; budget=3-reads',
        scope='Finite abstract controls support the source induction and exact fee bound. No Actor, belief/transition law, policy PMF or market-data experiment is executed.',
        new_scientific_worlds=0, Actor_calls=0, policy_PMFS=0, rng_calls=0, parameter_changes=0,
        CPU_seconds=time.process_time() - started_cpu, wall_seconds=time.monotonic() - started_wall)
    (options.output / 'RESULT.public.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
