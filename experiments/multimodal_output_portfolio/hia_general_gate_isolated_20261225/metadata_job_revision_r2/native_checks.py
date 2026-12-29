"""Finite actual native calls only after a fresh complete proof and live binding."""
import ctypes
import fcntl
from hashlib import sha256
import os
from hepta.hia_safe_core_loaded import bind_loaded_safe_core_artifact
from artifact_checks import complete_proof
from gate_reference import GENERAL_PROFILE, exact_reference, fraction_verdict, admit_abi
from qualification_cases import fixed_arguments, host_refusals
from probe_sources import finite_arguments, expected_probe
from retention import json_write, failure

def sealed_load(store, name, item):
    complete_proof(item["proof"], item["checked"], item["object"], item["final"])
    store.reserve("sealed_load", 1 << 20)
    fd = os.memfd_create("isolated_" + name, os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    image = item["final"]
    # Do not reuse a descriptor/path across images while CDLL keeps an old mapping.
    view = memoryview(image)
    while view:
        size = os.write(fd, view)
        if size <= 0:
            raise OSError("memfd short write")
        view = view[size:]
    os.fsync(fd)
    fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
    store.event("sealed_image", name=name, fd=fd, bytes=len(image),
                sha256=sha256(image).hexdigest())
    library = ctypes.CDLL("/proc/self/fd/" + str(fd), mode=os.RTLD_LOCAL | os.RTLD_NOW)
    entry = getattr(library, name)
    # Raw 64-bit register words deliberately include dirty high bits for u32.
    # The independent proof quantifies these same raw SysV argument words.
    entry.argtypes = [ctypes.c_uint64] * item["arity"]
    entry.restype = ctypes.c_uint64
    binding = store.call("live_binding",
        lambda: bind_loaded_safe_core_artifact(item["object"], image, name, fd, entry),
        lambda value: json_write(store.root / "positive" / name / "loaded_binding.json", value))
    expected = item["proof"]["image_binding"]
    if binding["image_binding"] != expected:
        raise ValueError("loaded bytes are not the freshly proved supplied image")
    return fd, library, entry

def run_native(store, artifacts):
    retained_libraries = []
    rows = []
    references = {}
    for index, arguments in enumerate(fixed_arguments(GENERAL_PROFILE)):
        store.event("gate_reference_intent", index=index, arguments=arguments)
        integer = store.call("integer_reference",
            lambda: exact_reference(arguments, profile=GENERAL_PROFILE),
            lambda value: json_write(store.root / "reference" / ("integer_%04d.json" % index), value))
        rational = store.call("fraction_reference",
            lambda: fraction_verdict(arguments, profile=GENERAL_PROFILE),
            lambda value: json_write(store.root / "reference" / ("fraction_%04d.json" % index), value))
        store.event("gate_reference_returned", index=index, integer=integer, rational=rational)
        if integer["return_word"] != rational:
            raise ValueError("independent rational reference differs")
        if integer["return_word"] != 2 and integer["products_below_2_to_56"] is not True:
            raise ValueError("integer bound differs")
        references[tuple(arguments)] = rational
    json_write(store.root / "GATE_REFERENCES.json",
               [{"arguments": list(k), "expected": v} for k, v in references.items()])
    for name, item in artifacts.items():
        fd, library, entry = sealed_load(store, name, item)
        retained_libraries.append((fd, library, entry))
        if name == "risk_budget_general":
            cases = tuple((tuple(high | x for x in values), references[tuple(values)],
                           {"base_arguments": values, "high_word": high})
                for high in (0, 0xA5A5A5A500000000)
                for values in fixed_arguments(GENERAL_PROFILE))
        else:
            cases = tuple((args, expected_probe(name, args), {})
                          for args in finite_arguments(name))
        for index, (arguments, expected, details) in enumerate(cases):
            store.reserve("native_call", 1 << 20)
            store.event("native_intent", name=name, index=index,
                        arguments=arguments, expected=expected, **details)
            value = int(entry(*arguments))
            row = {"name": name, "index": index, "arguments": arguments,
                   "expected": expected, "actual": value, **details}
            store.event("native_returned", **row)
            rows.append(row)
            if value != expected:
                raise ValueError("actual native value differs from the integer reference")
    # Keep every CDLL and descriptor owned until all native calls are over.
    json_write(store.root / "NATIVE_RETURNS.json", rows)
    if len(rows) != 1152:
        raise ValueError("fixed native matrix count differs")
    # Closing at process exit avoids pathname-cache reuse in this qualification.
    return rows, retained_libraries

def check_host_refusals(store):
    rows = []
    for index, value in enumerate(host_refusals()):
        store.event("host_refusal_intent", index=index, python_type=type(value).__name__,
                    value=value)
        store.reserve("host_refusal", 1 << 20)
        try:
            returned = admit_abi(value)
        except ValueError as exc:
            row = {"index": index, "failure": failure(exc)}
            store.event("host_refusal_returned", **row)
            rows.append(row)
        else:
            store.event("host_refusal_unexpected_accept", index=index, returned=returned)
            raise ValueError("invalid host value was coerced or accepted")
    if len(rows) != 24:
        raise ValueError("host refusal count differs")
    json_write(store.root / "HOST_REFUSALS.json", rows)
    return rows
