"""Independent exact latent-path x visible-history policy-tree qualification."""
import argparse
from fractions import Fraction as F
from itertools import product
import hashlib
import json
from pathlib import Path
import time
import traceback
import tracemalloc

from finite_future import Belief, BudgetExceeded, COST, Edge, Hidden, Memory, Model, plan

HERE = Path(__file__).resolve().parent


def literal_step(memory, action, payload):
    first, latest, valid = memory
    if action == 0:
        return memory, 2
    if action == 1:
        return (first if valid else payload, payload, True), 4 if valid else 5
    if action == 2:
        return (0, 0, False), 4
    raise AssertionError("bad enumerated action")


def literal_loss(actual, ideal, scale):
    numeric = sum((actual[i] - ideal[i]) ** 2 for i in (0, 1))
    return F(numeric, 10 * scale * scale) + F(2 * (actual[2] != ideal[2]), 10)


def as_tuple(memory):
    return memory.first, memory.latest, memory.valid


def exhaustive(model, belief, memory, payload, horizon, discount=F(1)):
    # Enumerate exogenous latent trajectories independently of all actions.
    paths = []
    def extend(tag, ideal, probability, visibles, ideals, payloads, left):
        if not left:
            paths.append((probability, visibles, ideals, payloads))
            return
        for edge in model.edges:
            if edge.source != tag:
                continue
            after, _ = literal_step(ideal, edge.event, edge.payload)
            extend(edge.target, after, probability * edge.probability,
                   visibles + ((edge.observation, edge.payload),), ideals + (after,),
                   payloads + (edge.payload,), left - 1)
    for hidden, probability in belief.mass:
        ideal = as_tuple(hidden.ideal)
        extend(hidden.tag, ideal, probability, (), (ideal,), (payload,), horizon)
    histories = sorted({visible[:depth] for _, visible, _, _ in paths for depth in range(1, horizon + 1)})
    if len(histories) > 6:
        raise ValueError("qualification exhaustive tree cap")
    best, trees = [None] * 3, 0
    for choices in product(range(3), repeat=len(histories)):
        policy = dict(zip(histories, choices))
        for root_action in range(3):
            total = F(0)
            for probability, visible, ideals, payloads in paths:
                actual, value = as_tuple(memory), F(0)
                for depth in range(horizon + 1):
                    action = root_action if depth == 0 else policy[visible[:depth]]
                    actual, calls = literal_step(actual, action, payloads[depth])
                    value += discount ** depth * (literal_loss(actual, ideals[depth], model.payload_scale) + COST * calls / 5)
                total += probability * value
            best[root_action] = total if best[root_action] is None else min(best[root_action], total)
            trees += 1
    return tuple(best), dict(latent_paths=len(paths), policy_trees=trees, visible_history_nodes=len(histories))


def moment_scores(belief, memory, payload, scale):
    moments = []
    for slot in (0, 1):
        moments.append((sum(p * int(s.ideal.valid) for s, p in belief.mass),
                        sum(p * F(as_tuple(s.ideal)[slot], scale) for s, p in belief.mass),
                        sum(p * F(as_tuple(s.ideal)[slot] ** 2, scale ** 2) for s, p in belief.mass)))
    scores = []
    for action in range(3):
        after, calls = literal_step(as_tuple(memory), action, payload)
        y, score = int(after[2]), COST * calls / 5
        for slot, (v, m, second) in enumerate(moments):
            x = F(after[slot], scale)
            score += (y * x * x - 2 * y * x * m + second + y + v - 2 * y * v) / 10
        scores.append(score)
    return tuple(scores)


def fixtures():
    initial = Belief(((Hidden(0, Memory(1, 1, True)), F(49, 100)),
                      (Hidden(1, Memory()), F(51, 100))))
    for informative in (False, True):
        model = Model(tuple(Edge(tag, tag, 0, -1, tag if informative else 0, F(1)) for tag in (0, 1)), 1)
        yield 'information' if informative else 'no_information', model, initial, Memory(1, 1, True), 1
    edges = tuple(Edge(tag, tag, event, 1, int(event != 0) ^ tag, probability)
                  for tag in (0, 1) for event, probability in enumerate((F(1, 2), F(1, 3), F(1, 6))))
    initial = Belief(((Hidden(0, Memory(-1, -1, True)), F(1, 2)), (Hidden(1, Memory()), F(1, 2))))
    yield 'shared_hidden_mode', Model(edges, 1), initial, Memory(1, -1, True), 0


def run():
    records, rejected = [], []
    selected = {}
    for name, model, belief, memory, payload in fixtures():
        before = repr((model, belief, memory))
        for horizon in (0, 1, 2):
            tracemalloc.start()
            start, cpu = time.perf_counter(), time.process_time()
            measured = plan(model, belief, memory, payload, future_steps=horizon)
            elapsed, cpu = time.perf_counter() - start, time.process_time() - cpu
            _, peak_heap = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            expected, counts = exhaustive(model, belief, memory, payload, horizon)
            if measured.costs != expected:
                raise AssertionError((name, horizon, measured.costs, expected))
            if measured.action != min(range(3), key=expected.__getitem__):
                raise AssertionError("exact deterministic argmin")
            if horizon == 0 and measured.costs != moment_scores(belief, memory, payload, model.payload_scale):
                raise AssertionError("h=0 must equal existing moment-risk formula")
            selected[name, horizon] = measured.action
            records.append(dict(case=name, future_steps=horizon, action=measured.action,
                                exact_costs=[str(x) for x in measured.costs], **counts,
                                counters=dict(measured.counters), wall_seconds=elapsed, cpu_seconds=cpu,
                                planning_python_traced_peak_bytes=peak_heap))
            print('Qualified', name, 'h=', horizon, flush=True)
        if before != repr((model, belief, memory)):
            raise AssertionError("reference mutated its prior state")
    if (selected['information', 0], selected['information', 1], selected['no_information', 1]) != (2, 0, 2):
        raise AssertionError("preservation option requires future observable information")
    _, model, belief, memory, payload = list(fixtures())[-1]
    original = repr((model, belief, memory))
    zero = plan(model, belief, memory, payload, future_steps=2, discount=F(0))
    if zero.costs != plan(model, belief, memory, payload).costs:
        raise AssertionError("zero discount exact immediate reduction")
    invalid = [
        ('non_normalized_model', lambda: Model((Edge(0, 0, 0, 0, 0, F(1, 2)),), 1)),
        ('non_normalized_belief', lambda: Belief(((Hidden(0, Memory()), F(1, 2)),))),
        ('float_probability', lambda: Edge(0, 0, 0, 0, 0, .5)),
        ('missing_target_kernel', lambda: Model((Edge(0, 1, 0, 0, 0, F(1)),), 1)),
        ('invalid_memory', lambda: Memory(1, 0, False)),
        ('horizon', lambda: plan(model, belief, memory, payload, future_steps=3)),
        ('payload_bound', lambda: plan(model, belief, memory, 2)),
        ('discount', lambda: plan(model, belief, memory, payload, discount=F(2))),
        ('node_budget', lambda: plan(model, belief, memory, payload, future_steps=2, max_nodes=1)),
        ('work_budget', lambda: plan(model, belief, memory, payload, max_work=1)),
    ]
    for name, operation in invalid:
        try:
            operation()
        except ValueError as error:
            if name.endswith('_budget') and not isinstance(error, BudgetExceeded):
                raise AssertionError("budget must remain explicit") from error
            rejected.append(name)
        else:
            raise AssertionError('expected rejection ' + name)
    if original != repr((model, belief, memory)):
        raise AssertionError("rejection mutated the old state")
    return dict(status='PASS', cases=records, exact_cost_comparisons=len(records)*3,
                policy_trees_enumerated=sum(x['policy_trees'] for x in records),
                latent_paths_enumerated=sum(x['latent_paths'] for x in records),
                rejected_cases=rejected, input_mutations=0,
                resource_scope='Logical posterior atoms and exact scalar bits; traced Python allocations exclude input objects allocated before tracing and are not total RSS or a native codec.')


def identities():
    return {p.name: dict(bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            for p in (HERE/'finite_future.py', HERE/'qualify_future.py', HERE/'PROTOCOL.json')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise ValueError('fresh qualification result required')
    sources = identities()
    report = dict(status='RUNNING', schema='hepta.finite-future.qualification.v1', sources=sources,
                  training_reads=0, D_reads=0, new_D_runs=0, scientific_E_runs=0, native_calls=0)
    start = time.perf_counter()
    try:
        report.update(run())
        if sources != identities():
            raise RuntimeError('source changed during qualification')
    except BaseException:
        report.update(status='FAIL', error=traceback.format_exc())
        raise
    finally:
        report['elapsed_seconds'] = time.perf_counter() - start
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
