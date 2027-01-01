"""Explicit finite real-helper module profile; v1 defaults stay effect-zero.

The helper v2 admits the conservative read/write/trap declarations of real
scalar compiler functions. Their bodies remain one-block, scalar and limited
to the listed pure operations. Declarations are never erased. HIA checks call
coverage and puts complete parameter/result/effect masks into native symbols.
"""
from __future__ import annotations

from .hia_scalar_modules import (
    TYPE_CODES, OPS, _declared_effect_mask, _module_packet, _build_scalar_workspace,
)
from .hia_scalar_module_object_native import HELPER_PROFILE as PROFILE

HELPER_OPS = OPS | frozenset((
    'compare.eq', 'compare.le', 'compare.ge', 'bool.and', 'bool.or', 'select',
))


def helper_module_packet(module, imports, exports, source):
    """Marshal v2 complete declarations, including a full u64 effect word."""
    return _module_packet(module, imports, exports, source, helper_v2=True)


def _finite_helper_source(checked):
    document = checked.as_dict()
    if document['schema'] != 'hepta.hia.program.v8':
        raise ValueError('helper module v2 requires actual primitive Core v8')
    for fn in document['functions']:
        _declared_effect_mask(fn['effects'])
        if ('return_loans' in fn or len(fn['params']) > 16
                or len(fn['returns']) != 1 or fn['returns'][0] not in TYPE_CODES
                or any(p['type'] not in TYPE_CODES for p in fn['params'])
                or len(fn['blocks']) != 1):
            raise ValueError('helper module v2 requires one-block scalar functions')
        block = fn['blocks'][0]
        if block['term']['op'] != 'ret' or any(op['op'] not in HELPER_OPS for op in block['ops']):
            raise ValueError('unsupported helper module instruction or control flow')
        for op in block['ops']:
            if (len(op['out']) != 1 or op['out'][0]['type'] not in TYPE_CODES
                    or (op['op'] == 'call' and op['attrs']['function'] == fn['name'])):
                raise ValueError('helper module v2 rejects resources, multiple results and recursion')
    return document


def build_scalar_helper_workspace(document, destination, *, entry,
                                  graph_manifest, graph_manifest_sha256,
                                  object_manifest, object_manifest_sha256,
                                  linker_manifest, linker_manifest_sha256):
    """Select only helper-v2 objects; mapping is trusted, production is explicit."""
    return _build_scalar_workspace(
        document, destination, entry=entry,
        graph_manifest=graph_manifest, graph_manifest_sha256=graph_manifest_sha256,
        object_manifest=object_manifest, object_manifest_sha256=object_manifest_sha256,
        linker_manifest=linker_manifest, linker_manifest_sha256=linker_manifest_sha256,
        helper_v2=True)
