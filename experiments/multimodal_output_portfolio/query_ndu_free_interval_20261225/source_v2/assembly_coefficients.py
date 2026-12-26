"""Exactly two new scalar preference calls; no historical-word recovery claim."""
from fractions import Fraction as Q
import hashlib
import importlib.machinery
import math
from pathlib import Path
import platform
import struct
import sys
from assembly_arithmetic import Coefficients
from exact_arithmetic import Invalid


def file_record(path):
    p=Path(path).resolve()
    size=p.stat().st_size
    if not p.is_file() or size>64<<20:raise Invalid("Bounded normal runtime library")
    digest=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(65536),b""):digest.update(chunk)
    return {"path":str(p),"bytes":size,"sha256":digest.hexdigest()}


def math_module_identity(executable):
    """Admit only the normal built-in or CPython extension loader identities."""
    spec=getattr(math,"__spec__",None)
    if (math.__name__!="math" or type(spec) is not importlib.machinery.ModuleSpec
            or spec.name!="math" or spec.submodule_search_locations is not None
            or getattr(math,"__loader__",None) is not spec.loader):
        raise Invalid("The actual math module/spec/loader identity differs")
    builtin="math" in sys.builtin_module_names
    if spec.origin=="built-in":
        if (spec.loader is not importlib.machinery.BuiltinImporter or not builtin
                or spec.has_location is not False or hasattr(math,"__file__")):
            raise Invalid("The actual built-in math identity is inconsistent")
        identity={"kind":"built-in","module":"math","origin":"built-in",
            "loader_module":spec.loader.__module__,"loader_name":spec.loader.__qualname__,
            "in_builtin_module_names":True,"has_location":False,
            "executable":dict(executable)}
        return identity,None
    filename=getattr(math,"__file__",None)
    if (type(spec.loader) is not importlib.machinery.ExtensionFileLoader or builtin
            or spec.has_location is not True or type(filename) is not str
            or type(spec.origin) is not str
            or Path(filename).resolve(strict=True)!=Path(spec.origin).resolve(strict=True)):
        raise Invalid("The actual math extension identity is inconsistent")
    extension=file_record(filename)
    identity={"kind":"extension","module":"math","origin":str(Path(spec.origin).resolve()),
        "loader_module":type(spec.loader).__module__,"loader_name":type(spec.loader).__qualname__,
        "in_builtin_module_names":False,"has_location":True,"file":dict(extension)}
    return identity,extension


def runtime_identity():
    if sys.platform!="linux":raise Invalid("This first scalar snapshot requires the declared Linux host")
    paths=set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts=line.split(maxsplit=5)
        if len(parts)==6 and parts[5].startswith("/") and Path(parts[5]).name.startswith("libm.so"):
            paths.add(parts[5])
    if not paths:raise Invalid("The actually mapped normal libm identity is unavailable")
    executable=file_record(sys.executable)
    math_identity,extension=math_module_identity(executable)
    return {"python":platform.python_version(),"implementation":platform.python_implementation(),
        "executable":executable,"math_module":math_identity,"math_extension":extension,
        "mapped_libm":[file_record(p) for p in sorted(paths)],
        "libm_accuracy_theorem_claimed":False,"historical_libm_identity_available":False}


def word(value):
    if type(value) is not float or not math.isfinite(value):raise Invalid("Finite returned binary64")
    return {"binary64_le":struct.pack("<d",value).hex(),"exact":Q.from_float(value)}


def capture(features,work,store):
    if features.dtype!="<f8" or features.shape!=(2,8):
        raise Invalid("Two saved eight-word preference inputs")
    runtime=runtime_identity()
    store.save("COEFFICIENT_RUNTIME.json",runtime)
    # Import is source-admitted by the outer supervisor. No graph/source replay.
    import weighted_implicit_feedback as original
    outputs=[];entered=[];completed=[]
    try:
        for context in (0,1):
            values=tuple(features.at(context,j) for j in range(8))
            request={"context":context,"features":tuple(word(x) for x in values),
                "function":"weighted_implicit_feedback.coefficients_from_features",
                "historical_outputs_not_available":True,"call_is_new":True}
            store.save("COEFFICIENT_INPUT_"+str(context)+".json",request)
            store.reserve(8192)
            store.event("before_new_coefficient_call",context=context,
                        entered=list(entered),completed=list(completed))
            work.tick("coefficient_calls")
            entered.append(context)
            value=original.coefficients_from_features(values)
            completed.append(context)
            # Persist the complete six returned words before range/source assertions.
            returned={"context":context,"rho":word(value.rho),"cubic":word(value.cubic),
                "amplitude":word(value.amplitude),"raw":tuple(word(x) for x in value.raw),
                "entered":list(entered),"completed":list(completed),"new_scalar_call":True}
            store.save("COEFFICIENT_RETURN_"+str(context)+".json",returned)
            store.event("new_coefficient_return_retained",context=context)
            c=Coefficients(Q.from_float(value.rho),Q.from_float(value.cubic),Q.from_float(value.amplitude))
            c.checked(work);outputs.append(c)
        record={"entered":entered,"completed":completed,"new_coefficient_calls":2,
            "normal_exp_calls_from_completed_frozen_function_structure":12,
            "exp_count_is_source_derived_not_a_runtime_spy":True,
            "historical_word_equality_claimed":False,"new_model_calls":0,"new_implicit_calls":0}
        store.save("COEFFICIENT_CALL_COUNTS.json",record)
        return tuple(outputs),record
    except BaseException as error:
        try:
            store.save("COEFFICIENT_FAILURE.json",{"type":type(error).__name__,"message":str(error),
                "entered":entered,"completed":completed,
                "incomplete_call_internal_exp_count_unknown":True})
        except BaseException as retention_error:
            error.add_note("Failure-record retention error: "+repr(retention_error))
        raise
