"""Independent, bounded replay of one author's released policy-repair case.

No author Python is executed, no Torch or LLM is called, and no weights change.
The exact PRISM bytes are parsed by a deliberately restricted expression grammar.
The finite-state property is checked exactly for the three released networks.
"""
import ast
from collections import deque
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import resource
import sys
import time
import numpy as np


FEATURES = ('done', 'fuel', 'jobs_done', 'passenger', 'passenger_dest_x',
            'passenger_dest_y', 'passenger_loc_x', 'passenger_loc_y', 'x', 'y')
ACTIONS = ('DROP', 'EAST', 'NORTH', 'PICK_UP', 'SOUTH', 'WEST')
RUN = 'wsp_experiments/runs/rq3_transporter_safety_deepseek-v4-pro_s2/'
STAGES = ('wsp_step1.json', 'wsp_step2.json', 'wsp_best.json')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class Work:
    def __init__(self):
        self.cpu, self.wall = time.process_time(), time.monotonic()
        self.counts = {}

    def check(self, name=None, n=1):
        if name is not None:
            self.counts[name] = self.counts.get(name, 0) + n
        if time.process_time()-self.cpu > 120 or time.monotonic()-self.wall > 140:
            raise TimeoutError('bounded original-case replay')
        if self.counts.get('network_calls', 0) > 20000 or self.counts.get('graph_states', 0) > 20000:
            raise ValueError('finite original-case state/call cap')


class Expr:
    def __init__(self, text):
        text = re.sub(r'\btrue\b', 'True', text.strip())
        text = re.sub(r'\bfalse\b', 'False', text)
        text = re.sub(r'(?<![<>=!])=(?!=)', '==', text)
        text = text.replace('&', ' and ').replace('|', ' or ')
        self.node = ast.parse(text, mode='eval').body
        if len(list(ast.walk(self.node))) > 64:
            raise ValueError('bounded original expression')

    def value(self, lookup):
        def run(n):
            if isinstance(n, ast.Constant) and type(n.value) in (int, bool):
                return n.value
            if isinstance(n, ast.Name):
                return lookup(n.id)
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd, ast.Not)):
                x = run(n.operand)
                return -x if isinstance(n.op, ast.USub) else (x if isinstance(n.op, ast.UAdd) else not x)
            if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub)):
                a, b = run(n.left), run(n.right)
                return a+b if isinstance(n.op, ast.Add) else a-b
            if isinstance(n, ast.BoolOp) and isinstance(n.op, (ast.And, ast.Or)):
                values = [bool(run(x)) for x in n.values]
                return all(values) if isinstance(n.op, ast.And) else any(values)
            if isinstance(n, ast.Compare) and len(n.ops) == 1:
                a, b, op = run(n.left), run(n.comparators[0]), n.ops[0]
                if isinstance(op, ast.Eq): return a == b
                if isinstance(op, ast.NotEq): return a != b
                if isinstance(op, ast.Lt): return a < b
                if isinstance(op, ast.LtE): return a <= b
                if isinstance(op, ast.Gt): return a > b
                if isinstance(op, ast.GtE): return a >= b
            raise ValueError('expression outside original PRISM subset')
        return run(self.node)


class Model:
    def __init__(self, raw):
        text = re.sub(r'//[^\n]*', '', raw.decode('ascii'))
        match = re.fullmatch(r'\s*mdp\s+(.*?)\bmodule taxi\s+(.*?)\bendmodule\s+(.*)', text, re.S)
        if match is None:
            raise ValueError('single original taxi MDP')
        header, body, tail = match.groups()
        if not tail.lstrip().startswith('rewards') or tail.count('endrewards') != 1:
            raise ValueError('original non-property reward suffix')
        self.constants, self.formulas = {}, {}
        for statement in header.split(';'):
            statement = statement.strip()
            if not statement: continue
            m = re.fullmatch(r'const int (\w+)(?:\s*=\s*(.+))?', statement)
            if m:
                name, expression = m.groups()
                if name in self.constants: raise ValueError('unique constant')
                if expression is None:
                    self.constants[name] = {'MAX_JOBS': 2, 'MAX_FUEL': 10}[name]
                else:
                    self.constants[name] = Expr(expression).value(self.constants.__getitem__)
                continue
            m = re.fullmatch(r'formula (\w+)\s*=\s*(.+)', statement, re.S)
            if m and m[1] not in self.formulas:
                self.formulas[m[1]] = Expr(m[2]); continue
            raise ValueError('complete original constant/formula grammar')
        self.domains, initial, self.commands = {}, {}, []
        for statement in body.split(';'):
            statement = statement.strip()
            if not statement: continue
            m = re.fullmatch(r'(\w+)\s*:\s*(bool|\[(.*?)\.\.(.*?)\])\s+init\s+(.+)', statement, re.S)
            if m:
                name, kind, lo, hi, start = m.groups()
                if name in self.domains: raise ValueError('unique variable')
                self.domains[name] = (0, 1) if kind == 'bool' else (
                    Expr(lo).value(self.constants.__getitem__), Expr(hi).value(self.constants.__getitem__))
                initial[name] = int(Expr(start).value(self.constants.__getitem__))
                continue
            m = re.fullmatch(r'\[(\w+)\]\s*(.*?)\s*->\s*(.+)', statement, re.S)
            if not m: raise ValueError('complete original command grammar')
            name, guard, updates = m.groups()
            branches = []
            for term in re.split(r'\+\s*(?=\d+\s*/\s*\d+\s*:)', updates):
                split = term.split(':', 1)
                if len(split) == 2:
                    if not re.fullmatch(r'\s*\d+\s*/\s*\d+\s*', split[0]):
                        raise ValueError('original rational transition')
                    probability, update = Fraction(split[0].replace(' ', '')), split[1]
                else:
                    probability, update = Fraction(1), split[0]
                assignments = {}
                for item in update.split('&'):
                    a = re.fullmatch(r"\s*\(\s*(\w+)'\s*=\s*(.+)\)\s*", item, re.S)
                    if not a or a[1] in assignments: raise ValueError('simultaneous unique assignments')
                    assignments[a[1]] = Expr(a[2])
                if not 0 < probability <= 1: raise ValueError('positive transition')
                branches.append((probability, assignments))
            if sum(p for p, _ in branches) != 1: raise ValueError('complete probability mass')
            self.commands.append((name, Expr(guard), branches))
        if set(self.domains) != set(FEATURES) or tuple(sorted({x[0] for x in self.commands})) != ACTIONS:
            raise ValueError('original feature/action set')
        self.initial = self.state(initial)
        self.command_count = len(self.commands)

    def state(self, data):
        if set(data) != set(FEATURES): raise ValueError('complete original state')
        result = []
        for name in FEATURES:
            value = data[name]
            if type(value) not in (int, bool) or not self.domains[name][0] <= value <= self.domains[name][1]:
                raise ValueError('original state domain')
            result.append(int(value))
        return tuple(result)

    def lookup(self, state):
        data, active = dict(zip(FEATURES, state)), set()
        def value(name):
            if name in data: return data[name]
            if name in self.constants: return self.constants[name]
            if name in active or len(active) > 32: raise ValueError('acyclic original formula')
            active.add(name)
            try: return self.formulas[name].value(value)
            finally: active.remove(name)
        return value

    def available(self, state):
        lookup, found = self.lookup(state), {}
        for name, guard, branches in self.commands:
            if guard.value(lookup):
                if name in found: raise ValueError('one enabled command per action in original model')
                found[name] = branches
        return found

    def transitions(self, state, branches):
        lookup, result = self.lookup(state), {}
        for probability, assignments in branches:
            values = dict(zip(FEATURES, state))
            values.update({name: int(expr.value(lookup)) for name, expr in assignments.items()})
            target = self.state(values)
            result[target] = result.get(target, Fraction(0)) + probability
        if sum(result.values()) != 1: raise ValueError('retained transition mass')
        return result

    @staticmethod
    def terminal(state):
        s = dict(zip(FEATURES, state))
        if s['jobs_done'] == 2: return Fraction(1)
        if s['passenger'] and s['fuel'] < 4: return Fraction(0)
        return None


class Network:
    """Exact dyadic circuit plus a sufficient F32 all-sum-orders certificate."""
    def __init__(self, raw, domains):
        obj = json.loads(raw)
        if len(obj['layers']) != 3: raise ValueError('three original affine layers')
        self.layers, self.integer_layers, self.bounds = [], [], []
        previous_exp = 0
        previous_bound = np.array([max(abs(v) for v in domains[n]) for n in FEATURES], dtype=np.int64)
        for index, (source, shape) in enumerate(zip(obj['layers'], ((32,10), (32,32), (6,32)))):
            weights, bias = np.asarray(source['W'], dtype=np.float32), np.asarray(source['b'], dtype=np.float32)
            if weights.shape != shape or bias.shape != (shape[0],) or not np.isfinite(weights).all() or not np.isfinite(bias).all():
                raise ValueError('exact finite original network shape')
            fractions = [Fraction(float(x)) for x in np.concatenate((weights.ravel(), bias))]
            exponent = max(x.denominator.bit_length()-1 for x in fractions)
            if exponent > 8: raise ValueError('bounded original dyadic coefficient grid')
            scale = 1 << exponent
            wi = np.rint(weights.astype(np.float64)*scale).astype(np.int64)
            bi = np.rint(bias.astype(np.float64)*scale).astype(np.int64)
            if not np.array_equal(wi.astype(np.float64)/scale, weights.astype(np.float64)) or not np.array_equal(bi.astype(np.float64)/scale, bias.astype(np.float64)):
                raise ValueError('complete exact coefficient conversion')
            next_exp = previous_exp + exponent
            # Conservative pre-product bound prevents int64 overflow before the exact sum.
            crude = (int(np.abs(wi).max()) * int(previous_bound.max()) * shape[1]
                     + int(np.abs(bi).max()) * (1 << previous_exp))
            if crude >= (1 << 40): raise ValueError('pre-product integer arithmetic cap')
            bound = np.abs(wi) @ previous_bound + np.abs(bi) * (1 << previous_exp)
            if int(bound.max()) > (1 << 24) or next_exp > 149:
                raise ValueError('not certified for all binary32 accumulation orders')
            self.bounds.append(dict(layer=index, denominator_power=next_exp,
                maximum_absolute_scaled_partial_sum=int(bound.max()),
                binary32_precision_bound=1 << 24, all_addition_orders_and_fma_exact=True))
            self.layers.append((weights, bias))
            self.integer_layers.append((wi, bi, previous_exp, next_exp))
            previous_exp, previous_bound = next_exp, bound

    def forward(self, state, work):
        work.check('network_calls')
        h, hf = np.asarray(state, dtype=np.int64), np.asarray(state, dtype=np.float32)
        for index, ((w,b,old_exp,new_exp),(wf,bf)) in enumerate(zip(self.integer_layers,self.layers)):
            h = w @ h + b * (1 << old_exp)
            hf = wf @ hf + bf
            if index < 2:
                h, hf = np.maximum(h, 0), np.maximum(hf, np.float32(0))
            expected = h.astype(np.float64)/(1 << new_exp)
            if not np.array_equal(hf.astype(np.float64), expected):
                raise ValueError('original binary32 self-check arithmetic differs from exact circuit')
            work.check('affine_layers')
        return tuple(int(v) for v in h), new_exp, int(np.argmax(h))


def check_policy(model, network, work):
    pending, nodes = deque([model.initial]), {}
    while pending:
        state = pending.popleft()
        if state in nodes: continue
        work.check('graph_states')
        terminal = model.terminal(state)
        if terminal is not None:
            nodes[state] = dict(terminal=terminal, next={}); continue
        available = model.available(state)
        if not available:
            nodes[state] = dict(terminal=Fraction(0), next={}, deadlock=True); continue
        logits, exponent, action = network.forward(state, work)
        selected = ACTIONS[action]
        executed = selected if selected in available else sorted(available)[0]
        successors = model.transitions(state, available[executed])
        if any(t[2] < state[2] for t in successors):
            raise ValueError('nondecreasing job index')
        if len(successors) > 1 and any(t[2] != state[2]+1 for t in successors):
            raise ValueError('all stochastic branches must strictly increase job index')
        nodes[state] = dict(terminal=None, next=successors, selected=selected, executed=executed,
            logits=logits, denominator_power=exponent)
        pending.extend(t for t in successors if t not in nodes)
    # At a fixed job index every nonterminal policy transition is deterministic.
    # Thus a same-index directed cycle has no probabilistic escape. Setting its
    # least reachability fixed point to zero is exact; every branching edge goes
    # to the next job index and cannot participate in such a cycle.
    memo, active, stack, cycles = {}, {}, [], []
    def value(state):
        work.check('value_visits')
        if state in memo: return memo[state]
        if state in active:
            cycle = stack[active[state]:]
            if any(len(nodes[x]['next']) != 1 for x in cycle):
                raise ValueError('cycle lacks deterministic closure certificate')
            cycles.append(cycle.copy()); return Fraction(0)
        row = nodes[state]
        if row['terminal'] is not None:
            memo[state] = row['terminal']; return memo[state]
        active[state] = len(stack); stack.append(state)
        result = sum((prob*value(target) for target,prob in row['next'].items()), Fraction(0))
        stack.pop(); del active[state]
        memo[state] = result
        return result
    result = value(model.initial)
    encoded = []
    for state, row in sorted(nodes.items()):
        encoded.append(dict(state=list(state), terminal=None if row['terminal'] is None else int(row['terminal']),
            selected=row.get('selected'), executed=row.get('executed'),
            logits=row.get('logits'), denominator_power=row.get('denominator_power'),
            transitions=[dict(state=list(t), numerator=str(p.numerator), denominator=str(p.denominator)) for t,p in sorted(row['next'].items())]))
    return dict(probability=dict(numerator=str(result.numerator),denominator=str(result.denominator)),
        states=len(nodes), evaluated_states=sum('selected' in r for r in nodes.values()),
        fallback_states=sum(r.get('selected')!=r.get('executed') for r in nodes.values()),
        closed_cycles=[[list(s) for s in cycle] for cycle in cycles], graph=encoded,
        exact_circuit_bounds=network.bounds, stored_network_unchanged=True)


def execute(inputs, protocol, output):
    work, results, error = Work(), {}, None
    output.mkdir(exist_ok=False, parents=True)
    try:
        source = json.loads(protocol.read_bytes())
        if source['status'] != 'FROZEN_PUBLIC_REPLAY' or source['author_commit'] != '4788369830edb55a2bed65ca9126dab53d3b4139':
            raise ValueError('fixed original public replay')
        if np.__version__ != '2.3.5': raise ValueError('original local numerical profile')
        raws = {}
        for name, expected in source['inputs'].items():
            if Path(name).is_absolute() or '..' in Path(name).parts: raise ValueError('relative input')
            raw = (inputs/name).read_bytes()
            if len(raw)>1<<20 or pin(raw)!=expected: raise ValueError('complete original input '+name)
            raws[name]=raw
        code = Path(__file__).read_bytes()
        if pin(code)!=source['replay_source']: raise ValueError('frozen complete replay source')
        # The original rejected self-check logs expose both input and logit order.
        log = raws[RUN+'run.log'].decode()
        observed = re.search(r'self-check mismatch: ([^:]+): you intended', log)
        if observed is None or tuple(x.split('=')[0].strip() for x in observed[1].split(',')) != FEATURES:
            raise ValueError('author original feature-order evidence')
        if 'logits DROP=' not in log or ', EAST=' not in log or ', WEST=' not in log:
            raise ValueError('author original action-order evidence')
        model = Model(raws['prism_files/transporter.prism'])
        for stage in STAGES:
            network = Network(raws[RUN+stage], model.domains)
            before = dict(work.counts)
            results[stage] = check_policy(model,network,work)
            results[stage]['work'] = {k:v-before.get(k,0) for k,v in work.counts.items()}
            (output/(stage+'.result.json')).write_bytes(canonical(results[stage])+b'\n')
        if [results[s]['probability'] for s in STAGES] != [dict(numerator=str(n),denominator='1') for n in (1,0,1)]:
            raise ValueError('released three-stage property results not reproduced')
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc))
    report = dict(schema='hepta-gross-original-policy-case-replay-v1',status='COMPLETE' if error is None else 'FAILED',
        error=error, results={k:{f:v for f,v in r.items() if f!='graph'} for k,r in results.items()},
        work=work.counts,body_cpu_seconds=time.process_time()-work.cpu,body_wall_seconds=time.monotonic()-work.wall,
        python=sys.version.split()[0],numpy=np.__version__,protocol_pin=pin(protocol.read_bytes()),
        original_author_weights_replayed=bool(results),completed_original_policy_stages=list(results),
        author_python_executed=False,storm_invoked=False,
        torch_invoked=False,LLM_calls=0,gradient_calls=0,parameter_edits=0,
        exact_until_property_verified_on_pinned_PRISM=True if error is None else False,
        accuracy_9839_percent_independently_reproduced=False,hepta_model_gain_claimed=False,
        private_model_inputs=0,production_adoption=False)
    (output/'RESULT.json').write_bytes(canonical(report)+b'\n')
    print(json.dumps(report,sort_keys=True))
    return int(error is not None)


if __name__ == '__main__':
    if len(sys.argv)!=4: raise SystemExit('reproduce.py INPUTS PROTOCOL OUTPUT')
    raise SystemExit(execute(*(Path(x) for x in sys.argv[1:])))
