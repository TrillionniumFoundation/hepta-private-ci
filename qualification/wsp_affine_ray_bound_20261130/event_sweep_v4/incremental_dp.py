"""Conditional incremental replay of the original ordered binary64 upper DP.

No graph/model authentication or initial full-DP replay occurs here. The caller
must bind parent_values to the complete original graph and allowed mask.
"""
import heapq
import math
import struct
from types import MappingProxyType
import ordered_dp as D

MAX_NODES = 20000
MAX_EDGES = 200000


def word(value):
    return struct.pack('<d', value).hex()


def index(value, n):
    if type(value) is not int or not 0 <= value < n:
        raise ValueError('bounded integer state index')
    return value


def mask(value, legal):
    if (not isinstance(value, (list, tuple)) or len(value) != 6
            or any(type(x) is not bool for x in value) or not any(value)
            or any(x and not legal[a] for a, x in enumerate(value))):
        raise ValueError('nonempty bool6 subset of legal actions')
    return tuple(value)


def finite(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError('finite original Python binary64 word')
    return value


class Engine:
    """Stateful pure DP kernel; only a successful apply restores usability.

    Validation rejects before mutation. Once mask mutation starts, any exception
    invalidates the engine permanently and last_attempt retains completed deltas.
    Initial parent_values are a conditional premise, never caller-created proof.
    """
    def __init__(self, graph, allowed, parent_values, work, budget=lambda: None):
        self._work, self._budget = work, budget
        self._usable = False
        self.last_attempt = None
        D.charge(work, 'incremental_graph_validation_attempts'); budget()
        n = len(graph['states'])
        if not 0 < n <= MAX_NODES:
            raise ValueError('bounded nonempty complete graph')
        order = tuple(graph['order'])
        if (len(order) != n or any(type(x) is not int for x in order)
                or set(order) != set(range(n))):
            raise ValueError('complete topological permutation')
        initial = index(graph['initial'], n)
        rank = [0] * n
        for position, node in enumerate(order):
            rank[node] = position
        if any(len(graph[key]) != n for key in ('masks', 'terminal', 'edges')):
            raise ValueError('complete graph fields')
        legal, terminal, edges = [], [], []
        predecessors = [set() for _ in range(n)]
        edge_count = 0
        for node in range(n):
            budget()
            legal.append(mask(graph['masks'][node], (True,) * 6))
            if len(graph['terminal'][node]) != 6 or len(graph['edges'][node]) != 3:
                raise ValueError('complete six terminal and three continuation slots')
            terminal.append(tuple(finite(x) for x in graph['terminal'][node]))
            actions = []
            for action, outgoing in enumerate(graph['edges'][node], 1):
                row = []
                for edge in outgoing:
                    budget(); edge_count += 1
                    D.charge(work, 'incremental_graph_edges_attempted')
                    if edge_count > MAX_EDGES or len(edge) != 3:
                        raise ValueError('bounded complete transition triples')
                    probability, after, fee = edge
                    probability, fee = finite(probability), finite(fee)
                    after = index(after, n)
                    if probability < 0 or rank[after] <= rank[node]:
                        raise ValueError('nonnegative probabilities and strictly forward edges')
                    row.append((probability, after, fee))
                    if legal[node][action] and probability != 0.:
                        predecessors[after].add(node)
                        D.charge(work, 'incremental_legal_nonzero_edges_indexed')
                actions.append(tuple(row))
            edges.append(tuple(actions))
        if len(allowed) != n or len(parent_values) != n:
            raise ValueError('complete parent masks and value words')
        self._allowed = [mask(row, legal[i]) for i, row in enumerate(allowed)]
        self._values = [finite(x) for x in parent_values]
        # Arithmetic-relevant graph fields are immutable private copies. The
        # semantic state bodies are unused by action_value/upper and not attested.
        self._graph = MappingProxyType(dict(states=tuple(range(n)), order=order,
            initial=initial, masks=tuple(legal), terminal=tuple(terminal), edges=tuple(edges)))
        self._rank = tuple(rank)
        self._predecessors = tuple(tuple(sorted(row)) for row in predecessors)
        self._initial = initial
        self._n = n
        budget(); D.charge(work, 'incremental_graph_validations_completed')
        self._usable = True

    @property
    def usable(self):
        return self._usable

    def _check_usable(self):
        if not self._usable:
            raise RuntimeError('partial or refused engine cannot certify another state')

    def initial_word(self):
        self._check_usable()
        return word(self._values[self._initial])

    def initial_value(self):
        self._check_usable()
        return self._values[self._initial]

    def snapshot_values(self):
        self._check_usable()
        return tuple(self._values)

    def snapshot_allowed(self):
        self._check_usable()
        return tuple(self._allowed)

    def apply(self, changes):
        self._check_usable()
        D.charge(self._work, 'incremental_apply_attempts')
        record = dict(complete=False, state_may_be_partial=False, mask_changes=[],
            value_changes=[], touched_nodes=0, recomputed_nodes=0,
            source_authenticated=False, initial_parent_DP_authenticated=False)
        self.last_attempt = record
        try:
            self._budget()
            if not isinstance(changes, (list, tuple)) or len(changes) > self._n:
                raise ValueError('bounded complete simultaneous mask changes')
            staged, seen = [], set()
            for change in changes:
                self._budget()
                if not isinstance(change, (list, tuple)) or len(change) != 2:
                    raise ValueError('node and complete bool6 replacement')
                node = index(change[0], self._n)
                if node in seen:
                    raise ValueError('duplicate changed node')
                seen.add(node)
                row = mask(change[1], self._graph['masks'][node])
                if row != self._allowed[node]:
                    staged.append((node, row))
            self._budget()
        except BaseException as exc:
            record['error_type'] = type(exc).__name__
            raise

        self._usable = False
        record['state_may_be_partial'] = True
        queue, queued, completed, touched = [], set(), set(), set()

        def schedule(node):
            if node in completed:
                raise ArithmeticError('forward-order incremental invariant')
            if node not in queued:
                heapq.heappush(queue, (-self._rank[node], node)); queued.add(node)
                touched.add(node); record['touched_nodes'] = len(touched)
                D.charge(self._work, 'incremental_queue_pushes_completed')

        try:
            # Apply every replacement before evaluating any node. Adjacent cells
            # may add and remove actions; no mask monotonicity is assumed.
            for node, row in staged:
                record['mask_changes'].append((node, self._allowed[node], row))
                self._allowed[node] = row
                D.charge(self._work, 'incremental_mask_updates_completed')
            for node, _ in staged:
                schedule(node)
            while queue:
                self._budget()
                _, node = heapq.heappop(queue); queued.remove(node)
                if node in completed:
                    raise ArithmeticError('a node cannot be recomputed twice')
                D.charge(self._work, 'incremental_nodes_recompute_attempts')
                candidates = [(D.action_value(self._graph, node, a, self._values,
                               self._work, self._budget), a)
                              for a, allowed in enumerate(self._allowed[node]) if allowed]
                value, _ = max(candidates, key=lambda item: (item[0], -item[1]))
                D.charge(self._work, 'incremental_nodes_recomputed')
                record['recomputed_nodes'] += 1
                completed.add(node)
                previous_word, new_word = word(self._values[node]), word(value)
                if previous_word != new_word:
                    self._values[node] = value
                    record['value_changes'].append((node, previous_word, new_word))
                    D.charge(self._work, 'incremental_value_words_changed')
                    for predecessor in self._predecessors[node]:
                        self._budget(); schedule(predecessor)
            self._budget()
            D.charge(self._work, 'incremental_apply_completed')
            record.update(complete=True, state_may_be_partial=False,
                          initial_word=word(self._values[self._initial]))
            self._usable = True
            return record
        except BaseException as exc:
            record['error_type'] = type(exc).__name__
            raise
