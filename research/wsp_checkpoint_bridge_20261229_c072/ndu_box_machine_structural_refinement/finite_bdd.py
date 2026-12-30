"""Bounded ROBDD over a sound, deliberately over-approximate order model."""
from smt_ast import BOOL, Unsupported, require


class BDD:
    def __init__(self, check_time, maximum_nodes=100000, maximum_cache=500000):
        self.check_time = check_time
        self.maximum_nodes, self.maximum_cache = maximum_nodes, maximum_cache
        self.nodes = [None, None]  # The only terminals are false and true.
        self.unique, self.cache, self.neg_cache = {}, {}, {0: 1, 1: 0}
        self.variables = set()

    def top(self, node):
        return self.nodes[node][0] if node > 1 else None

    def make(self, variable, low, high):
        self.check_time()
        if low == high:
            return low
        require(all(x <= 1 or self.top(x) > variable for x in (low, high)), "ROBDD ordering invariant")
        key = (variable, low, high)
        if key not in self.unique:
            require(len(self.nodes) < self.maximum_nodes, "ROBDD node cap exceeded")
            self.unique[key] = len(self.nodes)
            self.nodes.append(key)
        return self.unique[key]

    def variable(self, key):
        self.variables.add(key)
        return self.make(key, 0, 1)

    def neg(self, node):
        self.check_time()
        if node in self.neg_cache:
            return self.neg_cache[node]
        key, low, high = self.nodes[node]
        result = self.make(key, self.neg(low), self.neg(high))
        self.neg_cache[node] = result
        self.neg_cache[result] = node
        return result

    def apply(self, operation, left, right):
        self.check_time()
        require(operation in {"and", "or", "xor"}, "unsupported ROBDD operation")
        if left > right:
            left, right = right, left
        if operation == "and":
            if left == 0:
                return 0
            if left == 1 or left == right:
                return right
        elif operation == "or":
            if left == 0 or left == right:
                return right
            if left == 1:
                return 1
        else:
            if left == right:
                return 0
            if left == 0:
                return right
            if left == 1:
                return self.neg(right)
        key = (operation, left, right)
        if key in self.cache:
            return self.cache[key]
        require(len(self.cache) < self.maximum_cache, "ROBDD apply-cache cap exceeded")
        variable = min(x for x in (self.top(left), self.top(right)) if x is not None)
        ll, lh = self.nodes[left][1:] if self.top(left) == variable else (left, left)
        rl, rh = self.nodes[right][1:] if self.top(right) == variable else (right, right)
        result = self.make(variable, self.apply(operation, ll, rl), self.apply(operation, lh, rh))
        require(len(self.cache) < self.maximum_cache, "ROBDD apply-cache cap exceeded on insertion")
        self.cache[key] = result
        return result

    def fold(self, operation, values):
        result = 1 if operation == "and" else 0
        for value in values:
            result = self.apply(operation, result, value)
        return result

    def ite(self, condition, yes, no):
        if yes == no:
            return yes
        if condition == 0:
            return no
        if condition == 1:
            return yes
        return self.apply("or", self.apply("and", condition, yes),
                          self.apply("and", self.neg(condition), no))


class Logic:
    def __init__(self, dag, bdd):
        self.dag, self.bdd = dag, bdd
        self.boolean_cache, self.equality_cache, self.order_cache = {}, {}, {}
        self.order_pairs = set()

    def pair(self, a, b):
        d = self.dag
        require(a != b and d.sort(a) == d.sort(b) and d.sort(a)[0] == "bv", "order-pair sorts")
        low, high = sorted((a, b))
        pair = (d.sort(a)[1], low, high)
        self.order_pairs.add(pair)
        equal = self.bdd.variable((*pair, 0))
        less_choice = self.bdd.variable((*pair, 1))
        # eq is the equal state; under !eq, less_choice distinguishes < and >.
        # Across distinct term pairs no consistency/transitivity is assumed.
        return equal, less_choice, a == low

    def boolean(self, node):
        self.dag.check_time()
        if node in self.boolean_cache:
            return self.boolean_cache[node]
        d, b = self.dag, self.bdd
        require(d.sort(node) == BOOL, "expected Boolean expression")
        op, _, args, data = d.nodes[node]
        if op == "const":
            result = data
        elif op == "not":
            result = b.neg(self.boolean(args[0]))
        elif op in {"and", "or"}:
            result = b.fold(op, (self.boolean(x) for x in args))
        elif op == "ite":
            result = b.ite(*(self.boolean(x) for x in args))
        elif op in {"=", "distinct"}:
            result = self.equal(*args)
            if op == "distinct":
                result = b.neg(result)
        elif op == "bvule":
            result = self.leq(*args)
        elif op == "bvuge":
            result = self.leq(*args[::-1])
        else:
            raise Unsupported("unsupported Boolean abstraction operator: " + op)
        require(len(self.boolean_cache) < 500000, "Boolean abstraction cache cap")
        self.boolean_cache[node] = result
        return result

    def equal(self, a, b):
        self.dag.check_time()
        if a > b:
            a, b = b, a
        key = (a, b)
        if key in self.equality_cache:
            return self.equality_cache[key]
        d, dd = self.dag, self.bdd
        require(d.sort(a) == d.sort(b), "equality abstraction sort")
        if a == b:
            result = 1
        elif d.sort(a) == BOOL:
            result = dd.neg(dd.apply("xor", self.boolean(a), self.boolean(b)))
        elif d.op(a) == "ite":
            c, yes, no = d.args(a)
            result = dd.ite(self.boolean(c), self.equal(yes, b), self.equal(no, b))
        elif d.op(b) == "ite":
            c, yes, no = d.args(b)
            result = dd.ite(self.boolean(c), self.equal(a, yes), self.equal(a, no))
        elif d.literal(a) is not None and d.literal(b) is not None:
            result = int(d.literal(a) == d.literal(b))
        elif d.sort(a)[0] == "bv":
            result = self.pair(a, b)[0]
        else:
            raise Unsupported("nonidentical residual caller arrays are unsupported")
        require(len(self.equality_cache) < 500000, "equality abstraction cache cap")
        self.equality_cache[key] = result
        return result

    def leq(self, a, b):
        self.dag.check_time()
        key = (a, b)
        if key in self.order_cache:
            return self.order_cache[key]
        d, dd = self.dag, self.bdd
        require(d.sort(a) == d.sort(b) and d.sort(a)[0] == "bv", "unsigned order abstraction sort")
        if a == b:
            result = 1
        elif d.op(a) == "ite":
            c, yes, no = d.args(a)
            result = dd.ite(self.boolean(c), self.leq(yes, b), self.leq(no, b))
        elif d.op(b) == "ite":
            c, yes, no = d.args(b)
            result = dd.ite(self.boolean(c), self.leq(a, yes), self.leq(a, no))
        elif d.literal(a) is not None and d.literal(b) is not None:
            result = int(d.literal(a) <= d.literal(b))
        else:
            eq, choice, forward = self.pair(a, b)
            result = dd.apply("or", eq, choice if forward else dd.neg(choice))
        require(len(self.order_cache) < 500000, "order abstraction cache cap")
        self.order_cache[key] = result
        return result

    def statistics(self):
        return {"ROBDD_nodes_including_terminals": len(self.bdd.nodes),
                "ROBDD_variables": len(self.bdd.variables),
                "ROBDD_apply_cache_entries": len(self.bdd.cache),
                "order_term_pairs": len(self.order_pairs),
                "cross_pair_consistency_assumptions": 0,
                "arithmetic_bit_blasting": False,
                "multiplications_evaluated": 0}
