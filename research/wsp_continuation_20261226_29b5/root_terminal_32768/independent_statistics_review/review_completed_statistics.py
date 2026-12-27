"""Read-only replay of a frozen ten-coordinate result; no producer imports.

This review consumes only saved exact gains/tails for numerical replay. It does
not re-evaluate policies, endpoints, worlds, or the action-to-outcome mapping.
"""
import argparse
from collections import Counter
from decimal import Context, Decimal, ROUND_FLOOR, Overflow, Underflow, InvalidOperation, DivisionByZero
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import time

N = 32768
LABELS = ('b17', 'ball_direct', 'ball_adam', 'full_mlp_adam')
LAWS = ('learned', 'independent')
MEAN_MENU = tuple(map(F, ('1/16', '1/8', '1/4', '1/2', '3/4', '7/8', '15/16')))
TAIL_MENU = tuple(map(F, ('1/32', '1/16', '1/8', '1/4', '1/2', '3/4')))
ALPHA = F(1, 10000)
SOURCE_PINS = {
    'root_scope_core.py': '27adc371e5b2816b8fd8fba4e080e0a91d677f1d880f60f4ca6af665fcba8165',
    'root_scope_actor.py': 'aedc62539e49de8143ee7b62dda4b061de6a63c75d96761b4b65c25710684c78',
    'root_scope_run.py': '7d2c2a53ceda0168aa3b3645e93e4c297d2a0e308ee46cd9a7c2ffef4b61c749',
    'run_frozen_process.py': '8e476d8f04667ebd325ad71f0cb0eb3dd217b8d3438e4d080cbaf76252fa9bb0',
}


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def need(ok, message):
    if not ok:
        raise AssertionError(message)


class Replay:
    def __init__(self, tail):
        self.low, self.high, self.target = (F(0), F(1), F(1, 10)) if tail else (F(-2), F(2), F(1, 10000))
        self.menu = TAIL_MENU if tail else MEAN_MENU
        self.ctx = Context(prec=80, rounding=ROUND_FLOOR, Emin=-999999, Emax=999999)
        for signal in (Overflow, Underflow, InvalidOperation, DivisionByZero):
            self.ctx.traps[signal] = True
        self.cap = Decimal(len(self.menu) * 10000)
        self.parts = [Decimal(1)] * len(self.menu)
        self.factor_cache = {}
        self.total = F(0)
        self.signs = Counter()
        self.count = 0

    def update(self, value):
        x = F(value)
        need(self.low <= x <= self.high, 'saved observation outside frozen support')
        factors = self.factor_cache.get(x)
        if factors is None:
            # Algebraically equivalent but independently written form of the
            # frozen positive test factor: 1 + c*(x-target)/(target-low).
            exact = tuple((self.target - self.low + c * (x - self.target)) / (self.target - self.low) for c in self.menu)
            need(all(v > 0 for v in exact), 'nonpositive factor')
            factors = tuple(self.ctx.divide(Decimal(v.numerator), Decimal(v.denominator)) for v in exact)
            self.factor_cache[x] = factors
        self.parts = [min(self.cap, self.ctx.multiply(v, f)) for v, f in zip(self.parts, factors)]
        self.total += x
        self.signs['positive' if x > 0 else 'negative' if x < 0 else 'zero'] += 1
        self.count += 1

    def evidence(self):
        value = Decimal(0)
        for part in self.parts:
            value = self.ctx.add(value, part)
        return self.ctx.divide(value, Decimal(len(self.parts)))

    def compare(self, observed):
        need(observed['count'] == self.count, 'coordinate count')
        need(F(observed['empirical_mean']) == self.total / self.count, 'exact coordinate mean')
        need(observed['component_lower'] == list(map(str, self.parts)), 'all directed components')
        need(observed['mixture_lower'] == str(self.evidence()), 'directed mixture')
        need(observed['passed'] == (self.evidence() >= 10000), 'threshold decision')
        need(observed['bet_fractions'] == list(map(str, self.menu)), 'fixed mixture menu')
        need(F(observed['alpha']) == ALPHA and F(observed['target']) == self.target, 'target and alpha')
        need(observed['component_cap'] == str(len(self.menu) * 10000), 'component cap')
        need(observed['threshold'] == '10000' and observed['precision'] == 80 and observed['rounding'] == 'Decimal ROUND_FLOOR', 'numeric profile')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run', required=True)
    p.add_argument('--process', required=True)
    p.add_argument('--source', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    started = time.process_time()
    root, process, source = map(Path, (a.run, a.process, a.source))
    output = Path(a.output)
    output.mkdir(parents=True, exist_ok=False)
    pins = {}

    def load(path, key=None):
        raw = path.read_bytes()
        pins[key or path.name] = identity(raw)
        return json.loads(raw)

    manifest = load(root / 'OUTPUT_MANIFEST.private.json')

    def bound(name):
        raw = (root / name).read_bytes()
        need(identity(raw) == manifest['files'][name], 'output manifest: ' + name)
        pins[name] = identity(raw)
        return json.loads(raw)

    frozen = bound('FROZEN_BINDING.private.json')
    request = load(source / 'FINAL_REQUEST.private.json')
    need(identity((source / 'FINAL_REQUEST.private.json').read_bytes()) == frozen['request_identity'], 'request bytes frozen')
    need(request == frozen['request'], 'request content frozen')
    for name, sha in SOURCE_PINS.items():
        raw = (source / name).read_bytes()
        need(hashlib.sha256(raw).hexdigest() == sha, 'source pin: ' + name)
        pins[name] = identity(raw)
        expected = request['execution_driver']['identity'] if name == 'run_frozen_process.py' else request['implementation'][name]
        need(identity(raw) == expected, 'source in request')
    design_raw = (source / 'ROOT_SCOPE_FIXED_DESIGN.zh.md').read_bytes()
    need(identity(design_raw) == request['design']['identity'], 'design source')
    pins['ROOT_SCOPE_FIXED_DESIGN.zh.md'] = identity(design_raw)
    previous = load(Path(request['previous_error_design']['path']), 'PREVIOUS_ERROR_DESIGN')
    need(pins['PREVIOUS_ERROR_DESIGN'] == request['previous_error_design']['identity'], 'previous ledger binding')
    old_error = F(previous['error_ledger']['exact_total_upper'])
    new_error = old_error + 10 * ALPHA
    need(F(request['total_error_upper']) == new_error < F(1, 20), 'exact combined error ledger')
    need(request['N'] == N and request['cohorts'] == ['ood'], 'fixed N and cohort')
    need(request['final_endpoint_only'] is True and request['pass_latching'] is False, 'endpoint rule')
    need(request['coordinates'] == 10 and F(request['coordinate_alpha']) == ALPHA, 'ten coordinate family')
    need(request['mean_bets'] == list(map(str, MEAN_MENU)) and request['tail_bets'] == list(map(str, TAIL_MENU)), 'menus frozen')

    saved = bound('STATISTICS.public.json')
    result = bound('RESULT.public.json')
    outer = load(process / 'PROCESS_COST.public.json', 'OUTER_PROCESS_COST')
    start_receipt = load(process / 'STARTED.private.json', 'OUTER_START')
    before = bound('ACTOR_IDENTITIES_BEFORE.private.json')
    after = bound('ACTOR_IDENTITIES_AFTER.private.json')
    need(before == after, 'before/after observed identities')
    freeze_pin = identity((root / 'FROZEN_BINDING.private.json').read_bytes())
    need(result['freeze'] == outer['freeze'] == start_receipt['freeze'] == freeze_pin, 'process and worker binding')
    need(outer['worker_result'] == identity((root / 'RESULT.public.json').read_bytes()), 'outer worker result hash')
    need(outer['successful_complete_process'] is True and outer['returncode'] == 0 and outer['wall_timeout'] is False, 'whole process completion')
    need(outer['attempt_count'] == 1 and outer['hard_child_RLIMIT_CPU_seconds'] == 1800 and outer['subprocess_wall_timeout_seconds'] == 3600, 'one bounded outer attempt')
    need(0 <= outer['worker_CPU_including_import_and_exit'] <= 1800 and 0 <= outer['wall_seconds'] <= 3600, 'measured total budgets')
    need(result['completed'] is True and result['all_bound_inputs_unchanged'] is True and result['counts']['worlds_complete'] == N, 'complete unchanged worker')
    need(result['candidate_frozen_unix_ns'] < start_receipt['started_unix_ns'] < result['holdout_started_unix_ns'] < outer['ended_unix_ns'], 'recorded chronology')
    need(result['new_entropy_acquisitions'] == result['counts']['entropy_attempts'] == result['counts']['entropy_returns'] == 1, 'one recorded entropy acquisition')
    need(result['entropy_identity']['bytes'] == 16 * N and result['counts']['rng_choices'] == 6 * N, 'fixed tape and proposal extent')
    need(result['old_raw_world_reads_during_run'] == result['new_training'] == result['source_and_checkpoint_writes'] == result['full_PMF_flows'] == 0, 'reported run scope')
    need(saved['complete'] is True and saved['count'] == N and saved['final_endpoint_only'] is True and saved['pass_latching'] is False, 'final statistics flags')
    need(saved['family_size'] == 10 and F(saved['family_alpha']) == 10 * ALPHA, 'reported family')

    models = {(law, label): Replay(label == 'tail') for law in LAWS for label in (*LABELS, 'tail')}
    observations = sorted((root / 'observations').glob('*.jsonl.gz'))
    need([x.name for x in observations] == [f'{k:04d}.jsonl.gz' for k in range(128)], 'exact 128 chunks')
    count = raw_bytes = checkpoint_count = 0
    for path in observations:
        raw = path.read_bytes()
        name = 'observations/' + path.name
        need(identity(raw) == manifest['files'][name], 'observation chunk hash')
        pins[name] = identity(raw)
        lines = gzip.decompress(raw).splitlines(keepends=True)
        need(len(lines) == 256, 'fixed chunk length')
        for line in lines:
            row = json.loads(line)
            need(row['index'] == row['tape_block'] == count, 'fixed sample order')
            for law in LAWS:
                for label in LABELS:
                    models[law, label].update(row['gains'][law][label])
                models[law, 'tail'].update(row['root_tail'][law])
            raw_bytes += len(line)
            count += 1
        checkpoint = bound(f'checkpoints/{count:05d}.private.json')
        need(checkpoint['worlds_complete'] == checkpoint['statistics']['count'] == count, 'checkpoint count')
        need(checkpoint['statistics']['complete'] is False, 'intermediate statistics never complete')
        need(checkpoint['statistics']['final_endpoint_only'] is True and checkpoint['statistics']['pass_latching'] is False, 'intermediate no latch')
        need(all(q['conditional_model_quality_pass'] is False for q in checkpoint['statistics']['quality']), 'no intermediate quality promotion')
        for c in checkpoint['statistics']['coordinates']:
            models[c['law'], c['coordinate']].compare(c)
        checkpoint_count += 1
    need(count == N and raw_bytes == result['uncompressed_observation_bytes'] == manifest['uncompressed_observation_bytes'] <= 512 * 2**20, 'observation extent and byte budget')
    need(len(saved['coordinates']) == len(models), 'coordinate count')
    for c in saved['coordinates']:
        models[c['law'], c['coordinate']].compare(c)
    quality = {q['proposal']: q for q in saved['quality']}
    pass_labels = []
    for label in LABELS:
        passed = all(models[law, label].evidence() >= 10000 and models[law, 'tail'].evidence() >= 10000 for law in LAWS)
        q = quality[label]
        need(q['conditional_model_quality_pass'] == q['cohort_non_degradation_and_pooled_strict_improvement'] == passed, 'joint graph decision')
        if passed:
            pass_labels.append(label)
            need(q['OOD_improvement_lower'] == {'J': '1/10000', 'calls': '0', 'mean': '1/10000', 'risk': '0'}, 'registered OOD lower bound')
            need(q['pooled_improvement_lower'] == {'J': '1/20000', 'calls': '0', 'mean': '1/20000', 'risk': '0'}, 'registered pooled lower bound')
        else:
            need(q['OOD_improvement_lower'] is None and q['pooled_improvement_lower'] is None, 'failed graph no success bound')
        for law in LAWS:
            need(F(q['empirical_OOD_mean'][law]) == models[law, label].total / N, 'quality empirical mean')
            need(q['sign_counts'][law] == {s: models[law, label].signs[s] for s in ('positive', 'negative', 'zero')}, 'quality signs')
    need(pass_labels == ['ball_direct', 'ball_adam', 'full_mlp_adam'] and result['conditional_model_passes'] == 3, 'exact result classification')

    summary = load(source / 'ROOT_TERMINAL_SUMMARY.public.json')
    need(summary['outer_process'] == outer and summary['sources']['statistics'] == identity((root / 'STATISTICS.public.json').read_bytes()), 'summary source binding')
    for row in summary['rows']:
        law, label = row['law'], row['proposal']
        gain = models[law, label].total / N
        parent_tail = models[law, 'tail'].total / N
        child_tail = parent_tail - gain / 2
        need(F(row['OOD_mean_delta_exact']) == gain and F(row['equal_mixture_mean_delta_exact']) == gain / 2, 'summary exact mean')
        need(F(row['candidate_OOD_root_tail_exact']) == child_tail > F(1, 10), 'empirical candidate tail premise')
        need(parent_tail > F(1, 10), 'empirical parent tail premise')
        need(row['empirical_OOD_and_equal_mixture_risk_delta_exact'] == row['calls_delta_exact'] == '0', 'empirical risk and stopping statement')
    need(summary['empirical_risk_identity']['new_inferential_alpha'] == '0', 'no post-run equality alpha')

    review = {
        'schema': 'hepta.root-scope.completed-statistical-independent-review.v1',
        'passed': True,
        'inputs': {k: v for k, v in pins.items() if not k.startswith(('observations/', 'checkpoints/'))},
        'checks': {
            'saved_worlds_read_for_G_T_only': count,
            'observation_chunks': len(observations),
            'intermediate_checkpoints_exactly_replayed': checkpoint_count,
            'final_coordinates_exactly_replayed': len(models),
            'directed_component_updates': N * (8 * len(MEAN_MENU) + 2 * len(TAIL_MENU)),
            'uncompressed_observation_bytes': raw_bytes,
            'final_only_and_no_latching': True,
            'outer_complete_process_gate': True,
            'all_numeric_comparisons_exact_string_or_Fraction': True,
            'new_model_calls': 0, 'new_worlds': 0, 'new_entropy_calls': 0,
            'new_endpoint_calls': 0, 'new_native_calls': 0,
            'producer_modules_imported': 0,
        },
        'family_alpha': str(10 * ALPHA),
        'previous_ledger_upper': str(old_error),
        'combined_ledger_upper': str(new_error),
        'combined_ledger_less_than_1_over_20': True,
        'conditional_graph_passes': pass_labels,
        'failed_graphs': ['b17'],
        'coordinate_summary': [
            {'law': law, 'coordinate': label, 'mean_exact': str(m.total / N),
             'evidence_lower': str(m.evidence()), 'passed': m.evidence() >= 10000}
            for (law, label), m in models.items()
        ],
        'observed_original_process_CPU_seconds': outer['worker_CPU_including_import_and_exit'],
        'observed_original_process_wall_seconds': outer['wall_seconds'],
        'review_CPU_seconds': time.process_time() - started,
        'limits': [
            'G/T are replayed as saved; root independently verifies action, endpoint and 50-field derivation.',
            'Statistical validity assumes the frozen external sampling and conditional-null model premises.',
            'A file hash or source review does not prove randomness, external independence or all-world F64 correctness.',
            'Success is for the scoped initial-terminal guard graph, not the unguarded weight-only model.',
            'Population risk conclusion is nonincrease; empirical equality is deterministic postprocessing only.',
            'This does not change the previous 216 failed quality gates or prove Direct superior to Adam.',
            'Original J excludes auxiliary compute; no production or real-market permission follows.',
        ],
    }
    (output / 'REVIEW.public.json').write_text(json.dumps(review, sort_keys=True, indent=2) + '\n')
    (output / 'ALL_READ_IDENTITIES.private.json').write_text(json.dumps(pins, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'passed': True, 'worlds': count, 'coordinates': len(models), 'checkpoints': checkpoint_count, 'review_CPU_seconds': review['review_CPU_seconds'], 'review_identity': identity((output / 'REVIEW.public.json').read_bytes())}, sort_keys=True))


if __name__ == '__main__':
    main()
