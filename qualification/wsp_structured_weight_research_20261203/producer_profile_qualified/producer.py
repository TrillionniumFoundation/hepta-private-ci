"""Fixed original graph/representation prefix, with no neural or value DP.

This library selects definitions from previously hashed original source bytes.
It executes no source entrypoint, draws no randomness, and evaluates no policy.
The sole graph AST edit drops the original, unused optimal-DP suffix and its
two return fields. All preceding original statements and remaining return
expressions retain their complete AST, order, and binary64 operations.
"""
import ast
from collections import Counter
import copy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct
from types import SimpleNamespace

GRAPH_KEYS = ('schema', 'public', 'keys', 'states', 'masks', 'posterior',
              'terminal', 'edges', 'order', 'initial', 'state_order_sha256',
              'probability_error')
EXCLUDED_GRAPH_KEYS = ('qstar', 'optimal_values')
ZERO_WORK = ('new_hidden_forwards', 'new_neural_readouts', 'new_policy_DP',
             'new_optimal_DP', 'new_seed_draws', 'optimizer_steps',
             'parameter_candidates', 'forbidden_neural_or_DP_attempts')


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def selected(raw, label, names, constants, namespace, transformer=None):
    """Original selector rule, on already pinned bytes rather than rereads."""
    body, found, found_constants = [], set(), set()
    for node in ast.parse(raw, filename=label).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names:
            need(not node.decorator_list, 'unexpected selected definition decorator')
            body.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets):
            if any(t.id in constants for t in node.targets):
                body.append(node)
                found_constants.update(t.id for t in node.targets if t.id in constants)
    need(found == set(names) and found_constants == set(constants), 'complete original selected definitions: '+label)
    module = ast.Module(body=body, type_ignores=[])
    if transformer is not None:
        module = transformer().visit(module)
    exec(compile(ast.fix_missing_locations(module), label, 'exec'), namespace)
    return namespace


def build_prefix(raw, namespace):
    """Retain the exact prefix before qstar/optimal allocation.

    The deleted suffix mutates only new qstar/optimal arrays, the unused work
    counter and loop locals absent from retained return expressions. It neither
    writes terminal/edges/states nor calls probability/representation methods.
    Exact source identity is independently enforced by the caller's manifest.
    """
    tree = ast.parse(raw, filename='pinned_original_value_graph.py')
    found = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'build']
    need(len(found) == 1, 'one original build definition')
    original = found[0]
    need(not original.decorator_list and len(original.body) == 19, 'fixed original graph AST shape')
    expected_suffix = ast.parse('''qstar, optimal = terminal.copy(), np.zeros(len(states))
WORK['own_optimal_DPs'] += 1
for index in reversed(order):
    for offset, outgoing in enumerate(edges[index]):
        if masks[index, offset + 1]:
            total = 0.0
            for probability, after, fee in outgoing:
                if probability:
                    total += probability * (float(optimal[after]) - fee)
            qstar[index, offset + 1] = total
    optimal[index] = float(np.where(masks[index], qstar[index], -np.inf).max())
''').body
    need([ast.dump(n, include_attributes=False) for n in original.body[15:18]] ==
         [ast.dump(n, include_attributes=False) for n in expected_suffix], 'exact unused optimal-DP suffix')
    ret = original.body[18]
    need(isinstance(ret, ast.Return) and isinstance(ret.value, ast.Call) and
         isinstance(ret.value.func, ast.Name) and ret.value.func.id == 'dict' and not ret.value.args,
         'original keyword-only graph return')
    keys = [k.arg for k in ret.value.keywords]
    need(len(keys) == len(set(keys)) and set(keys) == set(GRAPH_KEYS+EXCLUDED_GRAPH_KEYS), 'complete original return fields')
    kept = copy.deepcopy(original)
    kept.body = kept.body[:15]+[copy.deepcopy(ret)]
    kept.body[-1].value.keywords = [k for k in kept.body[-1].value.keywords if k.arg not in EXCLUDED_GRAPH_KEYS]
    need([ast.dump(n, include_attributes=False) for n in kept.body[:-1]] ==
         [ast.dump(n, include_attributes=False) for n in original.body[:15]], 'all producer statements unchanged')
    kept_return_names = {n.id for n in ast.walk(kept.body[-1]) if isinstance(n, ast.Name)}
    need(not kept_return_names.intersection({'qstar', 'optimal', 'index', 'offset', 'outgoing', 'total', 'probability', 'after', 'fee'}),
         'retained return has no removed-suffix local dependency')
    proof = {'source_sha256':sha(raw), 'original_body_statements':19,
             'unchanged_prefix_statements':15, 'removed_DP_statements':3,
             'removed_return_fields':list(EXCLUDED_GRAPH_KEYS),
             'retained_return_fields':[k.arg for k in kept.body[-1].value.keywords],
             'original_prefix_AST_sha256':sha(ast.dump(ast.Module(body=original.body[:15], type_ignores=[]), include_attributes=False).encode()),
             'executed_function_AST_sha256':sha(ast.dump(kept, include_attributes=False).encode()),
             'suffix_outputs_are_not_used_by_graph_or_features':True}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[kept], type_ignores=[])),
                 'pinned_original_value_graph_prefix.py', 'exec'), namespace)
    return namespace['build'], proof


def serializable(value, np):
    if isinstance(value, np.ndarray):
        return serializable(value.tolist(), np)
    if isinstance(value, np.generic):
        return serializable(value.item(), np)
    if type(value) is dict:
        return {k:serializable(v, np) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [serializable(v, np) for v in value]
    need(value is None or type(value) in (str, bool, int, float), 'ordinary graph scalar')
    return value


def typed_equal(a, b):
    """Complete type and F64-word equality, including signed zero."""
    if type(a) is not type(b):
        return False
    if type(a) is float:
        return struct.pack('<d', a) == struct.pack('<d', b)
    if type(a) is dict:
        return a.keys() == b.keys() and all(typed_equal(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(typed_equal(x, y) for x, y in zip(a, b))
    return a == b


class Producer:
    def __init__(self, raw_sources, base, np):
        self.np = np
        self.base = base
        self.work = Counter({k:0 for k in ZERO_WORK})
        self.work.update(graph_prefix_calls=0, complete_graphs=0, complete_states=0,
                         complete_edges=0, representation_calls=0, model_constructions=0,
                         oracle_constructions=0, oracle_mass_calls=0, oracle_future_mass_calls=0,
                         oracle_posterior_calls=0, checked_mm_calls=0,
                         checked_mm_reference_products=0, checked_mm_matmul_audits=0)
        self.matrix_shapes = Counter()
        self.oracles = []
        self.raw_sources = raw_sources
        need(base['family'] == 'renewal' and base['n_grid'] == 31 and base['fit'] == 11,
             'same fixed renewal fit11 stored-table law')
        arithmetic = selected(raw_sources['checked_replay'], 'checked_replay.py',
                              {'checked_mm', 'MM'}, {'AUDIT'}, {'np':np, 'ast':ast})
        self.arithmetic = arithmetic

        def checked_mm(a, b):
            aa, bb = np.asarray(a), np.asarray(b)
            need(aa.ndim in (1, 2) and bb.ndim in (1, 2), 'original supported matrix dimensions')
            count = (aa.shape[-1] if aa.ndim == bb.ndim == 1 else
                     aa.shape[0]*bb.shape[1] if aa.ndim == 1 else
                     aa.shape[0]*aa.shape[1] if bb.ndim == 1 else
                     aa.shape[0]*aa.shape[1]*bb.shape[1])
            self.work['checked_mm_calls'] += 1
            self.work['checked_mm_reference_products'] += int(count)
            self.matrix_shapes[str(tuple(aa.shape))+'x'+str(tuple(bb.shape))] += 1
            result = arithmetic['checked_mm'](a, b)
            self.work['checked_mm_matmul_audits'] += 1
            return result

        common = {'np':np, 'Path':Path, 'copy':copy, 'lru_cache':lru_cache, 'checked_mm':checked_mm}
        transform = arithmetic['MM']
        legacy = selected(raw_sources['legacy_task'], 'legacy_task.py', {'public_features'}, set(), dict(common), transform)
        task = selected(raw_sources['joint_task'], 'joint_task.py',
                        {'validate_public', 'initial', 'legal', 'due_request', 'successor', 'public_features', 'Oracle'},
                        {'SCHEMA', 'ACTIONS'}, dict(common, legacy_public_features=legacy['public_features']), transform)
        deployment = selected(raw_sources['joint_deploy'], 'joint_deploy.py',
                              {'prior_mass', 'NumpyPolicy'}, {'SCHEMA', 'THRESHOLDS'},
                              dict(common, public_features=task['public_features']), transform)
        plan = selected(raw_sources['planning'], 'planning.py', {'OwnTableLaw'}, set(), {'np':np})
        outcomes = selected(raw_sources['run_head_edit'], 'run_head_edit.py', {'outcomes'}, set(),
                            dict(common, due_request=task['due_request']), transform)

        def forbidden(*unused, **unused_kw):
            self.work['forbidden_neural_or_DP_attempts'] += 1
            raise RuntimeError('NN, nonlinear head, and Bellman/value DP are excluded from the producer')

        task['Oracle'].q = forbidden
        task['Oracle']._uncached_value = forbidden
        deployment['NumpyPolicy'].predict = forbidden
        deployment['NumpyPolicy'].linear = forbidden
        deployment['NumpyPolicy'].sigmoid = staticmethod(forbidden)
        original_oracle_init = task['Oracle'].__init__
        def oracle_init(obj, *args, **kw):
            self.work['oracle_constructions'] += 1
            original_oracle_init(obj, *args, **kw)
            self.oracles.append(obj)
        task['Oracle'].__init__ = oracle_init
        for method, counter in (('_uncached_mass', 'oracle_mass_calls'),
                                ('future_mass', 'oracle_future_mass_calls'), ('posterior', 'oracle_posterior_calls')):
            original = getattr(task['Oracle'], method)
            def counted(obj, *args, _original=original, _counter=counter, **kw):
                self.work[_counter] += 1
                return _original(obj, *args, **kw)
            setattr(task['Oracle'], method, counted)
        original_init = deployment['NumpyPolicy'].__init__
        def model_init(obj, *args, **kw):
            self.work['model_constructions'] += 1
            return original_init(obj, *args, **kw)
        deployment['NumpyPolicy'].__init__ = model_init
        original_represent = deployment['NumpyPolicy'].represent
        def represent(obj, *args, **kw):
            self.work['representation_calls'] += 1
            return original_represent(obj, *args, **kw)
        deployment['NumpyPolicy'].represent = represent
        self.ctx = SimpleNamespace(**task, deploy=deployment)
        self.ctx.NumpyPolicy = deployment['NumpyPolicy']
        self.ctx.OwnTableLaw = plan['OwnTableLaw']
        self.ctx.outcomes = outcomes['outcomes']
        self.graph_work = {'own_graphs':0, 'own_optimal_DPs':0,
                           'semantic_physical_calls':0, 'semantic_complete_rows':0}
        graph_ns = {'np':np, 'WORK':self.graph_work, 'TERMINAL':(0, 4, 5), 'canonical':canonical,
                    'digest':sha}
        self.prefix, self.ast_certificate = build_prefix(raw_sources['value_graph'], graph_ns)
        sem = selected(raw_sources['value_graph'], 'value_graph.py', {'semantic_inputs'}, set(),
                       {'np':np, 'WORK':self.graph_work})
        self.semantic_inputs = sem['semantic_inputs']
        self.feature_policy = self.ctx.NumpyPolicy(base)

    def build(self, public, budget):
        self.work['graph_prefix_calls'] += 1
        graph = self.prefix(self.ctx, public, self.base, 1317, budget)
        need(set(graph) == set(GRAPH_KEYS), 'complete producer-only return')
        X, feature_counts = self.semantic_inputs(self.ctx, public, self.feature_policy, graph['states'], budget)
        np = self.np
        n = len(graph['states'])
        need(X.shape == (n, 85) and X.dtype.str == '<f8' and np.isfinite(X).all() and np.abs(X).max() <= 2,
             'complete finite same-law X85 range')
        self.work['complete_graphs'] += 1
        self.work['complete_states'] += n
        self.work['complete_edges'] += sum(len(outgoing) for row in graph['edges'] for outgoing in row)
        need(self.graph_work['own_optimal_DPs'] == 0 and all(o._value.cache_info().currsize == 0 for o in self.oracles),
             'no latent Bellman/value-cache work')
        need(all(self.work[k] == 0 for k in ZERO_WORK), 'no forbidden new scientific task')
        return serializable(graph, np), np.ascontiguousarray(X, dtype='<f8'), feature_counts

    def report(self):
        return {'work':dict(self.work), 'original_graph_work':dict(self.graph_work),
                'matrix_shapes':dict(self.matrix_shapes), 'arithmetic_audit':dict(self.arithmetic['AUDIT']),
                'oracle_value_cache_sizes':[o._value.cache_info().currsize for o in self.oracles],
                'AST_prefix_certificate':self.ast_certificate}
