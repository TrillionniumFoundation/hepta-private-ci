"""Finite, typed equivalences only; arithmetic terms remain opaque."""
from smt_ast import BOOL, require


class Normalizer:
    def __init__(self, dag):
        self.dag, self.memo, self.trace = dag, {}, []

    def join(self, op, values):
        values = tuple(values)
        if not values:
            return self.dag.const(op == "and")
        return values[0] if len(values) == 1 else self.dag.make(op, values)

    def note(self, rule, source, target):
        if source != target:
            require(len(self.trace) < 32768, "rewrite trace cap")
            self.trace.append({"rule": rule, "source": source, "target": target})
        return target

    def high_zero(self, node):
        d = self.dag
        if d.op(node) != "=":
            return None
        a, b = d.args(node)
        if d.literal(a) == 0:
            a, b = b, a
        if d.literal(b) != 0 or d.op(a) != "extract":
            return None
        word, = d.args(a)
        high, low = d.nodes[a][3]
        if high == d.sort(word)[1] - 1 and low > 0:
            return word, low
        return None

    def low_operand(self, node, word, cut):
        d = self.dag
        return (d.op(node) == "extract" and d.args(node) == (word,)
                and d.nodes[node][3] == (cut - 1, 0))

    def low_bound(self, node, word, cut, direction):
        d = self.dag
        if d.op(node) == "bvule":
            a, b = d.args(node)
            low, constant = (a, b) if direction == "le" else (b, a)
            if self.low_operand(low, word, cut) and d.literal(constant) is not None:
                return d.literal(constant)
        if d.op(node) == "=":
            a, b = d.args(node)
            for low, constant in ((a, b), (b, a)):
                endpoint = 0 if direction == "le" else (1 << cut) - 1
                if self.low_operand(low, word, cut) and d.literal(constant) == endpoint:
                    return endpoint
        return None

    def lexicographic(self, node):
        d = self.dag
        op, args = d.op(node), d.args(node)
        if op not in {"and", "or"} or len(args) != 2:
            return None
        for i in (0, 1):
            hi, lo = args[i], args[1 - i]
            if op == "or":
                if d.op(hi) != "not":
                    continue
                hi, = d.args(hi)
            info = self.high_zero(hi)
            if info is None:
                continue
            word, cut = info
            bound = self.low_bound(lo, word, cut, "le" if op == "and" else "ge")
            if bound is None:
                continue
            constant = d.const(bound, d.sort(word)[1])
            pair = (word, constant) if op == "and" else (constant, word)
            return d.make("bvule", pair)
        return None

    def ff_fe_boolean(self, node, width):
        d = self.dag
        maximum = (1 << width) - 1
        if d.sort(node) != ("bv", width):
            return None
        if d.op(node) == "ite":
            c, a, b = d.args(node)
            if (d.literal(a), d.literal(b)) == (maximum, maximum - 1):
                return c
            if (d.literal(a), d.literal(b)) == (maximum - 1, maximum):
                return d.make("not", (c,))
        if d.op(node) == "bvor":
            values = [self.ff_fe_boolean(x, width) for x in d.args(node)]
            if all(x is not None for x in values):
                return self.join("or", values)
        return None

    def encoded_domain(self, node):
        d = self.dag
        if d.op(node) != "=":
            return None
        a, b = d.args(node)
        if d.literal(a) == 0:
            a, b = b, a
        if d.literal(b) != 0 or d.op(a) != "bvnot":
            return None
        value, = d.args(a)
        return self.ff_fe_boolean(value, d.sort(value)[1])

    def norm(self, node):
        self.dag.check_time()
        if node in self.memo:
            return self.memo[node]
        d = self.dag
        if d.op(node) in {"const", "var"}:
            self.memo[node] = node
            return node
        # Compound high/low patterns must precede isolated-extract rewrites.
        for rule, candidate in (("UNSIGNED_HIGH_LOW_ORDER", self.lexicographic(node)),
                                ("ALL_ONES_MINUS_ONE_DOMAIN_ENCODING", self.encoded_domain(node))):
            if candidate is not None:
                result = self.note(rule, node, self.norm(candidate))
                self.memo[node] = result
                return result
        op, sort, args, data = d.nodes[node]
        current = d.make(op, tuple(self.norm(x) for x in args), data=data, sort=sort)
        result = self.simplify(current)
        self.memo[node] = result
        return result

    def simplify(self, node):
        d = self.dag
        op, sort, args, _ = d.nodes[node]
        if op == "not":
            child, = args
            if d.literal(child) is not None:
                return self.note("BOOLEAN_CONSTANT", node, d.const(not d.literal(child)))
            if d.op(child) == "not":
                return self.note("DOUBLE_NEGATION", node, d.args(child)[0])
        if op in {"and", "or"}:
            identity, annihilator = (1, 0) if op == "and" else (0, 1)
            flat = []
            for child in args:
                flat.extend(d.args(child) if d.op(child) == op else (child,))
            if any(d.literal(x) == annihilator for x in flat):
                return self.note("BOOLEAN_ANNIHILATOR", node, d.const(annihilator))
            live = set(x for x in flat if d.literal(x) != identity)
            if any(d.op(x) == "not" and d.args(x)[0] in live for x in live):
                return self.note("BOOLEAN_COMPLEMENT", node, d.const(annihilator))
            return self.note("BOOLEAN_ASSOC_COMM_IDEMPOTENT", node, self.join(op, sorted(live)))
        if op == "ite":
            c, a, b = args
            if a == b:
                return self.note("ITE_IDENTICAL_BRANCHES", node, a)
            if d.literal(c) is not None:
                return self.note("ITE_CONSTANT_CONDITION", node, a if d.literal(c) else b)
            if sort == BOOL and (d.literal(a), d.literal(b)) == (1, 0):
                return self.note("ITE_TRUE_FALSE", node, c)
            if sort == BOOL and (d.literal(a), d.literal(b)) == (0, 1):
                return self.note("ITE_FALSE_TRUE", node, self.norm(d.make("not", (c,))))
        if op in {"=", "distinct"}:
            a, b = args
            if a == b or (d.literal(a) is not None and d.literal(b) is not None):
                equal = a == b or d.literal(a) == d.literal(b)
                return self.note("LITERAL_OR_REFLEXIVE_EQUALITY", node,
                                 d.const(equal if op == "=" else not equal))
            if op == "=":
                high = self.high_zero(node)
                if high is not None:
                    word, cut = high
                    replacement = d.make("bvule", (word, d.const((1 << cut) - 1, d.sort(word)[1])))
                    return self.note("ZERO_HIGH_BITS_UNSIGNED_BOUND", node, self.norm(replacement))
        if op == "bvuge":
            return self.note("UNSIGNED_GE_REVERSE_LE", node, self.norm(d.make("bvule", args[::-1])))
        if op == "bvule":
            a, b = args
            av, bv, width = d.literal(a), d.literal(b), d.sort(a)[1]
            maximum = (1 << width) - 1
            if a == b or av == 0 or bv == maximum:
                return self.note("UNSIGNED_REFLEXIVE_OR_EXTREMA", node, d.const(True))
            if av is not None and bv is not None:
                return self.note("UNSIGNED_LITERAL_ORDER", node, d.const(av <= bv))
            replacement = None
            if bv == 0:
                replacement = d.make("=", (a, b))
            elif av == 1:
                replacement = d.make("not", (d.make("=", (b, d.const(0, width))),))
            elif av == maximum:
                replacement = d.make("=", (a, b))
            elif bv == maximum - 1:
                replacement = d.make("not", (d.make("=", (a, d.const(maximum, width))),))
            if replacement is not None:
                return self.note("UNSIGNED_ENDPOINT_ORDER", node, self.norm(replacement))
        # No multiply/add evaluation, truncation approximation, or cancellation.
        return node
