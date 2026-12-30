"""Closed, typed parser for the frozen SMT text; never invokes a solver."""
import re
import time


BOOL = ("bool",)
ARRAY = ("array", 64, 8)
INPUT_SORTS = {"initial_rsp": ("bv", 64), "initial_caller_bytes": ARRAY,
               **{f"abi_word_{i}": ("bv", 64) for i in range(5)}}


class Unsupported(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Unsupported(message)


class Dag:
    def __init__(self, deadline, maximum_nodes=8192):
        self.deadline, self.maximum_nodes = deadline, maximum_nodes
        self.nodes, self.intern = [], {}
        self.type_checks = 0

    def check_time(self):
        require(time.monotonic() < self.deadline, "normalization deadline exceeded")

    def make(self, op, args=(), data=None, sort=None):
        self.check_time()
        args = tuple(args)
        require(len(args) <= 64, "node arity cap")
        sorts = [self.nodes[x][1] for x in args]
        if op == "const":
            require(sort == BOOL or (sort[0] == "bv" and 1 <= sort[1] <= 128), "constant sort")
            require(type(data) is int and 0 <= data < (2 if sort == BOOL else 1 << sort[1]),
                    "constant value")
            require(not args, "constant args")
        elif op == "var":
            require(not args and INPUT_SORTS.get(data) == sort, "undeclared variable")
        elif op in {"and", "or"}:
            require(len(args) >= 2 and all(x == BOOL for x in sorts), "Boolean connective types")
            sort = BOOL
        elif op == "not":
            require(sorts == [BOOL], "Boolean not type")
            sort = BOOL
        elif op in {"=", "distinct"}:
            require(len(args) == 2 and sorts[0] == sorts[1], "equality types")
            sort = BOOL
        elif op == "ite":
            require(len(args) == 3 and sorts[0] == BOOL and sorts[1] == sorts[2], "ITE types")
            sort = sorts[1]
        elif op in {"bvule", "bvuge"}:
            require(len(args) == 2 and sorts[0] == sorts[1] and sorts[0][0] == "bv", "order types")
            sort = BOOL
        elif op in {"bvadd", "bvmul", "bvand", "bvor"}:
            require(len(args) >= 2 and sorts[0][0] == "bv" and len(set(sorts)) == 1,
                    "bitvector operator types")
            sort = sorts[0]
        elif op == "bvnot":
            require(len(args) == 1 and sorts[0][0] == "bv", "bitvector not type")
            sort = sorts[0]
        elif op == "concat":
            require(len(args) >= 2 and all(x[0] == "bv" for x in sorts), "concat types")
            sort = ("bv", sum(x[1] for x in sorts))
            require(sort[1] <= 128, "concat width cap")
        elif op == "extract":
            require(len(args) == 1 and sorts[0][0] == "bv", "extract argument type")
            high, low = data
            require(type(high) is int and type(low) is int and 0 <= low <= high < sorts[0][1],
                    "extract range")
            sort = ("bv", high - low + 1)
        else:
            raise Unsupported("unsupported SMT operator: " + str(op))
        self.type_checks += 1
        key = (op, sort, args, data)
        if key not in self.intern:
            require(len(self.nodes) < self.maximum_nodes, "typed DAG node cap")
            self.intern[key] = len(self.nodes)
            self.nodes.append(key)
        return self.intern[key]

    def const(self, value, width=None):
        return self.make("const", data=int(value), sort=BOOL if width is None else ("bv", width))

    def literal(self, node):
        n = self.nodes[node]
        return n[3] if n[0] == "const" else None

    def op(self, node):
        return self.nodes[node][0]

    def sort(self, node):
        return self.nodes[node][1]

    def args(self, node):
        return self.nodes[node][2]


def raw_parse(data):
    require(type(data) is bytes and 0 < len(data) <= 65536, "query byte cap")
    text = data.decode("ascii")
    require(not any(c in text for c in ('"', '|', ';', '\\')), "unsupported quoted/comment syntax")
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    require(len(tokens) <= 10000 and all(len(x) <= 1024 for x in tokens), "token cap")
    forms, stack, maximum_depth = [], [], 0
    for token in tokens:
        if token == "(":
            stack.append([])
            maximum_depth = max(maximum_depth, len(stack))
            require(len(stack) <= 64, "syntax nesting cap")
        elif token == ")":
            require(bool(stack), "unbalanced close")
            node = tuple(stack.pop())
            (stack[-1] if stack else forms).append(node)
        else:
            require(bool(stack), "unexpected top-level atom")
            stack[-1].append(token)
    require(not stack, "unclosed form")
    return tuple(forms), {"tokens": len(tokens), "maximum_depth": maximum_depth}


def parse_sort(value):
    if value == ("Array", ("_", "BitVec", "64"), ("_", "BitVec", "8")):
        return ARRAY
    require(isinstance(value, tuple) and len(value) == 3 and value[:2] == ("_", "BitVec"),
            "unsupported declared sort")
    require(value[2].isdigit() and 1 <= int(value[2]) <= 128, "declared width")
    return ("bv", int(value[2]))


def expression(value, dag, env, bindings):
    dag.check_time()
    if isinstance(value, str):
        if value in {"true", "false"}:
            return dag.const(value == "true")
        if value.startswith("#x"):
            require(bool(re.fullmatch(r"#x[0-9a-fA-F]+", value)), "hex literal")
            return dag.const(int(value[2:], 16), 4 * (len(value) - 2))
        if value.startswith("#b"):
            require(bool(re.fullmatch(r"#b[01]+", value)), "binary literal")
            return dag.const(int(value[2:], 2), len(value) - 2)
        require(value in env, "unbound symbol: " + value)
        return env[value]
    require(isinstance(value, tuple) and bool(value), "expression form")
    if value[0] == "let":
        require(len(value) == 3 and isinstance(value[1], tuple) and value[1], "let shape")
        updates = {}
        # SMT let bindings are simultaneous. Every RHS sees the OUTER env.
        for item in value[1]:
            require(isinstance(item, tuple) and len(item) == 2, "let binding shape")
            name, rhs = item
            require(isinstance(name, str) and bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_!.$-]*", name)),
                    "let symbol")
            require(name not in updates, "duplicate simultaneous binding")
            updates[name] = expression(rhs, dag, env, bindings)
            bindings.append({"name": name, "value": updates[name]})
        return expression(value[2], dag, {**env, **updates}, bindings)
    if isinstance(value[0], tuple):
        op = value[0]
        require(len(op) == 4 and op[:2] == ("_", "extract")
                and op[2].isdigit() and op[3].isdigit(), "unsupported indexed operator")
        return dag.make("extract", [expression(x, dag, env, bindings) for x in value[1:]],
                        data=(int(op[2]), int(op[3])))
    return dag.make(value[0], [expression(x, dag, env, bindings) for x in value[1:]])


def parse_query(data, dag):
    forms, stats = raw_parse(data)
    env, assertions, bindings = {}, [], []
    finished = False
    for form in forms:
        dag.check_time()
        require(not finished, "form after check-sat marker")
        if form[0] == "declare-fun":
            require(len(form) == 4 and form[2] == () and not assertions, "declaration shape/order")
            name, sort = form[1], parse_sort(form[3])
            require(name not in env and INPUT_SORTS.get(name) == sort, "declaration identity")
            env[name] = dag.make("var", data=name, sort=sort)
        elif form[0] == "assert":
            require(len(form) == 2, "assert shape")
            v = expression(form[1], dag, env, bindings)
            require(dag.sort(v) == BOOL, "assertion must be Boolean")
            assertions.append(v)
        elif form == ("check-sat",):
            # Data marker only: this module does NOT run check-sat.
            finished = True
        else:
            raise Unsupported("unsupported top-level command")
    require(finished and set(env) == set(INPUT_SORTS) and len(assertions) == 4,
            "fixed seven declarations / four assertions / final marker")
    return {"declarations": env, "assertions": assertions, "bindings": bindings,
            "parse_stats": stats}
