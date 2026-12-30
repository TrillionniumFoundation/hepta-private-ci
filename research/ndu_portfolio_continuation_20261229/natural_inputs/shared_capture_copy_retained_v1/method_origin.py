"""Bounded source admission for two explicitly declared torch.no_grad wrappers."""
import hashlib
import struct
from pathlib import Path
import sys
from types import CodeType, FunctionType, MethodType
from .retained_contract import Unsupported

CONTEXT_SHA = "64fe29ee3f970cd805a97661596ef05bc680b9694d5c66a79fbf0cd28e1e5d6b"
GRAD_SHA = "84d64257ccd56bd1af2994d84e34f4f4b04e11a90b8b82edccfe27ce210e7318"
DECLARED_NO_GRAD = {("NeuralAdapter", "execute_admitted"),
                    ("VideoAdapter", "execute_admitted")}

def _compiled(path, expected):
    raw = path.read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != expected:
        raise Unsupported("exact bounded source for method admission")
    # Parse to CodeType only. This never executes the module or a method.
    return compile(raw, str(path), "exec", dont_inherit=True, optimize=0)

def _find(code, names):
    for name in names:
        matches = [c for c in code.co_consts if type(c) is CodeType and c.co_name == name]
        if len(matches) != 1:
            raise Unsupported("one exact declared source code object")
        code = matches[0]
    return code

def _constant(value, depth):
    if depth > 8:
        raise Unsupported("bounded compiled constant tree")
    if type(value) is CodeType:
        return ("code", _signature(value, depth+1))
    if type(value) is tuple:
        return ("tuple", tuple(_constant(v,depth+1) for v in value))
    if type(value) is frozenset:
        return ("frozenset", frozenset(_constant(v,depth+1) for v in value))
    if type(value) is float:
        return ("float", struct.pack(">d",value))
    if value is None or value is Ellipsis or type(value) in (bool,int,str,bytes):
        return (type(value).__name__,value)
    raise Unsupported("unsupported compiled constant")

def _signature(code, depth=0):
    if type(code) is not CodeType or depth > 8:
        raise Unsupported("bounded code object tree")
    return (code.co_name,code.co_qualname,code.co_argcount,code.co_posonlyargcount,
        code.co_kwonlyargcount,code.co_nlocals,code.co_stacksize,code.co_flags,
        code.co_code,tuple(_constant(c,depth+1) for c in code.co_consts),
        code.co_names,code.co_varnames,code.co_freevars,code.co_cellvars,code.co_exceptiontable)

def _same_code(actual, expected):
    return _signature(actual) == _signature(expected)

def _ordinary(function, module, path, expected):
    if (type(function) is not FunctionType or function.__globals__ is not module.__dict__
            or Path(function.__code__.co_filename).resolve() != path
            or hasattr(function, "__wrapped__") or not _same_code(function.__code__, expected)):
        raise Unsupported("unwrapped original method body/global/source mismatch")

def _torch_basis():
    import torch
    import torch.utils._contextlib as context
    import torch.autograd.grad_mode as grad
    if sys.version_info[:3] != (3,12,3) or sys.flags.optimize != 0 or torch.__version__ != "2.9.1+cpu":
        raise Unsupported("the frozen Python/Torch method-origin runtime")
    context_path, grad_path = Path(context.__file__).resolve(), Path(grad.__file__).resolve()
    cc, gc = _compiled(context_path, CONTEXT_SHA), _compiled(grad_path, GRAD_SHA)
    if torch.no_grad is not grad.no_grad:
        raise Unsupported("original installed no_grad class")
    _ordinary(context.context_decorator,context,context_path,_find(cc,("context_decorator",)))
    for clsname, method in (("_DecoratorContextManager","__call__"),
                            ("_NoParamDecoratorContextManager","__new__")):
        _ordinary(getattr(getattr(context,clsname),method),context,context_path,
                  _find(cc,(clsname,method)))
    if (grad.no_grad.__bases__ != (context._NoParamDecoratorContextManager,)
            or context._NoParamDecoratorContextManager.__bases__ != (context._DecoratorContextManager,)):
        raise Unsupported("the frozen single no_grad class hierarchy")
    clone = context._DecoratorContextManager.clone
    _ordinary(clone, context, context_path, _find(cc, ("_DecoratorContextManager","clone")))
    for name in ("__init__","__enter__","__exit__"):
        _ordinary(getattr(grad.no_grad,name), grad, grad_path, _find(gc, ("no_grad",name)))
    return torch, context, context_path, cc, clone

def declared_method(cls, method, function, path, source_sha256):
    """Inspect an actual class method; qualification may supply an isolated bad copy."""
    if type(cls) is not type and not isinstance(cls, type):
        raise Unsupported("real class")
    module = sys.modules.get(cls.__module__)
    path = Path(path).resolve(strict=True)
    if module is None or Path(module.__file__).resolve() != path:
        raise Unsupported("declared class module")
    name = cls.__name__
    declaring = "PatchForecaster" if (name,method)==("HCSNPatches","forward") else name
    code = _compiled(path,source_sha256)
    expected = _find(code,(declaring,method))
    if (name,method) not in DECLARED_NO_GRAD:
        _ordinary(function,module,path,expected)
        return {"class":name,"method":method,"wrapper_layers":0,"source_sha256":source_sha256}
    torch, context, context_path, cc, clone = _torch_basis()
    if (type(function) is not FunctionType or function.__globals__ is not context.__dict__
            or Path(function.__code__.co_filename).resolve() != context_path
            or not _same_code(function.__code__,_find(cc,("context_decorator","decorate_context")))
            or set(function.__dict__) != {"__wrapped__"}):
        raise Unsupported("one exact declared no_grad wrapper")
    cells = function.__closure__
    if cells is None or len(cells)!=2 or set(function.__code__.co_freevars)!={"ctx_factory","func"}:
        raise Unsupported("exact wrapper closure fields")
    closure = dict(zip(function.__code__.co_freevars,(c.cell_contents for c in cells)))
    inner, factory = closure["func"], closure["ctx_factory"]
    if function.__wrapped__ is not inner or type(inner) is not FunctionType or hasattr(inner,"__wrapped__"):
        raise Unsupported("one wrapper only, closure and wrapped target must agree")
    if (type(factory) is not MethodType or type(factory.__self__) is not torch.no_grad
            or factory.__func__ is not clone):
        raise Unsupported("only original no_grad.clone context factory")
    _ordinary(inner,module,path,expected)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=source_sha256:
        raise Unsupported("producer source changed during method admission")
    return {"class":name,"method":method,"wrapper_layers":1,
            "source_sha256":source_sha256,"wrapper_source_sha256":CONTEXT_SHA,
            "no_grad_source_sha256":GRAD_SHA,"original_function_invoked":False}
