"""Unexecuted fresh-world pipeline; called only after root and source gates."""
from fractions import Fraction as F
import os
import time
import actual_policy
import domain
import empirical
import policy_flow
import sampling
from domain import LABELS, LAWS, PAIRS, WORLDS, need, pin, wire

WORK_LIMITS = {'original_single_proposal_attempts': WORLDS,
    'PCG64_constructor_attempts': WORLDS, 'original_rng_choice_calls': 6*WORLDS,
    'unique_physical_states': 5461*WORLDS, 'unique_augmented_states': 32768*WORLDS,
    'policy_callback_attempts': 2*5461*WORLDS, 'positive_decision_visits': 4*32768*WORLDS,
    'positive_flow_edge_visits': 12*32768*WORLDS, 'conditional_PMF_attempts': 4*WORLDS,
    'complete_conditional_PMFs': 4*WORLDS,
    'e6_full_Actor_predict_attempts': 5461*WORLDS,
    'candidate_full_Actor_predict_attempts': 5461*WORLDS}


def work_budget(counts):
    need(all(type(counts[k]) is int and 0 <= counts[k] <= maximum
             for k, maximum in WORK_LIMITS.items()), 'FROZEN_DERIVED_WORK_LIMIT')


def marginal_record(record):
    """Project only after exact joint-marginal/calls checks on every row."""
    need(type(record) is dict and record['split'] in ('iid', 'ood')
         and type(record['index']) is int and set(record['laws']) == set(LAWS),
         'COMPLETE_ACTUAL_WORLD_RECORD')
    result = {'split': record['split'], 'index': record['index'], 'name': record['name'], 'laws': {}}
    for law in LAWS:
        need(set(record['laws'][law]) == set(LABELS), 'ACTUAL_TWO_ARM_RECORD')
        result['laws'][law] = {}
        for label in LABELS:
            value = record['laws'][law][label]
            domain.parsed_distribution(value)
            result['laws'][law][label] = {k: value[k] for k in
                ('payoff', 'mean', 'calls', 'fees', 'completion')}
    return result


def acquire_entropy(out, candidate_identity, approval_identity, counts):
    """One new tape after a durable intent. Existing output forbids retry."""
    need(type(candidate_identity) is dict and candidate_identity.get('bytes') == 32
         and type(approval_identity) is dict and type(approval_identity.get('sha256')) is str,
         'BOUND_CANDIDATE_AND_APPROVAL_BEFORE_ENTROPY')
    need(counts['entropy_acquisition_attempts'] == 0, 'ONE_ENTROPY_ACQUISITION')
    out.put_json('ENTROPY_INTENT.private.json', {'schema': 'hepta.e6.fresh.entropy-intent.v1',
        'candidate': candidate_identity, 'root_approval': approval_identity,
        'bytes': sampling.TAPE_BYTES, 'pairs': PAIRS, 'source': 'os.urandom',
        'prepared_seed': None, 'automatic_retry': False})
    counts['entropy_acquisition_attempts'] += 1
    tape = os.urandom(sampling.TAPE_BYTES)
    counts['entropy_acquisition_returns'] += 1
    need(type(tape) is bytes and len(tape) == sampling.TAPE_BYTES, 'COMPLETE_NEW_ENTROPY_TAPE')
    identity = out.put('ENTROPY.private.bin', tape)
    out.put_json('ENTROPY_RETAINED.private.json', {'identity': identity,
        'candidate': candidate_identity, 'root_approval': approval_identity,
        'randomness_is_external_assumption': True, 'no_rejection_or_resampling': True})
    return tape, identity


def run_worlds(np, interfaces, parent, candidate, independent, original_legal,
               original_action, candidate_identity, approval_identity, fenv, controls,
               statistic_class, statistic_root, out, counts, clocks):
    work_budget(counts)
    phase_cpu, phase_wall = time.process_time(), time.monotonic()
    stats = statistic_class(statistic_root, expected_pairs=PAIRS,
        evidence_scope='prospective-fixed-pairs-external-provenance-required',
        candidate_eta='1', candidate_bindings={'candidate': candidate_identity})
    counts['statistics_source_alphabet_initializations'] += 1
    pools = empirical.EmpiricalMixtures(stats.upper, counts)
    out.put_json('STATISTICAL_BINDING.json', stats.binding)
    clocks['pre_entropy_statistics_setup'] = {'CPU_seconds': time.process_time()-phase_cpu,
                                            'wall_seconds': time.monotonic()-phase_wall}
    tape, entropy_identity = acquire_entropy(out, candidate_identity, approval_identity, counts)
    proposals = []
    def save_proposal(row):
        out.put_json('proposals/'+row['split']+'/'+str(row['index']).zfill(4)+'.json', row)
        proposals.append(row)
    generation_cpu, generation_wall = time.process_time(), time.monotonic()
    sampled, sampling_receipt = sampling.proposals_from_tape(np, interfaces, tape, save_proposal, counts)
    need(sampled == proposals and len(sampled) == WORLDS, 'ALL_SAVED_FRESH_PROPOSALS')
    work_budget(counts)
    clocks['new_world_proposal_generation'] = {'CPU_seconds': time.process_time()-generation_cpu,
                                             'wall_seconds': time.monotonic()-generation_wall}
    out.put_json('SAMPLING.private.json', {**sampling_receipt, 'tape': entropy_identity,
        'proposal_identity': interfaces.proposal_identity})
    policy = actual_policy.ActualPolicy({'e6': parent, 'candidate': candidate}, original_legal,
        original_action, candidate_identity, fenv, controls, counts, out.progress, work_budget)
    for pair_id in range(PAIRS):
        pair_records = {}
        for position, split in enumerate(('iid', 'ood')):
            row = sampled[2*pair_id+position]
            need(row['index'] == row['pair_id'] == pair_id and row['split'] == split,
                 'PREDECLARED_PAIRED_WORLD_ORDER')
            out.progress({'phase': 'WORLD_INTENT', 'pair_id': pair_id, 'split': split,
                          'public': pin(wire(row['public'])), 'counts': dict(counts)})
            original_public_bytes = wire(row['public'])
            start_cpu, start_wall = time.process_time(), time.monotonic()
            world = policy_flow.ReachableOriginalPolicy(row['public'], interfaces, parent,
                independent, policy, counts, work_budget)
            values = {law: {label: world.evaluate(law, label) for label in LABELS} for law in LAWS}
            need(wire(row['public']) == original_public_bytes, 'GENERATED_PUBLIC_UNCHANGED_THROUGH_ORACLES')
            record = {'schema': 'hepta.e6.fresh-holdout.world-pmfs.v1',
                'name': row['public']['id'], 'split': split, 'index': pair_id, 'pair_id': pair_id,
                'public': row['public'], 'candidate': candidate_identity,
                'laws': {law: {label: domain.distribution_wire(value)
                               for label, value in arms.items()} for law, arms in values.items()}}
            encoded = wire(record)
            need(len(encoded) <= 4 << 20, 'WORLD_PMF_UNCOMPRESSED_BYTE_CAP')
            marginal = marginal_record(record)
            for law in LAWS:
                for label in LABELS:
                    domain.parsed_distribution(record['laws'][law][label], stats.upper[split])
            pools.add(split, pair_id, values)
            pair_records[split] = marginal
            suffix = split+'/'+str(pair_id).zfill(4)
            out.gzip_lines('worlds/'+suffix+'.jsonl.gz', [record])
            states = [{'state': state, 'identity': pin(key)} for key, state in sorted(world.states.items())]
            out.gzip_lines('states/'+suffix+'.jsonl.gz', states)
            out.gzip_lines('actions/'+suffix+'.jsonl.gz', policy.take_world_rows())
            counts['fresh_worlds_complete'] += 1
            clocks['actual_world_evaluation_CPU_seconds'] += time.process_time()-start_cpu
            clocks['actual_world_evaluation_wall_seconds'] += time.monotonic()-start_wall
            out.progress({'phase': 'WORLD_COMPLETE', 'pair_id': pair_id, 'split': split,
                          'world_record': pin(encoded), 'counts': dict(counts)})
        need(pair_records['iid']['index'] == pair_records['ood']['index'] == pair_id,
             'PAIRED_STATISTIC_SOURCE_IDENTITY')
        start_cpu, start_wall = time.process_time(), time.monotonic()
        stats.accumulate_pair(pair_id, pair_records['iid'], pair_records['ood'])
        counts['paired_statistics_updates'] += 1
        clocks['paired_statistics_CPU_seconds'] += time.process_time()-start_cpu
        clocks['paired_statistics_wall_seconds'] += time.monotonic()-start_wall
    need(counts['fresh_worlds_complete'] == WORLDS and counts['complete_conditional_PMFs'] == 4*WORLDS
         and counts['paired_statistics_updates'] == PAIRS
         and counts['entropy_acquisition_attempts'] == counts['entropy_acquisition_returns'] == 1,
         'ALL_FROZEN_WORLDS_AND_PMFS_COMPLETE')
    statistics, empirical_report = stats.report(), pools.report()
    out.put_json('PAIRED_STATISTICS.json', statistics)
    out.put_json('EMPIRICAL_POOLED_ENCLOSURES.json', empirical_report)
    out.put_json('MOMENTS.private.json', {k: v.record() for k, v in stats.moments.items()})
    primary = [r for r in statistics['summaries'] if r['cohort'] == 'pooled']
    need(len(primary) == 2 and {r['law'] for r in primary} == set(LAWS), 'ALL_TWO_LAW_PRIMARY_ROWS')
    return {'sampling': sampling_receipt, 'entropy': entropy_identity,
        'candidate': candidate_identity, 'pairs': PAIRS, 'worlds': WORLDS,
        'complete_conditional_PMFs': 4*WORLDS,
        'primary_component_bounds_all_pass': all(r['finite_sample_inequalities_pass'] for r in primary),
        'primary_rows': primary, 'all_six_rows_reported': len(statistics['summaries']) == 6,
        'statistical_binding': pin(stats._binding_bytes),
        'population_claim_requires_outer_source_sampling_environment_and_trusted_terminal': True,
        'bootstrap_replicates_executed': 0,
        'bootstrap_scope': 'Design interface only; it cannot replace a failed confirmation bound.',
        'decision': None, 'production_eligible': False}
