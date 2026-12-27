"""Reconstruct frozen T7 records; no sampling, scientific fitting or native calls."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import statistics
import time

S = 1 << 32
D = 32 * S
ARMS = ['fixed_replay', 'reset_retrain', 'fast_only', 'fast_slow_always', 'fast_slow_guarded']
TASKS = ['A', 'B', 'C', 'D']
ORDER = ['A', 'B', 'C', 'D', 'A', 'C', 'B', 'D']


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def identity(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def rne(numerator, denominator):
    floor, remainder = divmod(numerator, denominator)
    return floor + int(2 * remainder > denominator or (2 * remainder == denominator and floor % 2))


def dot(weights, row):
    return sum(w * x for w, x in zip(weights, row['x32']))


def sse(weights, rows):
    return sum((dot(weights, row) - row['y512'] * (S // 16)) ** 2 for row in rows)


def mse(weights, rows):
    return sse(weights, rows) / (len(rows) * D * D)


def gate(reference, candidate, selections, task):
    gain = sum(sse(reference, rows) - sse(candidate, rows) for rows in selections.values())
    total = sum(map(len, selections.values()))
    retention = all((sse(candidate, rows) - sse(reference, rows)) * 512 <= len(rows) * D * D
                    for name, rows in selections.items() if name != task)
    return gain * 4096 > total * D * D and retention


def run(root, source):
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    load = lambda name: json.loads((root / name).read_text())
    lines = lambda name: [json.loads(row) for row in (root / name).read_bytes().splitlines()]
    protocol = json.loads((source / 'PROTOCOL.json').read_text())
    lock = json.loads((source / 'SOURCE_LOCK.json').read_text())
    for name, expected in lock['files'].items():
        assert identity(source / name) == expected, name
    for name, expected in load('FIT_COMMIT.json')['files'].items():
        assert identity(root / name) == expected, name
    for name, expected in load('DATA_RECEIPT.json')['files'].items():
        assert identity(root / name) == expected, name
    seeds = protocol['replicate_seeds']
    assert seeds == list(range(277001, 277025)) and protocol['arms'] == ARMS
    families = lines('TRAIN_SELECT.jsonl')
    evaluation_rows = lines('EVALUATION.jsonl')
    provenance = lines('GENERATOR_PROVENANCE.jsonl')
    assert all([row['seed'] for row in group] == seeds for group in (families, evaluation_rows, provenance))
    evaluation = {row['seed']: row['tasks'] for row in evaluation_rows}
    truths = {row['seed']: row['true_weights_numerator'] for row in provenance}
    example_count = 0
    for family in families:
        by_task = {name: [] for name in TASKS}
        seen_ids = set()
        for block in family['blocks']:
            by_task[block['task']] += block['train'] + block['new_select']
        for index, task in enumerate(TASKS):
            rows = by_task[task] + evaluation[family['seed']][task]
            assert len(rows) == 72 and len({tuple(row['x32']) for row in rows}) == 72
            for row in rows:
                assert row['id'] not in seen_ids
                seen_ids.add(row['id'])
                u, v, c = row['u8'], row['v8'], row['context_quarter']
                assert c == [-3, -1, 1, 3][index] and row['x32'] == [4*u, 4*v, c*u, c*v]
                assert row['task'] == task and abs(row['y512'] - dot(truths[family['seed']], row)) == 16
                example_count += 1
    assert example_count == 6912
    journal = lines('NATIVE_CALLS.jsonl')
    assert len(journal) == 46080
    native = {}
    trace = hashlib.sha256()
    for offset in range(0, len(journal), 2):
        intent, returned = journal[offset:offset+2]
        seq = offset // 2 + 1
        assert intent['phase'] == 'intent' and returned['phase'] == 'returned'
        assert intent['sequence'] == returned['sequence'] == seq
        assert intent['monotonic_ns'] <= returned['monotonic_ns']
        args = intent['arguments']
        assert args[1:] == [-S, S//4, S, -4*S, 4*S]
        result = (-1 if args[0] > 0 else 1) * (abs(args[0]) // 4)
        assert abs(result) <= 4*S and result == intent['expected'] == returned['value']
        assert round(intent['input_gradient'] * S) == args[0]
        native[seq] = (intent, result)
        trace.update((json.dumps([args, result], separators=(',', ':')) + '\n').encode())
    receipt = load('NATIVE_RECEIPT.json')
    assert receipt['calls'] == 23040 and receipt['mismatches'] == 0
    assert receipt['trace_sha256'] == trace.hexdigest() and receipt['image_sha256'] == protocol['native_image_sha256']
    assert identity(root / 'NATIVE_CALLS.jsonl') == {k: receipt['journal'][k] for k in ('bytes', 'sha256')}
    updates = lines('UPDATES.jsonl')
    fits = load('FIT_RESULTS.json')
    assert fits == lines('STREAMS.jsonl')
    assert len(updates) == 11520 and [(f['seed'], f['arm']) for f in fits] == [(s,a) for s in seeds for a in ARMS]
    assert [b for f in fits for b in f['blocks']] == lines('BLOCKS.jsonl')
    cursor = 0

    def snapshot(record, state, stage):
        effective = [sum(pair) for pair in zip(*state)]
        assert record['stage'] == stage and record['banks_q32'] == state and record['effective_q32'] == effective
        assert record['native_return_sequence'] == cursor * 4
        assert record['state_sha256'] == digest({'banks_q32': state, 'effective_q32': effective})

    def update(key, target, forward, rows, targets, divisor, kinds):
        nonlocal cursor
        intent, returned = updates[2*cursor:2*cursor+2]
        assert intent['phase'] == 'intent' and returned['phase'] == 'returned'
        assert all(intent[k] == returned[k] == v for k,v in key.items())
        numerators = [sum((dot(forward,row)-value)*row['x32'][j] for row,value in zip(rows,targets)) for j in range(4)]
        denominator = len(rows)*32*D*divisor
        gradient = {'numerators': numerators, 'denominator': denominator,
                    'values': [n/denominator for n in numerators], 'q32': [rne(n*S,denominator) for n in numerators]}
        assert intent['gradient'] == gradient and intent['forward_weights_q32'] == forward and intent['target_before_q32'] == target
        assert intent['example_ids'] == [row['id'] for row in rows] and intent['examples_sha256'] == digest(rows)
        assert intent['target_numerators'] == targets and intent['target_kinds'] == kinds
        assert intent['native_sequence_first'] == 4*cursor+1 and returned['native_sequence_last'] == 4*cursor+4
        changes = []
        for j,g in enumerate(gradient['q32']):
            request, change = native[4*cursor+j+1]
            assert request['arguments'][0] == g and request['input_gradient'] == gradient['values'][j]
            changes.append(change)
        result = [x+y for x,y in zip(target,changes)]
        assert returned['delta_q32'] == changes and returned['target_after_q32'] == result
        assert returned['projection_or_clipping'] is False and all(abs(x) <= 4*S for x in result)
        cursor += 1
        return result

    for family in families:
        for arm in ARMS:
            fit = fits[seeds.index(family['seed'])*5 + ARMS.index(arm)]
            assert fit['training_input_sha256'] == digest(family)
            state, buffers, selections = [[0]*4, [0]*4], {}, {}
            fast = arm.startswith('fast_')
            for number, block in enumerate(family['blocks']):
                row = fit['blocks'][number]
                task = block['task']
                key = {'seed':family['seed'], 'arm':arm, 'block':number, 'task':task, 'visit':ORDER[:number+1].count(task)}
                assert task == ORDER[number] and all(row[k] == v for k,v in key.items())
                snapshot(row['before_reset'], state, 'before_block_reset')
                if arm == 'reset_retrain': state = [[0]*4, [0]*4]
                elif fast: state[1] = [0]*4
                if block['new_select']: selections[task] = block['new_select']
                snapshot(row['current_learning_checkpoints'][0], state, 'after_reset_before_current')
                current = block['train']
                assert len(current) == 16
                for step in range(4):
                    bank = 1 if fast else step%2
                    batch = current[4*step:4*step+4]
                    state[bank] = update({**key,'update_phase':'current','step':step,'target_bank':bank},state[bank], [sum(x) for x in zip(*state)],batch,[r['y512']*(S//16) for r in batch],1,['Train_label']*4)
                    snapshot(row['current_learning_checkpoints'][step+1], state, 'after_current_'+str(4*(step+1)))
                teacher = [sum(x) for x in zip(*state)]
                reference = list(state[0]) if fast else list(teacher)
                candidate = list(state[0])
                for step in range(2):
                    other = [name for name in TASKS if name != task and name in buffers]
                    if other:
                        pool = [buffers[name][j] for j in range(4) for name in other]
                        batch = current[4*step:4*step+4] + [pool[(8*number+4*step+j)%len(pool)] for j in range(4)]
                        flags = [True]*4 + [False]*4
                    else: batch = current[4*step:4*step+4] + current[8+4*step:12+4*step]; flags = [True]*8
                    if fast:
                        targets = [dot(teacher,r) if flag else r['y512']*(S//16) for r,flag in zip(batch,flags)]
                        kinds = ['frozen_hot_teacher' if flag else 'old_Train_label' for flag in flags]
                        candidate = update({**key,'update_phase':'consolidation','step':step,'target_bank':'candidate_slow'},candidate,candidate,batch,targets,2,kinds)
                    else:
                        kinds = ['current_Train_label' if flag else 'old_Train_label' for flag in flags]
                        state[step] = update({**key,'update_phase':'replay','step':step,'target_bank':step},state[step],[sum(x) for x in zip(*state)],batch,[r['y512']*(S//16) for r in batch],2,kinds)
                    assert row['consolidation']['replay_batches'][step]['ids'] == [r['id'] for r in batch]
                if not fast: candidate = [sum(x) for x in zip(*state)]
                passed = gate(reference,candidate,selections,task)
                accepted = False if arm == 'fast_only' else passed if arm == 'fast_slow_guarded' else True
                proposal = row['consolidation']
                assert proposal['reference_q32'] == reference and proposal['candidate_q32'] == candidate
                assert proposal['gate']['accept'] == passed and proposal['accepted'] == accepted
                if fast and accepted:
                    state = [list(candidate), [f+w-c for w,f,c in zip(state[0],state[1],candidate)]]
                snapshot(row['hot'],state,'after_consolidation_hot')
                if fast: assert row['hot']['effective_q32'] == teacher; state[1] = [0]*4
                snapshot(row['durable'],state,'durable_after_boundary')
                buffers[task] = current[-4:]
                assert row['buffer_after_ids'] == {name:[r['id'] for r in rs] for name,rs in buffers.items()}
            assert fit['final_banks_q32'] == state
    assert cursor == 5760
    scores = lines('EVALUATION_TABLE.jsonl')
    assert len(scores) == 960*8*4
    fit_index = {(f['seed'],f['arm']):f for f in fits}
    for row in scores:
        block = fit_index[(row['seed'],row['arm'])]['blocks'][row['block']]
        stages = [block['before_reset']] + block['current_learning_checkpoints'] + [block['hot'],block['durable']]
        state = next(s for s in stages if s['stage'] == row['stage'])
        examples = evaluation[row['seed']][row['evaluation_task']]
        assert row['state_sha256'] == state['state_sha256'] and row['sse_numerator'] == sse(state['effective_q32'],examples)
        assert row['mse_denominator'] == len(examples)*D*D and row['mse'] == mse(state['effective_q32'],examples)
    assessment = load('ASSESSMENT.json')
    indices = (root/'BOOTSTRAP_INDICES.bin').read_bytes()
    rng = random.Random(777001)
    expected = bytes(rng.randrange(24) for _ in range(10000*24))
    assert indices == expected
    gaps = []
    for seed in seeds:
        values = []
        for arm in ('fast_slow_guarded','fixed_replay'):
            weights = fit_index[(seed,arm)]['blocks'][-1]['durable']['effective_q32']
            values.append(statistics.fmean(mse(weights,evaluation[seed][task]) for task in TASKS))
        gaps.append(values[0]-values[1])
    primary = assessment['comparisons']['primary_final_durable_guarded_minus_fixed']
    assert primary['paired_family_differences'] == gaps and primary['mean_difference'] == statistics.fmean(gaps)
    bootstrap = sorted(sum(gaps[i] for i in indices[offset:offset+24])/24 for offset in range(0,len(indices),24))
    def quantile(q):
        pos = q*9999; lo = int(pos)
        return bootstrap[lo] + (bootstrap[min(lo+1,9999)]-bootstrap[lo])*(pos-lo)
    assert primary['percentile_interval_95'] == [quantile(.025),quantile(.975)]
    return {'schema':'hepta.cell.T7.root-record-audit.v1','passed':True,
            'scope':'Independent record/arithmetic reconstruction, not new scientific samples or native execution',
            'raw_examples_checked':example_count,'native_returns_checked_without_execution':23040,
            'gradient_updates_reconstructed':cursor,'complete_state_chains':120,'blocks_checked':960,
            'exact_evaluation_rows_checked':len(scores),'primary_paired_bootstrap_reconstructed':True,
            'primary':primary,'secondary_summaries_independently_reconstructed':False,
            'audit_source_sha256':identity(Path(__file__))['sha256'],
            'source_lock_sha256':identity(source/'SOURCE_LOCK.json')['sha256'],
            'cpu_seconds':time.process_time()-started_cpu,'wall_seconds':time.perf_counter()-started_wall}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('results',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    result = run(args.results,args.source)
    with args.output.open('x') as stream:
        json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps(result,sort_keys=True))
