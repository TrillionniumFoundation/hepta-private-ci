"""Original producer AST with only its already-saved hidden expression supplied."""
import ast
import copy
import hashlib
from types import SimpleNamespace
import numpy as np
from export_inputs import need


class CachedProgram:
    def __init__(self, source):
        tree = ast.parse(source, filename='pinned_joint_deploy.py')
        classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'NumpyPolicy']
        need(len(classes) == 1, 'one original NumpyPolicy')
        original_class = classes[0]
        functions = {n.name: n for n in original_class.body if isinstance(n, ast.FunctionDef)}
        predict = functions['predict']
        assignments = [n for n in predict.body if isinstance(n, ast.Assign)]
        out_nodes = [n for n in assignments if any(isinstance(t, ast.Name) and t.id == 'out' for t in n.targets)]
        p_nodes = [n for n in assignments if any(isinstance(t, ast.Name) and t.id == 'p' for t in n.targets)]
        returns = [n for n in predict.body if isinstance(n, ast.Return)]
        need(len(out_nodes) == len(p_nodes) == len(returns) == 1, 'original out/p/return statements')
        original = ast.Module(body=[copy.deepcopy(out_nodes[0])], type_ignores=[])
        outer = original.body[0].value
        need(isinstance(outer, ast.BinOp) and isinstance(outer.op, ast.Add) and
             isinstance(outer.left, ast.BinOp) and isinstance(outer.left.op, ast.MatMult),
             'original separate outer matmul then bias')
        need(ast.unparse(outer.left.left) == "n['w2']" and ast.unparse(outer.right) == "n['b2']",
             'original W2 and bias axes')
        inner = outer.left.right
        need(isinstance(inner, ast.Call) and ast.unparse(inner.func) == 'np.tanh', 'original hidden source')
        partial = copy.deepcopy(original)
        partial.body[0].value.left.right = ast.copy_location(ast.Name(id='hidden', ctx=ast.Load()), inner)
        restored = copy.deepcopy(partial)
        restored.body[0].value.left.right = copy.deepcopy(inner)
        need(ast.dump(restored) == ast.dump(original), 'only cached hidden substituted')
        sigmoid = copy.deepcopy(functions['sigmoid'])
        need(len(sigmoid.decorator_list) == 1 and ast.unparse(sigmoid.decorator_list[0]) == 'staticmethod',
             'original static sigmoid')
        sigmoid.decorator_list = []
        namespace = dict(np=np)
        exec(compile(ast.Module(body=[sigmoid], type_ignores=[]), 'pinned_joint_deploy.py', 'exec'), namespace)
        self.proxy = SimpleNamespace(sigmoid=namespace['sigmoid'])
        final = ast.Assign(targets=[ast.Name(id='result', ctx=ast.Store())], value=copy.deepcopy(returns[0].value))
        block = ast.fix_missing_locations(ast.Module(body=partial.body+[copy.deepcopy(p_nodes[0]), final], type_ignores=[]))
        self.code = compile(block, 'pinned_joint_deploy.py', 'exec')
        self.empty = np.empty(0, dtype=np.float64)
        self.identities = dict(source_sha256=hashlib.sha256(source).hexdigest(),
            original_predict_AST_sha256=hashlib.sha256(ast.dump(predict).encode()).hexdigest(),
            original_out_AST_sha256=hashlib.sha256(ast.dump(original).encode()).hexdigest(),
            cached_out_AST_sha256=hashlib.sha256(ast.dump(partial).encode()).hexdigest(),
            complete_cached_block_AST_sha256=hashlib.sha256(ast.dump(block).encode()).hexdigest(),
            full_Q_and_sigmoid_AST_preserved=True, hidden_reconstruction=False)
        self.calls_started = 0
        self.calls_completed = 0

    def network(self, raw):
        need(type(raw) is bytes and len(raw) == 1568, '196 actual parameter body words')
        values = np.frombuffer(raw, dtype='<f8')
        need(np.isfinite(values).all(), 'finite parameter body')
        return dict(w2=values[:192].reshape(4, 48), b2=values[192:])

    def call(self, network, hidden):
        need(hidden.shape == (48,) and hidden.dtype == np.float64 and hidden.flags.c_contiguous,
             'original contiguous hidden48')
        need(network['w2'].shape == (4, 48) and network['w2'].dtype == np.float64 and
             network['w2'].flags.c_contiguous and network['b2'].shape == (4,) and
             network['b2'].dtype == np.float64 and network['b2'].flags.c_contiguous,
             'original contiguous head4x48 and bias4')
        namespace = dict(np=np, n=network, hidden=hidden, self=self.proxy,
                         mass=self.empty, bank=self.empty)
        self.calls_started += 1
        exec(self.code, namespace)
        result = namespace['result']
        q = result['q']
        need(len(q) == 6 and np.isfinite(q).all() and np.isfinite(namespace['out']).all(),
             'finite original head output')
        self.calls_completed += 1
        return q, namespace['out']


def first_legal(q, mask):
    need(len(q) == len(mask) == 6 and all(type(x) is bool for x in mask), 'six-action mask')
    valid = [a for a in range(6) if mask[a]]
    need(bool(valid), 'nonempty legal action set')
    best = valid[0]
    for action in valid[1:]:
        if q[action] > q[best]:
            best = action
    return best
