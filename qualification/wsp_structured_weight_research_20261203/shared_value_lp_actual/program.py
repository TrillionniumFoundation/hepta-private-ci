"""One necessary shared-value McCormick LP proposal and exact ball certificate.

Only original16 development worlds and the complete goal-dependent stage-A
cut are used. No neural/RN replay, policy/upper DP, parameter proposal, training,
new world or branch search is performed. The LP is a necessary relaxation;
its numerical status is never a model or infeasibility certificate.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import types
import warnings
import zipfile

ANCHOR = 'cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
CURRENT = '0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e'
EXPECTED_A_RESULT = '0265e4323fea6d1de64059e0700255227888eeb3f4e06b391b0f0be8327510f0'
SQRT_POWER = 40
MAX_VARIABLES = 8700
MAX_ROWS = 25000
MAX_NUMERIC_NONZEROS_WITH_ELASTIC = 1200000


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def packed(value):
    return {'numerator_hex': format(value.numerator, 'x'), 'denominator_hex': format(value.denominator, 'x')}


def unpacked(value):
    need(type(value) is dict and set(value) == {'numerator_hex', 'denominator_hex'}, 'exact fraction schema')
    result = F(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))
    need(packed(result) == value, 'canonical reduced exact fraction')
    return result


def exact(value):
    need(type(value) in (int, float) and math.isfinite(value), 'finite F64 input')
    return F.from_float(float(value))


def read(spec):
    need(type(spec) is dict and set(spec) == {'path', 'bytes', 'sha256'}, 'complete input pin')
    raw = Path(spec['path']).read_bytes()
    need(len(raw) == spec['bytes'] and sha(raw) == spec['sha256'], 'complete identity: ' + spec['path'])
    return raw


def save(path, value, *, binary=False, compressed=False):
    raw = value if binary else canonical(value) + b'\n'
    if compressed:
        raw = gzip.compress(raw, mtime=0)
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def module(name, spec):
    value = types.ModuleType(name)
    value.__file__ = spec['path']
    sys.modules[name] = value
    exec(compile(read(spec), value.__file__, 'exec'), value.__dict__)
    return value


class Budget:
    def __init__(self):
        self.wall = time.monotonic()
        self.phase_cpu = time.process_time()

    def spent(self):
        usage = resource.getrusage(resource.RUSAGE_SELF)
        return {'whole_child_CPU_seconds_so_far': usage.ru_utime + usage.ru_stime,
                'phase_CPU_seconds': time.process_time() - self.phase_cpu,
                'phase_wall_seconds': time.monotonic() - self.wall,
                'maxrss_KiB': usage.ru_maxrss}

    def check(self):
        value = self.spent()
        need(value['whole_child_CPU_seconds_so_far'] < 59 and value['phase_wall_seconds'] < 88,
             'fixed total budget reserve reached; retain prefix and stop')
        need(value['maxrss_KiB'] < 1500000, 'fixed resident-memory preparation cap')


def sqrt_upper(value):
    """Exact dyadic upper enclosure at the single predeclared power 40."""
    need(value >= 0, 'nonnegative square-root argument')
    n = value.numerator << (2 * SQRT_POWER)
    d = value.denominator
    ceil_scaled = (n + d - 1) // d
    root = math.isqrt(ceil_scaled)
    if root * root < ceil_scaled:
        root += 1
    result = F(root, 1 << SQRT_POWER)
    need(result >= 0 and result * result >= value, 'rational upward square-root enclosure')
    return result


def normalization_power(coefficients, rhs):
    """s=2^-e; max(1,|A_ij|,|d_i|)*s <= 1, with exact comparisons."""
    largest = max([F(1), abs(rhs)] + [abs(x) for x in coefficients.values()])
    e = max(0, largest.numerator.bit_length() - largest.denominator.bit_length())
    if largest > (1 << e):
        e += 1
    need(largest <= (1 << e) and (e == 0 or largest > (1 << (e - 1))), 'exact power-of-two row scale')
    return e


def add_term(terms, index, value):
    if value:
        combined = terms.get(index, F()) + value
        if combined:
            terms[index] = combined
        elif index in terms:
            del terms[index]


def expr_add(left, right, factor=F(1)):
    terms = dict(left[1])
    for index, value in right[1].items():
        add_term(terms, index, factor * value)
    return left[0] + factor * right[0], terms


def expr_scale(expr, factor):
    return expr[0] * factor, {i: v * factor for i, v in expr[1].items() if v * factor}


def variable(index):
    return F(), {index: F(1)}


def finite_display(value):
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else {'nonfinite_display': repr(value)}


def admit(p, work, budget):
    """Recheck original local identities; consume A; never repeat its upper DP."""
    ap = json.loads(read(p['stage_A_protocol']))
    ar = json.loads(read(p['stage_A_result']))
    ac = json.loads(read(p['stage_A_cost']))
    need(p['stage_A_result']['sha256'] == EXPECTED_A_RESULT and
         ar['status'] == 'COMPLETE_RESTRICTED_UPPER_PROPAGATION_NO_FEASIBILITY_CLAIM' and
         ar['source'] == ap['source'] and ar['protocol_sha256'] == p['stage_A_protocol']['sha256'],
         'complete same stage-A source and goal-dependent outcome')
    need(ac['status'] == 'COMPLETE_WITHIN_BUDGET' and ac['child_result'] == p['stage_A_result'] and
         ac['protocol_sha256'] == p['stage_A_protocol']['sha256'], 'stage-A completed with its full external budget')
    need(ar['upper_evidence'] == p['stage_A_upper'] and ar['rows'] == p['stage_A_rows'] and
         ar['additional_rows_beyond_proved_WAIT_comparison'] == 0 and
         ar['refined_N_histogram'] == {'1': 6558, '2': 1508, '3': 622}, 'same full necessary action domain')
    base = json.loads(read(ap['base_projection_protocol']))
    need(ap['review_status'] == base['review_status'] == 'APPROVED_FIXED_METHOD', 'completed approved source chain')
    stage_A = module('shared_lp_admit_stage_A', ap['source'])
    geometry = module('shared_lp_original_geometry', base['geometry_source'])
    projection = module('shared_lp_original_floor', base['source'])
    helper = module('shared_lp_model_helpers', base['model_helpers'])
    reader = module('shared_lp_stored_RN_words', base['qualified_reader'])
    read(base['source49'])
    with zipfile.ZipFile(io.BytesIO(read(base['model_archive']))) as archive:
        anchor_raw = archive.read('ORIGINAL_KEEP.MODEL.json')
    need(sha(anchor_raw) == ANCHOR == base['model_sha256'], 'complete original cce6 fit11 anchor')
    anchor, current = json.loads(anchor_raw), json.loads(read(base['current_model']))
    need(base['current_model']['sha256'] == CURRENT and anchor['fit'] == current['fit'] == 11 and
         helper.protected(anchor) == helper.protected(current), 'exact current 0cc and protected typed tree')
    ah, ch = helper.head(anchor), helper.head(current)
    need([helper.word(x) for x in ah[147:]] == [helper.word(x) for x in ch[147:]], 'unchanged B49 words')
    q0 = [exact(x) for x in ah[:147]]
    radius = sum((x*x for x in q0), F()) / 4
    need(len(q0) == 147 and 0 < radius < 1 and
         sum(((exact(y)-x)**2 for x, y in zip(q0, ch[:147])), F()) <= radius,
         'original center and original sphere; current is not a new center')
    stage_A.bind_cut(ap, base, radius, work)
    worlds = geometry.load_worlds(base, q0, work, budget)
    projection.admit_current_and_floor(base, worlds, reader, helper, geometry, work, budget)
    stored = json.loads(gzip.decompress(read(p['stage_A_upper'])))
    need(stored['changed_world'] == 'IID_006' and stored['affected_states'] == stored['changed_states'] == [7],
         'same single completed upper propagation, not a new cut')
    need(len(stored['worlds']) == len(worlds) == 16, 'all original development worlds')
    for wi, (w, saved) in enumerate(zip(worlds, stored['worlds'])):
        need(saved['world'] == w['id'] and saved['M'] == sorted(w['M']) and saved['root'] == w['g']['initial'] and
             saved['floor'] == [packed(x) for x in w['floor']], 'same exact fixed target L and M')
        upper = [unpacked(x) for x in saved['upper']]
        expected_domain = [list(x) for x in w['N']]
        if wi == 6:
            need(w['id'] == 'IID_006' and expected_domain[7] == [1, 5] and 7 not in w['M'], 'one proved WAIT premise')
            expected_domain[7] = [1]
        need(saved['analysis_action_domain'] == expected_domain and len(upper) == w['n'], 'no extra branch assumptions')
        for state in range(w['n']):
            if state % 128 == 0:
                budget.check()
            need(w['floor'][state] <= upper[state] <= w['u'][state], 'finite exact common-value box')
            if not (wi == 6 and state == 7):
                need(upper[state] == w['u'][state], 'all other upper words exactly reused')
            av = {a: projection.action_value(w, state, a, upper, work, 'restricted_stored') for a in expected_domain[state]}
            need(max(av.values()) == upper[state] and
                 saved['T_a_restricted_upper'][state] == {str(a): packed(v) for a, v in av.items()},
                 'exact stored restricted Bellman maximum, checked without a DP solve')
            refined = [a for a in expected_domain[state] if av[a] >= w['floor'][state]]
            need(refined and refined == saved['refined_necessary_actions'][state], 'all and only stage-A necessary alternatives')
            if state in w['M']:
                need(upper[state] == w['u'][state] and refined == w['best'][state] and len(refined) == 1,
                     'every original root-necessary unique winner preserved')
        need(w['g']['initial'] in w['M'] and upper[w['g']['initial']] == w['u'][w['g']['initial']], 'unchanged exact root target')
        w['upper'] = upper
        w['choices'] = saved['refined_necessary_actions']
        w['saved_action_upper'] = saved['T_a_restricted_upper']
    prior_rows = json.loads(gzip.decompress(read(p['stage_A_rows'])))
    need(len(prior_rows['rows']) == 2730 and prior_rows['necessary_OUTER_no_INNER_margin_or_guard'] is True,
         'original singleton necessary score rows, not sufficient INNER')
    work['stage_A_complete_receipts_consumed'] = 1
    return worlds, q0, radius, geometry, prior_rows, base


class System:
    """Exact recipes and finite boxes; numeric CSR is only a dual proposal."""
    def __init__(self, worlds, q0, radius, geometry, work, budget):
        self.worlds, self.q0, self.radius, self.geometry = worlds, q0, radius, geometry
        self.work, self.budget = work, budget
        self.rhat = sqrt_upper(radius)
        self.l1hat = sqrt_upper(147 * radius)
        self.variables = [{'kind': 'delta', 'coordinate': j, 'lower': -self.rhat, 'upper': self.rhat} for j in range(147)]
        self.vmap, self.zmap, self.ymap, self.umap = {}, {}, {}, {}
        self.rows, self.data, self.indices, self.indptr, self.rhs = [], [], [], [0], []
        self.singleton_records, self.singleton_row_indices = [], []
        self.row_histogram = Counter()
        self.score_cache = {}
        for wi, w in enumerate(worlds):
            for state in range(w['n']):
                if w['floor'][state] != w['upper'][state]:
                    self.vmap[wi, state] = self.new_variable('value', w['floor'][state], w['upper'][state], world=wi, state=state)
        for wi, w in enumerate(worlds):
            for state, choices in enumerate(w['choices']):
                if len(choices) > 1:
                    for action in choices:
                        self.zmap[wi, state, action] = self.new_variable('selector', F(), F(1), world=wi, state=state, action=action)
        for wi, w in enumerate(worlds):
            for state, choices in enumerate(w['choices']):
                if state % 128 == 0:
                    budget.check()
                for action in choices:
                    u = self.action_expression(wi, state, action)
                    lo = u[0] + sum((co * self.variables[j]['lower'] for j, co in u[1].items()), F())
                    hi = u[0] + sum((co * self.variables[j]['upper'] for j, co in u[1].items()), F())
                    need(all(co > 0 for co in u[1].values()) and lo <= hi and
                         packed(hi) == w['saved_action_upper'][state][str(action)], 'exact action box from same shared v bounds')
                    self.umap[wi, state, action] = (u, lo, hi)
                    work['exact_affine_action_boxes_built'] += 1
                    if len(choices) > 1 and u[1]:
                        self.ymap[wi, state, action] = self.new_variable(
                            'action_product', min(F(), lo), max(F(), hi), world=wi, state=state, action=action)
                    elif len(choices) > 1:
                        need(lo == hi == u[0], 'constant action product can be eliminated exactly')
        self.tmap = [self.new_variable('absolute_delta', F(), self.rhat, coordinate=j) for j in range(147)]
        need(len(self.variables) == 8634 and len(self.vmap) == 2289 and len(self.zmap) == 4882 and len(self.ymap) == 1169,
             'matches the pre-execution read-only structural counts')
        need(len(self.variables) <= MAX_VARIABLES, 'fixed variable cap')

    def new_variable(self, kind, lower, upper, **identity):
        need(type(lower) is F and type(upper) is F and lower <= upper, 'all auxiliary boxes exact and finite')
        index = len(self.variables)
        self.variables.append({'kind': kind, 'lower': lower, 'upper': upper, **identity})
        need(len(self.variables) <= MAX_VARIABLES, 'fixed variable cap during construction')
        return index

    def value_expression(self, wi, state):
        if (wi, state) in self.vmap:
            return variable(self.vmap[wi, state])
        w = self.worlds[wi]
        need(w['floor'][state] == w['upper'][state], 'only exact constant value elimination')
        return w['floor'][state], {}

    def action_expression(self, wi, state, action):
        w = self.worlds[wi]
        if action in (0, 4, 5):
            return exact(w['g']['terminal'][state][action]), {}
        need(action in (1, 2, 3), 'original action vocabulary')
        expr = F(), {}
        for probability, child, fee in w['edges'][state][action - 1]:
            need(probability >= 0, 'monotone original transition coefficient')
            expr = expr_add(expr, self.value_expression(wi, child), probability)
            expr = expr[0] - probability * fee, expr[1]
        return expr

    def product_expression(self, wi, state, action):
        key = wi, state, action
        if key in self.ymap:
            return variable(self.ymap[key])
        u, lo, hi = self.umap[key]
        need(not u[1] and lo == hi == u[0], 'only a genuinely constant action affine value eliminates y')
        return expr_scale(variable(self.zmap[key]), u[0])

    def score(self, wi, state, action, competitor):
        key = wi, state, action, competitor
        if key not in self.score_cache:
            w = self.worlds[wi]
            am, ae = self.geometry.form(w, state, action, self.q0)
            bm, be = self.geometry.form(w, state, competitor, self.q0)
            h = self.geometry.h_exact(w, state)
            co = {}
            if action in (1, 2, 3):
                for j, value in enumerate(h):
                    add_term(co, (action - 1) * 49 + j, value)
            if competitor in (1, 2, 3):
                for j, value in enumerate(h):
                    add_term(co, (competitor - 1) * 49 + j, -value)
            # Actual first-index winner implies this weak comparison. The
            # negative errors are essential: this is not a safe-witness INNER.
            rhs = bm - am - ae - be
            g2 = sum((x*x for x in co.values()), F())
            big_m = max(F(), rhs + sqrt_upper(self.radius * g2))
            need(big_m >= 0 and (big_m-rhs) >= 0 and (big_m-rhs)**2 >= self.radius*g2,
                 'score BigM covers every original-ball point when selector=0')
            self.score_cache[key] = co, rhs, big_m
        return self.score_cache[key]

    def exact_row(self, recipe):
        """Rebuild Gδ+Bw>=d from original exact primitives, never CSR floats."""
        kind = recipe['kind']
        if kind == 'score':
            wi, state, action, competitor = (recipe[k] for k in ('world', 'state', 'action', 'competitor'))
            co, rhs, big_m = self.score(wi, state, action, competitor)
            co = dict(co)
            if len(self.worlds[wi]['choices'][state]) > 1:
                add_term(co, self.zmap[wi, state, action], -big_m)
                rhs -= big_m
            return co, rhs
        if kind == 'singleton_value':
            wi, state, action = (recipe[k] for k in ('world', 'state', 'action'))
            expr = expr_add(self.value_expression(wi, state), self.umap[wi, state, action][0], -F(1))
        elif kind == 'selector':
            wi, state = recipe['world'], recipe['state']
            expr = -F(1), {self.zmap[wi, state, a]: F(1) for a in self.worlds[wi]['choices'][state]}
        elif kind == 'aggregate_value':
            wi, state = recipe['world'], recipe['state']
            expr = self.value_expression(wi, state)
            for action in self.worlds[wi]['choices'][state]:
                expr = expr_add(expr, self.product_expression(wi, state, action), -F(1))
        elif kind == 'McCormick':
            key = recipe['world'], recipe['state'], recipe['action']
            u, lo, hi = self.umap[key]
            z, y = variable(self.zmap[key]), variable(self.ymap[key])
            facet = recipe['facet']
            if facet == 0:       # y - lo*z >= 0
                expr = expr_add(y, z, -lo)
            elif facet == 1:     # hi*z - y >= 0
                expr = expr_add(expr_scale(z, hi), y, -F(1))
            elif facet == 2:     # y - u + hi - hi*z >= 0
                expr = expr_add(expr_add(y, u, -F(1)), z, -hi)
                expr = expr[0] + hi, expr[1]
            elif facet == 3:     # u - lo + lo*z - y >= 0
                expr = expr_add(expr_add(u, z, lo), y, -F(1))
                expr = expr[0] - lo, expr[1]
            else:
                raise ValueError('exactly four McCormick facets')
        elif kind == 'l1_abs':
            j = recipe['coordinate']
            return {self.tmap[j]: F(1), j: F(recipe['delta_sign'])}, F()
        elif kind == 'l1_sum':
            return {j: -F(1) for j in self.tmap}, -self.l1hat
        else:
            raise ValueError('undeclared row kind')
        sign = recipe.get('sign', 1)
        need(sign in (-1, 1), 'opposite equality sides or one declared facet')
        expr = expr_scale(expr, F(sign))
        return expr[1], -expr[0]

    def emit(self, recipe, *, equality=False):
        coefficients, rhs = self.exact_row(recipe)
        if not coefficients:
            need(rhs <= 0 and (not equality or rhs == 0), 'constant eliminated row must be an exact tautology')
            self.work['exact_constant_rows_eliminated'] += 1
            return None
        need(all(type(i) is int and 0 <= i < len(self.variables) and type(x) is F and x != 0 for i, x in coefficients.items()),
             'bounded nonzero exact sparse coefficients')
        power = normalization_power(coefficients, rhs)
        scale = F(1, 1 << power)
        numeric_rhs = -float(rhs * scale)
        need(math.isfinite(numeric_rhs), 'finite proposal RHS')
        row_index = len(self.rows)
        self.rows.append({'recipe': recipe, 'rhs': packed(rhs), 'normalization_power': power,
                          'exact_nonzero_coefficients': len(coefficients)})
        self.rhs.append(numeric_rhs)
        for index, co in sorted(coefficients.items()):
            value = -float(co * scale)
            need(math.isfinite(value), 'finite proposal coefficient')
            self.data.append(value)
            self.indices.append(index)
            self.work['numeric_nonzero_exact_coefficients_rounded_to_zero'] += value == 0
        # The common elastic slack is added AFTER row normalization. It is a
        # proposal-only variable: -s*(Gδ+Bw)-epsilon <= -s*d, epsilon>=0.
        self.data.append(-1.0)
        self.indices.append(len(self.variables))
        self.indptr.append(len(self.data))
        self.row_histogram[recipe['kind']] += 1
        self.work['exact_rows_built'] += 1
        self.work['exact_coefficients_built'] += len(coefficients)
        need(len(self.rows) <= MAX_ROWS and len(self.data) <= MAX_NUMERIC_NONZEROS_WITH_ELASTIC, 'fixed sparse size caps')
        return row_index

    def emit_equality(self, recipe):
        for sign in (1, -1):
            self.emit({**recipe, 'sign': sign}, equality=True)

    def build(self, prior_rows):
        singleton_matrix = hashlib.sha256()
        for wi, w in enumerate(self.worlds):
            for state, choices in enumerate(w['choices']):
                if state % 64 == 0:
                    self.budget.check()
                if len(choices) == 1:
                    self.emit_equality({'kind': 'singleton_value', 'world': wi, 'state': state, 'action': choices[0]})
                else:
                    self.emit_equality({'kind': 'selector', 'world': wi, 'state': state})
                    for action in choices:
                        if (wi, state, action) in self.ymap:
                            for facet in range(4):
                                self.emit({'kind': 'McCormick', 'world': wi, 'state': state, 'action': action, 'facet': facet})
                    self.emit_equality({'kind': 'aggregate_value', 'world': wi, 'state': state})
                for action in choices:
                    for competitor in w['covers'][state]:
                        if action == competitor:
                            continue
                        recipe = {'kind': 'score', 'world': wi, 'state': state, 'action': action, 'competitor': competitor}
                        index = self.emit(recipe)
                        if len(choices) == 1:
                            co, rhs, _ = self.score(wi, state, action, competitor)
                            record = {'world_index': wi, 'world': w['id'], 'state': state, 'preferred': action,
                                      'competitor': competitor, 'rhs': packed(rhs),
                                      'h_row_sha256': sha(w['hraw'][392*state:392*(state+1)])}
                            self.singleton_records.append(record)
                            self.singleton_row_indices.append(index)
                            vec = [co.get(j, F()) for j in range(147)]
                            fv = [float(x) for x in vec]
                            need(all(exact(x) == y for x, y in zip(fv, vec)), 'same exact singleton H coefficients')
                            singleton_matrix.update(struct.pack('<147d', *fv))
        for coordinate in range(147):
            for delta_sign in (-1, 1):
                self.emit({'kind': 'l1_abs', 'coordinate': coordinate, 'delta_sign': delta_sign})
        self.emit({'kind': 'l1_sum'})
        need(self.singleton_records == prior_rows['rows'] and len(self.singleton_records) == 2730 and
             singleton_matrix.hexdigest() == prior_rows['matrix_f64le_sha256'], 'all preexisting 2730 necessary rows retained exactly')
        need(self.row_histogram['score'] == 11064 and len(self.rows) <= 24891, 'all 8334 conditional plus2730 singleton comparisons')
        need(all(v['lower'] <= v['upper'] for v in self.variables), 'no unbounded auxiliary certificate dimensions')


def outward_float(value, lower):
    answer = float(value)
    need(math.isfinite(answer), 'finite proposal bound')
    if (lower and exact(answer) > value) or (not lower and exact(answer) < value):
        answer = math.nextafter(answer, -math.inf if lower else math.inf)
    need(math.isfinite(answer) and (exact(answer) <= value if lower else exact(answer) >= value), 'outward proposal variable bound')
    return answer


def persist_system(system, out, p, protocol_sha):
    variables = [{**v, 'lower': packed(v['lower']), 'upper': packed(v['upper'])} for v in system.variables]
    manifest = {'schema': 'necessary-original-rows-and-finite-boxes-v1', 'source': p['source'],
                'protocol_sha256': protocol_sha, 'original_radius_squared': packed(system.radius),
                'coordinate_cube_radius_upper': packed(system.rhat), 'L1_radius_upper': packed(system.l1hat),
                'sqrt_upward_power': SQRT_POWER, 'variables': variables, 'rows': system.rows,
                'singleton_score_row_indices': system.singleton_row_indices,
                'exact_system': 'G*delta+B*w>=d; original exact Euclidean ball; all auxiliary boxes in variables',
                'numeric_elastic_slack_not_an_exact_system_variable': True,
                'numeric_mapping': 'Aub=-2^-e*[G B], bub=-2^-e*d; additional epsilon column -1, epsilon>=0; lambda_original=max(0,-marginal)*2^-e exactly',
                'all_multi_action_alternatives_retained': True,
                'goal_dependent_stage_A_cut_not_valid_for_a_relaxed_floor': True}
    recipe_pin = save(out/'EXACT_SYSTEM_RECIPES_PRIVATE.json.gz', manifest, compressed=True)
    numeric = {}
    for name, data, fmt in [('CSR_DATA.f64le', system.data, 'd'), ('CSR_INDICES.i32le', system.indices, 'i'),
                             ('CSR_INDPTR.i32le', system.indptr, 'i'), ('B_UB.f64le', system.rhs, 'd')]:
        raw = struct.pack('<' + fmt*len(data), *data)
        numeric[name] = save(out/name, raw, binary=True)
    shape = [len(system.rows), len(system.variables)+1]
    summary = {'exact_recipe_file': recipe_pin, 'numeric_arrays': numeric, 'numeric_shape_including_elastic': shape,
               'numeric_nnz_including_elastic': len(system.data), 'row_histogram': dict(system.row_histogram),
               'numeric_float_matrix_is_proposal_only': True}
    save(out/'SYSTEM_MANIFEST.json', summary)
    return summary


def run_lp(system, p, out, budget, work):
    """Exactly one finite LP; all raw returned arrays retained before analysis."""
    for spec in p['solver_profile']['local_primary_source_and_binary_pins']:
        read(spec)
    need(importlib.metadata.version('numpy') == '2.3.5' and importlib.metadata.version('scipy') == '1.17.0', 'same installed solver profile')
    import numpy as np
    from scipy.sparse import csr_matrix
    from scipy.optimize import linprog
    need(np.__version__ == '2.3.5', 'same NumPy import')
    m, n = len(system.rows), len(system.variables)
    a = csr_matrix((np.asarray(system.data, dtype=np.float64), np.asarray(system.indices, dtype=np.int32),
                    np.asarray(system.indptr, dtype=np.int32)), shape=(m, n+1))
    b = np.asarray(system.rhs, dtype=np.float64)
    c = np.zeros(n+1, dtype=np.float64)
    c[-1] = 1
    bounds = [(outward_float(v['lower'], True), outward_float(v['upper'], False)) for v in system.variables] + [(0.0, None)]
    bounds_pin = save(out/'NUMERIC_BOUND_PAIRS.f64le', struct.pack('<'+'d'*(2*n), *(x for pair in bounds[:-1] for x in pair)), binary=True)
    before = budget.spent()
    need(before['whole_child_CPU_seconds_so_far'] < 35 and before['phase_wall_seconds'] < 64,
         'pre-LP reserve exhausted; no call, retry or larger budget')
    need(p['solver'] == {'method': 'highs-ds', 'calls': 1, 'options': {
         'time_limit': 15.0, 'maxiter': 20000, 'presolve': True, 'disp': False,
         'primal_feasibility_tolerance': 1e-9, 'dual_feasibility_tolerance': 1e-9,
         'simplex_dual_edge_weight_strategy': 'devex', 'threads': 1, 'parallel': False}}, 'single predeclared numerical proposal')
    work['LP_calls'] += 1
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        result = linprog(c, A_ub=a, b_ub=b, bounds=bounds,
                         method=p['solver']['method'], options=p['solver']['options'])
    after = budget.spent()
    array_pins = {}
    for label, value in [('primal', result.x), ('inequality_residual', result.ineqlin.residual),
                         ('inequality_marginals', result.ineqlin.marginals), ('lower_marginals', result.lower.marginals),
                         ('upper_marginals', result.upper.marginals)]:
        if value is not None:
            array = np.asarray(value, dtype='<f8')
            array_pins[label] = {'shape': list(array.shape), 'all_finite': bool(np.isfinite(array).all()),
                                 'file': save(out/(label.upper()+'.f64le'), array.tobytes(order='C'), binary=True)}
    proposal = {'status': int(result.status), 'success': bool(result.success), 'message': str(result.message),
                'objective': finite_display(result.fun), 'iterations': int(result.nit) if result.nit is not None else None,
                'crossover_iterations': int(result.crossover_nit) if getattr(result, 'crossover_nit', None) is not None else None,
                'arrays': array_pins, 'numeric_bound_pairs': bounds_pin,
                'warnings': [{'category': type(w.message).__name__, 'message': str(w.message)} for w in captured],
                'before': before, 'after': after, 'numerical_status_is_not_an_exact_certificate': True,
                'neural_gradients_or_neural_optimizer_steps': 0, 'mathematical_LP_solver_calls': 1,
                'goal_and_sphere_unchanged_after_return': True}
    proposal_pin = save(out/'LP_PROPOSAL.json', proposal)
    budget.check()
    marg = result.ineqlin.marginals
    if marg is None or np.asarray(marg).shape != (m,) or not np.isfinite(marg).all():
        return proposal, None, proposal_pin
    return proposal, [float(x) for x in marg], proposal_pin


def exact_certificate(system, marginals, out, budget, work):
    if marginals is None:
        certificate = {'status': 'NO_COMPLETE_FINITE_MARGINAL_VECTOR', 'strict_original_ball_goal_exclusion': False,
                       'scope': 'inconclusive; no second optimizer or substituted multipliers'}
        return save(out/'EXACT_CERTIFICATE_PRIVATE.json', certificate), certificate
    need(len(marginals) == len(system.rows) and all(math.isfinite(x) for x in marginals), 'all raw dual words admitted before clipping')
    beta = F()
    aggregate = [F()] * len(system.variables)
    used, clipped, row_support = [], 0, Counter()
    for i, (marginal, record) in enumerate(zip(marginals, system.rows)):
        if i % 128 == 0:
            budget.check()
        clipped += marginal > 0
        lam = exact(max(0.0, -marginal)) * F(1, 1 << record['normalization_power'])
        if not lam:
            continue
        coefficients, rhs = system.exact_row(record['recipe'])
        need(packed(rhs) == record['rhs'] and len(coefficients) == record['exact_nonzero_coefficients'], 'original exact row recovered, not numerical matrix')
        beta += lam * rhs
        for j, value in coefficients.items():
            aggregate[j] += lam * value
        work['exact_certificate_nonzero_terms'] += len(coefficients)
        row_support[record['recipe']['kind']] += 1
        used.append({'row': i, 'lambda': packed(lam)})
    g, h = aggregate[:147], aggregate[147:]
    support = F()
    nonzero_aux = []
    for j, value in enumerate(h, 147):
        if j % 256 == 0:
            budget.check()
        if value:
            v = system.variables[j]
            part = max(value*v['lower'], value*v['upper'])
            support += part
            nonzero_aux.append({'variable': j, 'h': packed(value), 'support': packed(part)})
    t = beta - support
    g2 = sum((x*x for x in g), F())
    excluded = t > 0 and t*t > system.radius*g2
    lambda_pin = save(out/'USED_LAMBDA_PRIVATE.json.gz', {'nonzero': used, 'mapping':
                      'lambda_i=max(0,-original_returned_inequality_marginal_i)*2^(-normalization_power_i), exact dyadic product'}, compressed=True)
    certificate = {'status': 'EXACT_STRICT_ORIGINAL_BALL_EXCLUSION' if excluded else 'EXACT_CERTIFICATE_INCONCLUSIVE',
                   'scope': 'Only original16 full target L=U onM134, V0cc outside, fixed H49/B49 and original cce6 Q147 sphere; all refined N alternatives remain covered',
                   'lambda': lambda_pin, 'lambda_nonzero_count': len(used), 'raw_positive_marginals_clipped_to_zero': clipped,
                   'row_kind_support': dict(row_support), 'beta': packed(beta), 'g': [packed(x) for x in g],
                   'g_squared': packed(g2), 'auxiliary_aggregate_nonzero': nonzero_aux, 'auxiliary_box_support': packed(support),
                   't_beta_minus_box_support': packed(t), 't_squared': packed(t*t),
                   'radius_squared': packed(system.radius), 'radius_squared_times_g_squared': packed(system.radius*g2),
                   't_strictly_positive': t > 0, 'strict_original_ball_goal_exclusion': bool(excluded),
                   'linear_row_plus_aux_box_contradiction_independent_of_delta': bool(t > 0 and g2 == 0),
                   'all_auxiliary_dimensions_finitely_bounded': True,
                   'elastic_epsilon_is_absent_from_original_certificate_system': True,
                   'no_exact_dual_stationarity_assumption': True, 'no_larger_neural_ball_extrapolation': True,
                   'no_fresh_or_actual_trading_model_claim': True}
    work['exact_support_certificates'] += 1
    return save(out/'EXACT_CERTIFICATE_PRIVATE.json', certificate), certificate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, 'complete frozen protocol')
    p = json.loads(raw)
    need(p['review_status'] == 'APPROVED_FIXED_METHOD' and p['budget'] == {'cpu_seconds': 60, 'wall_seconds': 90}, 'only reviewed bounded method may execute')
    need(read(p['source']) == Path(__file__).read_bytes(), 'actual execution source identity')
    need(p['sphere_outer_approximation'] == 'OUTWARD_DYADIC_COORDINATE_CUBE_AND_FINITE_L1_AUXILIARIES_ONLY' and
         p['sqrt_power'] == SQRT_POWER and p['selection_and_search'] == 'ONE_GLOBAL_LP_NO_BRANCH_OR_ADAPTIVE_CUT', 'one fixed numerical arm')
    out = Path(p['output'])
    out.mkdir(parents=True, exist_ok=False)
    budget, work = Budget(), Counter()
    work.update({k: 0 for k in ('LP_calls', 'new_model_forwards', 'new_hidden_forwards', 'new_RN_replays',
                               'new_policy_DP', 'new_upper_DP', 'new_parameter_candidates', 'neural_backward',
                               'neural_optimizer_steps', 'new_worlds', 'new_branch_nodes')})
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed global wall limit')))
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed global CPU limit')))
    signal.setitimer(signal.ITIMER_REAL, 88)
    resource.setrlimit(resource.RLIMIT_CPU, (59, 60))
    try:
        save(out/'CLAIM.json', {'source': p['source'], 'protocol_sha256': args.protocol_sha256,
             'one_scientific_owner_no_retry': True, 'method': 'shared-value necessary LP followed by exact original-ball certificate',
             'no_fresh128_fitting': True, 'stage_A_goal_dependent_cut': p['stage_A_result']})
        worlds, q0, radius, geometry, prior_rows, base = admit(p, work, budget)
        system = System(worlds, q0, radius, geometry, work, budget)
        system.build(prior_rows)
        system_pin = persist_system(system, out, p, args.protocol_sha256)
        budget.check()
        proposal, marginals, proposal_pin = run_lp(system, p, out, budget, work)
        cert_pin, certificate = exact_certificate(system, marginals, out, budget, work)
        budget.check()
        result = {'status': 'COMPLETE_ONE_LP_EXACT_SUPPORT_ANALYSIS', 'source': p['source'],
                  'protocol_sha256': args.protocol_sha256, 'anchor': ANCHOR, 'floor_model': CURRENT,
                  'stage_A_result': p['stage_A_result'], 'exact_rational_U_C_L_not_F64_DP_outputs': True,
                  'fixed_original_goal': 'L=U on originalM134, original V0cc outside, fixedH49/B49 and original q0/R0',
                  'system': system_pin, 'proposal': proposal_pin, 'numeric_bound_pairs': proposal['numeric_bound_pairs'],
                  'variables_excluding_elastic': len(system.variables),
                  'original_rows': len(system.rows), 'numeric_nnz_including_elastic': len(system.data),
                  'row_histogram': dict(system.row_histogram), 'solver_status': proposal['status'],
                  'solver_success': proposal['success'], 'numerical_elastic_objective': proposal['objective'],
                  'exact_certificate': cert_pin,
                  'strict_original_ball_goal_exclusion': certificate['strict_original_ball_goal_exclusion'],
                  'no_certificate_is_inconclusive_not_feasible_model': True,
                  'all_original16_adaptive_dev': True, 'work': dict(work), 'phase_cost_before_final_write': budget.spent(),
                  'limits': ['Necessary McCormick/score OUTER and ball polyhedral outer approximation; never a neural optimizer.',
                             'Only the exact original-row nonnegative-lambda support/Cauchy check can prove exclusion.',
                             'Fractional values/selectors or LP optimal status do not establish a realizable policy or checkpoint.',
                             'Goal-dependent WAIT and N restrictions cannot be reused for a relaxed target.',
                             'No larger-ball, fresh-world, real-trading or deployment conclusion.']}
        save(out/'RESULT.json', result)
        budget.check()
        print(json.dumps({'status': result['status'], 'solver_status': result['solver_status'],
                          'strict_original_ball_goal_exclusion': result['strict_original_ball_goal_exclusion'],
                          'variables': len(system.variables), 'rows': len(system.rows), 'work': dict(work)}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'FAILURE.json', {'type': type(error).__name__, 'message': str(error), 'work': dict(work),
                                  'no_retry': True, 'partial_certificate_does_not_turn_failed_run_into_complete_success': True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'COMPLETE_COST.json', {**budget.spent(), 'source': p['source'],
             'protocol_sha256': args.protocol_sha256, 'work': dict(work)})


if __name__ == '__main__':
    main()
