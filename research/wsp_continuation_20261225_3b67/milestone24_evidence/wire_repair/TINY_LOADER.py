"""Inert same-byte loader for one root-approved bounded synthetic qualification.

The external driver must enforce resource limits and capture its original trusted
terminal. This function neither reads files nor authorizes a data run.
"""
import hashlib
import sys
import types

EXPECTED = {'source_graph.py': {'bytes': 9924, 'sha256': '029b68cf4d50e3ed54f8d3512c74eb23d124eeba90a643e1f8ecc9dbcb2fbde3'}, 'antichain_exact.py': {'bytes': 16894, 'sha256': '9478581b4509884a6b3445f148e907143aa09f3ee58294c1eba46a5aa6cf8f3e'}, 'composite.py': {'bytes': 11098, 'sha256': 'd4c3ecc00737071bcf048512592865b339f82e926460ca3f504aaf4b4871b05b'}, 'events.py': {'bytes': 13259, 'sha256': '12d4845e1abd2ddcb01c2962360b98fa5afe26a5d60b6f7ed8ad5d99e539ea14'}, 'saved.py': {'bytes': 8082, 'sha256': '367cc7622cfe566c0ddd4e723f2c8c304cb3f7aeaa5be2c8fd41888ed07c841b'}, 'adapter_io.py': {'bytes': 14732, 'sha256': 'daadcfde93e4d51a7f2fa96c1bc6bfd497e237a432ec4e6196dd701d8ddea949'}, 'adapter_join.py': {'bytes': 12244, 'sha256': '61cc830e447b1ee3c08f992c856b226a0c8160dda75fccc32dfc07f244091374'}, 'adapter.py': {'bytes': 10122, 'sha256': 'cf5d6153d885d6327b8c2e52ec59be30e55312472af28d2598386b345c5e9428'}, 'test_tiny.py': {'bytes': 16440, 'sha256': 'a7fdc2c71207ce46c63a8b51e6497f91f8441056f8be5d9817d08a7f19208f95'}}
ORDER = ('source_graph', 'antichain_exact', 'composite', 'events', 'saved', 'adapter_io', 'adapter_join', 'adapter', 'test_tiny')
FORBIDDEN = ("numpy", "torch", "scipy", "transformers", "hepta")


def forbidden():
    return sorted(n for n in sys.modules if any(n == p or n.startswith(p + ".") for p in FORBIDDEN))


def qualify(source_bytes):
    if (sys.implementation.name != "cpython" or sys.version_info < (3, 11)
            or not sys.flags.isolated or not sys.flags.no_site or sys.flags.optimize):
        raise RuntimeError("isolated CPython >=3.11, -I -S, no optimization required")
    if forbidden() or any(name in sys.modules for name in ORDER):
        raise RuntimeError("fresh standard-library qualification process required")
    if type(source_bytes) is not dict or set(source_bytes) != set(EXPECTED):
        raise ValueError("exact frozen nine-source byte closure required")
    snapshot = dict(source_bytes)
    observed = {}
    for name, expected in EXPECTED.items():
        raw = snapshot[name]
        if type(raw) is not bytes:
            raise ValueError("immutable source bytes required")
        identity = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if identity != expected:
            raise ValueError("frozen source mismatch: " + name)
        observed[name] = identity
    for name in ORDER:
        raw = snapshot[name + ".py"]
        module = types.ModuleType(name)
        module.__file__ = "<same-byte-frozen:" + name + ".py>"
        sys.modules[name] = module
        exec(compile(raw, module.__file__, "exec"), module.__dict__)
    result = sys.modules["test_tiny"].run()
    for name, expected in EXPECTED.items():
        raw = snapshot[name]
        if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != expected:
            raise RuntimeError("source bytes changed after qualification")
    if forbidden():
        raise RuntimeError("forbidden scientific dependency imported")
    result.update(actual_python=sys.version, same_byte_source_pins=observed,
        same_byte_source_verifications=18, same_byte_sources_compiled=9,
        no_actual_data_run=True, outer_resource_and_trusted_terminal_still_required=True)
    return result
