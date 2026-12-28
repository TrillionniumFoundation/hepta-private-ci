"""Original Actor AST, passively capturing its existing tanh output.

Every operation delegates to the same NumPy module. The proxy returns the exact
original tanh output object unchanged, without another representation/head pass.
"""
import ast
import numpy as np
from original import definitions

class PassiveNumpy:
    def __init__(self):
        self.last_tanh = None
        self.tanh_calls = 0

    def __getattr__(self, name):
        return getattr(np, name)

    def tanh(self, value, *args, **kwargs):
        out = np.tanh(value, *args, **kwargs)
        # Keep the original object; no allocation precedes its matrix product.
        self.last_tanh = out
        self.tanh_calls += 1
        return out

def actor_factory(reader, need, sha):
    pins = reader.obj('inputs/original_sources/ORIGINAL_SOURCE_PINS.json')
    raw = {}
    for name in ('legacy_task.py','joint_task.py','joint_deploy.py'):
        raw[name] = reader.raw('inputs/original_sources/'+name)
        need((len(raw[name]),sha(raw[name]))==(pins[name]['bytes'],pins[name]['sha256']),
             'exact original Actor source closure')
    old = definitions(raw['legacy_task.py'],('public_features',),{'np':np},'pinned/legacy_task.py')['public_features']
    pub = definitions(raw['joint_task.py'],('public_features',),{'np':np,'legacy_public_features':old},
                      'pinned/joint_task.py')['public_features']
    tree = ast.parse(raw['joint_deploy.py'].decode())
    nodes = [n for n in tree.body if getattr(n,'name',None) in ('prior_mass','NumpyPolicy')
             or isinstance(n,ast.Assign)]
    cls = next(n for n in nodes if isinstance(n,ast.ClassDef))
    predict = next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='predict')
    need(sum(isinstance(n,ast.MatMult) for n in ast.walk(predict))==2, 'original two matrix products')
    need(sum(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='tanh'
             for n in ast.walk(predict))==1, 'single existing hidden tanh in predict')
    original_ast = ast.dump(ast.Module(body=nodes,type_ignores=[]),include_attributes=False)
    proxy = PassiveNumpy(); ns = {'np':proxy,'public_features':pub}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'pinned/joint_deploy.py','exec'),ns)
    return ns['NumpyPolicy'], proxy, sha(original_ast.encode())
