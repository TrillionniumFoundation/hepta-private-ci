"""Fixed actual-method origin checks; never instantiate a model or invoke a method."""
import hashlib
from pathlib import Path
import sys
from types import FunctionType
from .method_origin import declared_method
from .producer_guard import PINS
from .retained_contract import Unsupported

def _cell(value):
    return (lambda: value).__closure__[0]

def _copy(function, *, code=None, globals_=None, targets=None, attributes=None):
    closure = function.__closure__
    if targets is not None:
        current = dict(zip(function.__code__.co_freevars,
                           (cell.cell_contents for cell in function.__closure__)))
        current.update(targets)
        closure = tuple(_cell(current[name]) for name in function.__code__.co_freevars)
    result = FunctionType(code if code is not None else function.__code__,
        globals_ if globals_ is not None else function.__globals__,
        function.__name__, function.__defaults__, closure)
    result.__kwdefaults__ = function.__kwdefaults__
    result.__annotations__ = dict(function.__annotations__)
    result.__dict__.update(function.__dict__ if attributes is None else attributes)
    return result

def origin_cases(evidence):
    import torch
    from real_adapters import NeuralAdapter
    from video_adapter import VideoAdapter
    from shared_capture_copy_catalog_v1.copy_image import ImageChoiceAdapter
    declarations = ((NeuralAdapter, "execute_admitted", 1),
                    (VideoAdapter, "execute_admitted", 1),
                    (ImageChoiceAdapter, "validate", 0))
    def observe():
        return {"grad_enabled": bool(torch.is_grad_enabled()),
            "declared_methods": [{"class": cls.__name__, "method": name,
                "module_file_sha256": hashlib.sha256(Path(sys.modules[cls.__module__].__file__).read_bytes()).hexdigest(),
                "function_code_filename": getattr(cls,name).__code__.co_filename,
                "wrapper_keys": sorted(getattr(cls,name).__dict__)}
                for cls,name,_ in declarations]}
    def check(cls, name, function):
        path = Path(sys.modules[cls.__module__].__file__).resolve()
        return declared_method(cls, name, function, path, PINS[cls.__name__])
    before = observe()
    for cls, name, layers in declarations:
        values = check(cls,name,getattr(cls,name))
        evidence.check("actual-method-origin:" + cls.__name__ + "." + name,
            values["wrapper_layers"] == layers and observe() == before,
            {"admission": values, "before": before, "after": observe(),
             "producer_instances": 0, "original_method_calls": 0, "neural_forwards": 0})
    function = NeuralAdapter.execute_admitted
    inner = function.__wrapped__
    other = VideoAdapter.execute_admitted.__wrapped__
    wrong_inner = _copy(inner, code=inner.__code__.replace(co_name="altered_execute_body"))
    wrong_globals = _copy(inner, globals_=dict(inner.__globals__))
    wrapped_wrong_inner = _copy(function, targets={"func": wrong_inner},
                               attributes={"__wrapped__": wrong_inner})
    wrapped_wrong_globals = _copy(function, targets={"func": wrong_globals},
                                 attributes={"__wrapped__": wrong_globals})
    cases = (
        ("missing-wrapped", NeuralAdapter, "execute_admitted", _copy(function, attributes={})),
        ("wrapped-closure-mismatch", NeuralAdapter, "execute_admitted",
            _copy(function, attributes={"__wrapped__": other})),
        ("two-wrappers", NeuralAdapter, "execute_admitted", torch.no_grad()(function)),
        ("different-context-factory", NeuralAdapter, "execute_admitted",
            _copy(function, targets={"ctx_factory": torch.enable_grad().clone})),
        ("forged-wrapper-filename", NeuralAdapter, "execute_admitted",
            _copy(function, code=function.__code__.replace(co_filename=inner.__code__.co_filename))),
        ("different-inner-code", NeuralAdapter, "execute_admitted", wrapped_wrong_inner),
        ("different-inner-globals", NeuralAdapter, "execute_admitted", wrapped_wrong_globals),
        ("undeclared-wrapper", ImageChoiceAdapter, "validate", torch.no_grad()(ImageChoiceAdapter.validate)),
    )
    if len(cases) != 8:
        raise AssertionError("fixed eight source-origin rejections")
    for label, cls, name, candidate in cases:
        evidence.reject("method-origin-reject:" + label,
            lambda cls=cls,name=name,candidate=candidate: check(cls,name,candidate),
            (Unsupported,), observer=observe)
    if observe() != before:
        raise AssertionError("method-origin inspection altered original declarations or grad mode")
