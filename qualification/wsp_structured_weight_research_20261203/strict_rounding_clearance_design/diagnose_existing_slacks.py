"""Decompose three already reported negative slacks; no new proposal or model.

This replays only the existing one-add parameter words and three scalar planner
scan rows with the pinned integer RNE64 implementation. It does not call QR,
evaluate a neural head, compute graph values, or write a candidate checkpoint.
"""
import hashlib
import importlib.util
import json
import resource
import struct
import time
from fractions import Fraction as F
from pathlib import Path


BASE = Path(__file__).resolve().parent.parent
INPUTS = BASE / 'actual_strict_two_graphs_v2' / 'inputs'
OBSERVED = BASE / 'actual_strict_complete_v2'
OUTPUT = Path(__file__).resolve().parent / 'EXISTING_SLACK_DIAGNOSTIC.json'
PINS = {
    'snapshot': ('SOLVER_SNAPSHOT.private.json', 'cb1fdc08a663243ece8494ba9cd90a91aeace78e70d95a7abb3d4a39353d51ce'),
    'model': ('ORIGINAL.MODEL.json', 'cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'),
    'reader': ('q147_catalogue_reader.py', '96e48772b6d9577f46c7b210891091a66b8556b74e93d27bb372848d34fedfae'),
    'IID_000': ('IID_000.COMPILED.private.hnplan', '8ed5a75af55661a5cb6cd97fbb119733822d32e4e3c7e3c075d575db3a09b679'),
    'IID_001': ('IID_001.COMPILED.private.hnplan', 'ad7b56f7ae7d3ef8ea631e6a0a87098319841351e9a893532649907b6c5e1aa4'),
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(name):
    filename, expected = PINS[name]
    path = (INPUTS if name in ('model', 'reader') else OBSERVED) / filename
    raw = path.read_bytes()
    need(digest(raw) == expected, 'original input pin: ' + name)
    return raw


def exact(word):
    return F.from_float(struct.unpack('<d', struct.pack('<Q', word))[0])


def word(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]


def scalar(value):
    if value == 0:
        return {'coefficient_hex': '0', 'exponent': 0}
    n, d = value.numerator, value.denominator
    need(d & (d - 1) == 0, 'dyadic result')
    shift = (abs(n) & -abs(n)).bit_length() - 1
    return {'coefficient_hex': ('-' if n < 0 else '') + format(abs(n) >> shift, 'x'),
            'exponent': shift - (d.bit_length() - 1)}


def unscalar(value):
    n, e = int(value['coefficient_hex'], 16), value['exponent']
    return F(n << e) if e >= 0 else F(n, 1 << -e)


def detail(value):
    return {'exact': scalar(value), 'approximate': float(value)}


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    started = time.monotonic()
    need(not OUTPUT.exists(), 'create once; retain previous terminal')
    snapshot = json.loads(pinned('snapshot'))
    parent = json.loads(pinned('model'))['network']
    q0_words = [word(x) for row, bias in zip(parent['w2'][:3], parent['b2'][:3]) for x in [*row, bias]]
    need(len(q0_words) == 147, 'complete original Q147')
    q0 = list(map(exact, q0_words))
    reader_raw = pinned('reader')
    spec = importlib.util.spec_from_file_location('existing_word_integer_reader', INPUTS / PINS['reader'][0])
    rn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rn)
    need(digest((INPUTS / PINS['reader'][0]).read_bytes()) == digest(reader_raw), 'reader stable after import')
    work = {'existing_proposal_parameter_RNE_mul': 0, 'existing_proposal_parameter_RNE_add': 0,
            'three_scan_rows_RNE_mul': 0, 'three_scan_rows_RNE_add': 0, 'three_scan_rows_RNE_sub': 0,
            'exact_row_dot_products': 0, 'new_QR_or_NN_or_DP': 0, 'new_proposals': 0,
            'candidate_checkpoint_files_written': 0}
    worlds = {}
    for name in ('IID_000', 'IID_001'):
        observed = snapshot['worlds'][name]
        wire = pinned(name)
        need(wire[:8] == b'HNPLAN01', 'original semantic wire')
        dims, count = struct.unpack_from('<II', wire, 8)
        need(dims == 147 and len(wire) == 16 + count * 148 * 8, 'complete semantic extent')
        d_words = [int(x, 16) for x in observed['solver']['point_words']]
        need(len(d_words) == 147 and observed['solver']['numerical_kkt_met'] is True, 'original finite numerical proposal')
        op = observed['program'][0]['operation']
        need(len(observed['program']) == 1 and observed['program'][0]['target'] == 'readout'
             and observed['program'][0]['rect'] == [0, 3, 0, 49]
             and op['opcode'] == 'add' and op['alpha_word'] == '3ff0000000000000'
             and op['delta_words'] == observed['solver']['point_words'], 'exact prior one-add program')
        proposed = [rn.exact_add(a, rn.exact_mul(rn.POS_ONE, b)) for a, b in zip(q0_words, d_words)]
        work['existing_proposal_parameter_RNE_mul'] += 147
        work['existing_proposal_parameter_RNE_add'] += 147
        d = list(map(exact, d_words))
        stored_delta = [exact(q) - a for q, a in zip(proposed, q0)]
        distance = sum((x*x for x in stored_delta), F(0))
        need(distance == unscalar(observed['candidate_budget']['head_anchor_squared_distance']), 'same old stored delta cost')
        need(distance <= sum((x*x for x in q0), F(0))/4, 'old candidate passed original ball')
        rows = []
        for old in observed['negative_rows']:
            index = old['row']
            raw = wire[16 + index * 148 * 8:16 + (index + 1) * 148 * 8]
            need(raw.hex() == old['complete_row_bytes_hex'], 'same complete negative row bytes')
            words = struct.unpack('<148Q', raw)
            rhs, coefficients = exact(words[0]), list(map(exact, words[1:]))
            need([format(x, '016x') for x in words[1:]] == old['all_coefficient_words'], 'complete original row coefficients')
            raw_rhs = unscalar(old['metadata']['exact_unrounded_rhs'])
            ceiling_increment = rhs - raw_rhs
            need(ceiling_increment >= 0, 'original upward RHS')
            exact_solver_slack = sum((a*x for a, x in zip(coefficients, d)), F(0)) - rhs
            parameter_write_change = sum((a*(s-x) for a, s, x in zip(coefficients, stored_delta, d)), F(0))
            exact_stored_slack = sum((a*x for a, x in zip(coefficients, stored_delta)), F(0)) - rhs
            work['exact_row_dot_products'] += 3 * 147
            need(exact_stored_slack == exact_solver_slack + parameter_write_change and exact_stored_slack < 0, 'exact two-part slack identity')
            total = 0
            for a, b in zip(words[1:], d_words):
                total = rn.exact_add(total, rn.exact_mul(a, b))
            residual = rn.exact_add(words[0], total ^ (1 << 63))
            work['three_scan_rows_RNE_mul'] += 147
            work['three_scan_rows_RNE_add'] += 147
            work['three_scan_rows_RNE_sub'] += 1
            scan_residual = exact(residual)
            need(scan_residual <= F.from_float(1e-10), 'original scan tolerance accepts these old rows')
            rows.append({'row': index, 'memberships': old['memberships'], 'active': old['active'],
                         'exact_solver_slack_against_upward_P': detail(exact_solver_slack),
                         'parameter_write_change': detail(parameter_write_change),
                         'exact_stored_slack_against_upward_P': detail(exact_stored_slack),
                         'upward_RHS_increment_over_raw_formula': detail(ceiling_increment),
                         'exact_solver_slack_against_raw_formula': detail(exact_solver_slack + ceiling_increment),
                         'exact_stored_slack_against_raw_formula': detail(exact_stored_slack + ceiling_increment),
                         'replayed_final_scan_residual': detail(scan_residual),
                         'replayed_final_scan_residual_word': format(residual, '016x'),
                         'final_scan_rounding_error': detail(scan_residual + exact_solver_slack),
                         'old_complete_row_sha256': digest(raw)})
        need(min(unscalar(r['exact_stored_slack_against_upward_P']['exact']) for r in rows)
             == unscalar(observed['stored_candidate_halfspaces']['minimum_slack']), 'original minimum matches')
        worlds[name] = {'rows': rows, 'original_reported_global_scan_max_word': observed['final_trace_float_words']['maximum_violation'],
                        'global_scan_not_rerun_here': True, 'old_actual_delta_squared_norm': scalar(distance),
                        'old_stored_q147_words_sha256': digest(struct.pack('<147Q', *proposed))}
    need(work['existing_proposal_parameter_RNE_add'] == 294 and work['three_scan_rows_RNE_sub'] == 3, 'fixed diagnostic extent')
    need(time.monotonic() - started <= 5, 'diagnostic wall cap')
    out = {'schema': 'hepta.strict.existing-negative-slack-decomposition.v1', 'status': 'COMPLETE_EXISTING_PROPOSAL_DIAGNOSTIC',
           'input_pins': PINS, 'source_sha256': digest(Path(__file__).read_bytes()), 'worlds': worlds, 'work': work,
           'whole_process_CPU_seconds': sum(resource.getrusage(resource.RUSAGE_SELF)[:2]),
           'main_wall_seconds': time.monotonic() - started,
           'scope': 'Exact decomposition of three stored old negative rows only. Existing parameter add and three scan dots are replayed and counted; no new candidate, QR, NN, DP, graph evaluation or full scan. Original abstentions unchanged. Final small result serialization is outside timing.'}
    OUTPUT.write_text(json.dumps(out, sort_keys=True, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'status': out['status'], 'work': work, 'CPU': out['whole_process_CPU_seconds'], 'wall': out['main_wall_seconds'],
                      'result': str(OUTPUT), 'result_sha256': digest(OUTPUT.read_bytes())}, sort_keys=True))


if __name__ == '__main__':
    main()
