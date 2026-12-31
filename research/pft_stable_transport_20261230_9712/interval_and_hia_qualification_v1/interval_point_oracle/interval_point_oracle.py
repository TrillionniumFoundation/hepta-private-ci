"""Logical partitioned binary64 interval oracle; conditional numeric enclosure."""
from fractions import Fraction as F
import re
import time
import numpy as np
from interval_arithmetic import (Ledger, FloatIntervals, Interval, ProtocolError, LimitError,
                                 dump, load, qout, qin, iout, iin, record_bytes)


def operation(name):
    def decorate(method):
        def wrapped(self, *args, **kwargs):
            self.a.inc(name + '_attempted')
            try: result = method(self, *args, **kwargs)
            except BaseException as error:
                self.trace.update(status='failed', completed=False, failure_stage=name,
                                  error_type=type(error).__name__, error=str(error))
                raise
            self.a.inc(name + '_completed')
            return result
        return wrapped
    return decorate


class IntervalPointOracle:
    def __init__(self, G, columns, ownership, context, *, limits=None, trace=None):
        if trace is not None and (type(trace) is not dict or trace):
            raise ValueError('trace must be an empty ordinary dict')
        self.trace = {} if trace is None else trace
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            self.a = Ledger(self.trace, limits)
            self.f = FloatIntervals(self.a)
            a, f = self.a, self.f
            a.need(type(context) is str and re.fullmatch('[0-9a-f]{64}', context) is not None, 'context identity')
            self.context = context
            self.G = self._gram(G)
            g = self.G
            self.g = tuple(tuple(f.from_q(x) for x in row) for row in g)
            self.two = f.box(2.0, 2.0)
            a.need(type(columns) in (list, tuple) and 1 <= len(columns) <= a.caps['columns'], 'column cap')
            prepared, w2s, raw_count = [], [], 0
            for j, col in enumerate(columns):
                a.inc('columns_prepared_attempted')
                a.need(type(col) in (list, tuple) and len(col) == 3, 'column roster')
                index, w, lines = col
                a.need(type(index) is int and index == j, 'consecutive unique column indices')
                w = a.check(w)
                a.need(type(lines) in (list, tuple), 'line collection')
                raw_count += len(lines)
                self.trace['raw_input_lines_observed'] = raw_count
                if raw_count > a.caps['input_lines']: raise LimitError('input line cap')
                exact_lines = [(F(0), F(0))]
                for line in lines:
                    a.inc('input_lines_attempted')
                    a.need(type(line) in (list, tuple) and len(line) == 2, 'affine line shape')
                    exact_lines.append(tuple(a.check(x) for x in line))
                    a.inc('input_lines_completed')
                ell = tuple(a.div(a.sub(F(0), a.mul(w, g[i][2])), g[2][2]) for i in (0, 1))
                exact_lines.append(ell)
                w2 = a.sq(w)
                w2s.append(w2)
                prepared.append((j, f.from_q(w), f.from_q(w2),
                                 tuple((f.from_q(alpha), f.from_q(beta)) for alpha, beta in exact_lines)))
                a.inc('columns_prepared_completed')
            self.c = a.total(w2s)
            a.need(self.c > 0, 'positive c required')
            self.ownership = self._ownership(ownership, len(prepared))
            self.data = {}
            for worker, indices in self.ownership.items():
                self.data[worker] = self._prepare_worker(worker, indices, prepared)
            self.trace.update(status='ready', preparation_completed=True,
                              initial_distribution_scope='actual serialized logical inputs; no physical transfer',
                              physical_network_measured=False)
        except BaseException as error:
            self.trace.update(status='failed', completed=False, failure_stage='preparation',
                              error_type=type(error).__name__, error=str(error))
            raise
        finally:
            self.trace['preparation_wall_s'] = time.perf_counter() - wall
            self.trace['preparation_cpu_s'] = time.process_time() - cpu

    def _gram(self, G):
        a = self.a
        a.need(type(G) in (list, tuple) and len(G) == 3 and
               all(type(r) in (list, tuple) and len(r) == 3 for r in G), 'Gram shape')
        g = tuple(tuple(a.check(x) for x in row) for row in G)
        a.need(all(g[i][j] == g[j][i] for i in range(3) for j in range(3)), 'Gram symmetry')
        minors = [g[i][i] for i in range(3)]
        minors += [a.sub(a.mul(g[i][i], g[j][j]), a.sq(g[i][j])) for i, j in ((0,1),(0,2),(1,2))]
        det = a.add(a.sub(a.mul(g[0][0], a.sub(a.mul(g[1][1], g[2][2]), a.mul(g[1][2], g[2][1]))),
                          a.mul(g[0][1], a.sub(a.mul(g[1][0], g[2][2]), a.mul(g[1][2], g[2][0])))),
                    a.mul(g[0][2], a.sub(a.mul(g[1][0], g[2][1]), a.mul(g[1][1], g[2][0]))))
        minors.append(det)
        for x in minors: a.need(x >= 0, 'negative Gram principal minor')
        a.need(g[2][2] > 0, 'positive v norm required')
        return g

    def _ownership(self, ownership, n):
        a = self.a
        a.need(type(ownership) is dict and 1 <= len(ownership) <= a.caps['workers'], 'worker cap')
        seen, out = set(), {}
        for worker, indices in ownership.items():
            a.need(type(worker) is str and re.fullmatch('[A-Za-z0-9_.-]{1,64}', worker) is not None, 'worker identity')
            a.need(type(indices) in (list, tuple) and len(indices) > 0, 'nonempty worker partition')
            local = []
            for j in indices:
                a.need(type(j) is int and 0 <= j < n and j not in seen, 'invalid or duplicate ownership')
                seen.add(j)
                local.append(j)
            out[worker] = tuple(sorted(local))
        a.need(seen == set(range(n)), 'incomplete ownership')
        return {k: out[k] for k in sorted(out)}


    def _prepare_worker(self, worker, indices, prepared):
        a, f = self.a, self.f
        a.inc('initial_packets_attempted')
        local, alphas, betas, ws, w2s, wire = [], [], [], [], [], []
        for k, j in enumerate(indices):
            _, w, w2, lines = prepared[j]
            ws.append(w)
            w2s.append(w2)
            wire_lines = []
            for alpha, beta in lines:
                local.append(k)
                alphas.append(alpha)
                betas.append(beta)
                wire_lines.append([iout(alpha, a), iout(beta, a)])
            wire.append(dict(index=j, w=iout(w, a), w2=iout(w2, a), lines=wire_lines))
        packet = dump(dict(schema='hepta.interval-point.initial.v1', context=self.context, worker=worker,
                           gram=[[iout(z, a) for z in row] for row in self.g], columns=wire))
        a.inc('initial_serialized_bytes', len(packet))
        if a.work['initial_serialized_bytes'] > a.caps['initial_bytes']:
            raise LimitError('initial serialized input cap')
        self.trace['initial_distribution'].append(dict(worker=worker, **record_bytes(packet)))
        a.inc('initial_packets_completed')
        data = dict(indices=indices, line_columns=np.asarray(local, dtype=np.int64),
                    alpha=f.array(alphas), beta=f.array(betas), w=f.array(ws), w2=f.array(w2s))
        data['line_columns'].setflags(write=False)
        for key in ('alpha', 'beta', 'w', 'w2'):
            data[key].lo.setflags(write=False)
            data[key].hi.setflags(write=False)
        return data

    @operation('column_queries')
    def column_bounds(self, u, worker):
        a, f, g = self.a, self.f, self.g
        a.need(worker in self.data, 'unknown worker')
        u = a.check(u)
        a.need(0 < u <= 1, 'query domain')
        x = f.from_q(u)
        data = self.data[worker]
        w, w2 = data['w'], data['w2']
        a.inc('column_values_attempted', len(data['indices']))
        a.inc('affine_values_attempted', len(data['line_columns']))
        q = f.nonnegative(f.add(f.add(g[0][0], f.mul(self.two, f.mul(x, g[0][1]))),
                                f.mul(f.square(x), g[1][1])))
        d = f.add(g[0][2], f.mul(x, g[1][2]))
        aq = f.add(g[0][1], f.mul(x, g[1][1]))
        values = f.add(data['alpha'], f.mul(data['beta'], x))
        n, ids = len(data['indices']), data['line_columns']
        klo, khi = np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)
        np.maximum.at(klo, ids, values.lo)
        np.maximum.at(khi, ids, values.hi)
        kappa = f.box(klo, khi)
        active = values.hi >= klo[ids]
        maximum = np.finfo(np.float64).max
        slope_lo, slope_hi = np.full(n, maximum), np.full(n, -maximum)
        np.minimum.at(slope_lo, ids[active], data['beta'].lo[active])
        np.maximum.at(slope_hi, ids[active], data['beta'].hi[active])
        slope = f.box(slope_lo, slope_hi)
        wd = f.mul(w, d)
        energy = f.nonnegative(f.add(f.add(f.mul(w2, q), f.mul(self.two, f.mul(wd, kappa))),
                                     f.mul(g[2][2], f.square(kappa))))
        base = f.mul(self.two, f.add(f.mul(w2, aq), f.mul(f.mul(w, g[1][2]), kappa)))
        multiplier = f.nonnegative(f.mul(self.two, f.add(wd, f.mul(g[2][2], kappa))))
        derivative = f.add(base, f.mul(multiplier, slope))
        a.inc('column_values_completed', n)
        a.inc('affine_values_completed', len(ids))
        return dict(q=q, d=d, aq=aq, line_values=values, kappa=kappa, slope=slope,
                    energy=energy, base=base, multiplier=multiplier, derivative=derivative,
                    possible_active=active)

    def _header(self, obj, schema, roster):
        a = self.a
        a.need(set(obj) == roster and obj['schema'] == schema, 'message schema/roster')
        a.need(obj['context'] == self.context, 'context mismatch')
        r = obj['round']
        a.need(type(r) is int and 0 <= r <= a.caps['rounds'], 'round identity')
        u = qin(obj['u'], a)
        a.need(0 < u <= 1, 'query domain')
        return u, r

    @operation('query_encode')
    def encode_query(self, u, round_number):
        a = self.a
        u = a.check(u)
        a.need(0 < u <= 1 and type(round_number) is int and 0 <= round_number <= a.caps['rounds'], 'query identity')
        raw = dump(dict(schema='hepta.interval-point.query.v1', context=self.context,
                        round=round_number, u=qout(u, a)))
        a.need(len(raw) <= a.caps['message_bytes'], 'query byte cap')
        return raw

    @operation('query_decode')
    def decode_query(self, raw):
        return self._header(load(raw, self.a), 'hepta.interval-point.query.v1',
                            {'schema', 'context', 'round', 'u'})

    @operation('worker_replies')
    def worker_reply(self, worker, query):
        a, f = self.a, self.f
        u, r = self.decode_query(query)
        stages = self.column_bounds(u, worker)
        energy = f.nonnegative(f.total(stages['energy']))
        derivative = f.total(stages['derivative'])
        body = dict(schema='hepta.interval-point.reply.v1', context=self.context, round=r,
                    u=qout(u, a), worker=worker, energy=iout(energy, a),
                    left=iout(derivative, a), right=None if u == 1 else iout(derivative, a))
        raw = dump(body)
        a.inc('response_serialized_bytes', len(raw))
        a.need(len(raw) <= a.caps['message_bytes'], 'response byte cap')
        a.inc('response_payload_bytes', len(raw))
        self.trace['responses'].append(dict(worker=worker, round=r, **record_bytes(raw)))
        return raw


    @operation('reply_decode')
    def decode_reply(self, raw, query):
        a = self.a
        if type(raw) is bytes:
            a.inc('response_bytes_received', len(raw))
            self.trace['received_responses'].append(record_bytes(raw))
        obj = load(raw, a)
        u, r = self._header(obj, 'hepta.interval-point.reply.v1',
                            {'schema', 'context', 'round', 'u', 'worker', 'energy', 'left', 'right'})
        a.need((u, r) == self.decode_query(query), 'reply query mismatch')
        worker = obj['worker']
        a.need(type(worker) is str and worker in self.ownership, 'unknown reply worker')
        energy, left = iin(obj['energy'], a), iin(obj['left'], a)
        a.need(energy[0] >= 0, 'negative worker energy lower bound')
        if u == 1:
            a.need(obj['right'] is None, 'endpoint right derivative must be null')
            right = None
        else:
            right = iin(obj['right'], a)
            a.need(left[0] <= right[1], 'incompatible one-sided derivative ranges')
        return worker, energy, left, right

    @operation('aggregate')
    def aggregate(self, query, replies):
        a = self.a
        u, _ = self.decode_query(query)
        a.need(type(replies) in (list, tuple) and len(replies) == len(self.ownership), 'complete reply count')
        values = {}
        for raw in replies:
            worker, energy, left, right = self.decode_reply(raw, query)
            a.need(worker not in values, 'duplicate reply worker')
            values[worker] = (energy, left, right)
        a.need(set(values) == set(self.ownership), 'complete reply identities')
        head = a.mul(self.c, a.sq(a.sub(a.div(F(1), u), F(1))))
        head_d = a.div(a.mul(F(2), a.mul(self.c, a.sub(u, F(1)))), a.mul(a.sq(u), u))
        energy = tuple(a.add(head, a.total(values[k][0][s] for k in sorted(values))) for s in (0, 1))
        left = tuple(a.add(head_d, a.total(values[k][1][s] for k in sorted(values))) for s in (0, 1))
        right = None if u == 1 else tuple(a.add(head_d, a.total(values[k][2][s] for k in sorted(values))) for s in (0, 1))
        a.need(0 <= energy[0] <= energy[1] and left[0] <= left[1], 'aggregate interval consistency')
        if right is not None:
            a.need(right[0] <= right[1] and left[0] <= right[1], 'aggregate derivative consistency')
        return dict(u=u, energy=energy, left=left, right=right)

    @operation('queries')
    def query(self, u, round_number):
        a = self.a
        raw = self.encode_query(u, round_number)
        a.inc('logical_query_broadcast_bytes', len(raw) * len(self.ownership))
        self.trace['queries'].append(dict(round=round_number, recipients=len(self.ownership),
                                         bytes_per_recipient=len(raw), sha256=record_bytes(raw)['sha256']))
        replies = [self.worker_reply(k, raw) for k in self.ownership]
        return self.aggregate(raw, replies)
