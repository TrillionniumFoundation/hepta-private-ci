"""Host fact/JSON transport around mandatory HIA Core module graph policy.

Not the high-level Hepta module resolver. The HIA image, never Python, resolves
local/imported calls, import visibility, name collisions and dependency order.
JSON admission, copying, Core checking and filesystem/build custody remain host
bridges; this is not a native-only workspace compiler or release.
"""
from __future__ import annotations
import copy
import ctypes
from hashlib import sha256
from pathlib import Path
import struct
from .hia_json_preflight_native import NativeHiaJsonImage, _installed_json_image
from .hia_program import HIAProgramRejected, verify_program
from .hia_program_tools import bounded_json_wire, decode_json
from .hia_schema import PRIMITIVE_SCHEMAS

from .hia_json_preflight_native import _source_resource_path
from .hia_core_module_graph_image import (
    SOURCE, SCHEMA, WORKSPACE_SCHEMA, MAGIC, RESULT, NONE, MAX_BYTES, ERRORS,
    CoreModuleRejected, NativeCoreModuleGraph,
)


def keys(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise CoreModuleRejected('invalid Core workspace framing')

def encode_workspace(value):
    return _encode_workspace(value)


def _encode_workspace(value, *, function_origins=None):
    # Capture a bounded immutable JSON value once, before traversing caller data.
    if type(value) in (str, bytes) and len(value) > MAX_BYTES:
        raise CoreModuleRejected('Core workspace exceeds 8 MiB')
    raw = value.encode() if type(value) is str else value if type(value) is bytes else bounded_json_wire(value, MAX_BYTES)
    if len(raw) > MAX_BYTES:
        raise CoreModuleRejected('Core workspace exceeds 8 MiB')
    doc = decode_json(raw)
    keys(doc, ('schema', 'entry', 'modules'))
    if doc['schema'] != WORKSPACE_SCHEMA or type(doc['modules']) is not list or not 1 <= len(doc['modules']) <= 1024:
        raise CoreModuleRejected('outside Core workspace module profile')
    strings, modules, functions, imports, calls, exports = bytearray(), [], [], [], [], []
    definitions, callsites = [], []
    def name(s):
        # Only transport a string. HIA validates identifier spelling and compares
        # the original bytes; no host interning/equality/regex resolves names.
        if type(s) is not str:
            raise CoreModuleRejected('Core module names must be strings')
        try: b = s.encode('utf-8')
        except UnicodeError as exc: raise CoreModuleRejected('invalid name Unicode') from exc
        if len(strings) + len(b) > MAX_BYTES:
            raise CoreModuleRejected('Core module name bytes exceed profile')
        at = len(strings)
        strings.extend(b)
        return at, len(b)
    entry = name(doc['entry'])
    schema = None
    for mi, module in enumerate(doc['modules']):
        keys(module, ('core', 'imports', 'exports'))
        core = module['core']
        keys(core, ('schema', 'module', 'functions'))
        if (type(core['schema']) is not str or core['schema'] not in PRIMITIVE_SCHEMAS
                or schema is not None and core['schema'] != schema):
            raise CoreModuleRejected('workspace needs one primitive Core feature version; nominal type linking remains OPEN')
        schema = core['schema']
        if (type(core['functions']) is not list or type(module['imports']) is not list
                or type(module['exports']) is not list):
            raise CoreModuleRejected('invalid Core module inventories')
        modules.append((*name(core['module']), len(functions), len(core['functions'])))
        for local_fi, fn in enumerate(core['functions']):
            if type(fn) is not dict or type(fn.get('blocks')) is not list:
                raise CoreModuleRejected('invalid Core function framing')
            fi = len(functions)
            functions.append((mi, *name(fn.get('name')), 0))
            definitions.append(fn)
            if function_origins is not None:
                function_origins.append((mi, local_fi))
            for bi, block in enumerate(fn['blocks']):
                if type(block) is not dict or type(block.get('ops')) is not list:
                    raise CoreModuleRejected('invalid Core block framing')
                for oi, operation in enumerate(block['ops']):
                    if type(operation) is not dict:
                        raise CoreModuleRejected('invalid Core operation framing')
                    if operation.get('op') == 'call':
                        attrs = operation.get('attrs')
                        if type(attrs) is not dict:
                            raise CoreModuleRejected('invalid Core call framing')
                        calls.append((fi, *name(attrs.get('function'))))
                        callsites.append((fi, bi, oi))
        for item in module['imports']:
            keys(item, ('alias', 'module', 'symbol'))
            imports.append((mi, *name(item['alias']), *name(item['module']), *name(item['symbol'])))
        for symbol in module['exports']:
            exports.append((mi, *name(symbol)))
        if len(functions) > 1024 or len(imports) > 4096 or len(calls) > 16384 or len(exports) > 1024:
            raise CoreModuleRejected('outside Core workspace fact profile')
    size = 80 + 32 * (len(modules) + len(functions)) + 56 * len(imports) + 24 * (len(calls) + len(exports)) + len(strings)
    if size > MAX_BYTES:
        raise CoreModuleRejected('Core workspace fact packet exceeds 8 MiB')
    wire = bytearray(struct.pack('<10Q', MAGIC, len(modules), len(functions), len(imports), len(calls), len(exports), len(strings), *entry, 0))
    for rows, width in ((modules, 4), (functions, 4), (imports, 7), (calls, 3), (exports, 3)):
        for row in rows: wire.extend(struct.pack('<' + str(width) + 'Q', *row))
    wire.extend(strings)
    assert len(wire) == size
    return bytes(wire), doc, definitions, callsites, raw


def _function_source_path(origin):
    module_index, local_function_index = origin
    return f"/modules/{module_index}/core/functions/{local_function_index}"


def _materialize_with_origins(definitions, function_origins, linked_names):
    """Record structure while copied input nodes enter the linked document."""
    linked, nodes = [], []
    inventory = {"functions": 0, "blocks": 0, "operations": 0, "terminators": 0}

    def record(kind, source_path, linked_path):
        nodes.append({"kind": kind, "source_path": source_path, "linked_path": linked_path})

    for fi, (original, origin) in enumerate(zip(definitions, function_origins, strict=True)):
        source_path = _function_source_path(origin)
        linked_path = f"/functions/{fi}"
        function = {key: [] if key == "blocks" else copy.deepcopy(value)
                    for key, value in original.items()}
        function["name"] = linked_names[fi]
        linked.append(function)
        record("function", source_path, linked_path)
        inventory["functions"] += 1
        for bi, original_block in enumerate(original["blocks"]):
            source_block = f"{source_path}/blocks/{bi}"
            linked_block = f"{linked_path}/blocks/{bi}"
            block = {key: [] if key == "ops" else copy.deepcopy(value)
                     for key, value in original_block.items()}
            function["blocks"].append(block)
            record("block", source_block, linked_block)
            inventory["blocks"] += 1
            for oi, operation in enumerate(original_block["ops"]):
                block["ops"].append(copy.deepcopy(operation))
                record("operation", f"{source_block}/ops/{oi}", f"{linked_block}/ops/{oi}")
                inventory["operations"] += 1
            # Missing or malformed terminators retain their original Core refusal.
            if "term" in original_block:
                record("terminator", source_block + "/term", linked_block + "/term")
                inventory["terminators"] += 1
    return linked, nodes, inventory


def installed_module_graph(path):
    return _installed_json_image(path, SOURCE, SCHEMA, NativeCoreModuleGraph)


def _bind_workspace_input(error, raw, schema):
    """Retain each captured workspace input; these positions grant no admission."""
    context = error.location
    origin = context.get('workspace_origin') if type(context) is dict else None
    if type(origin) is not dict or type(origin.get('inputs')) is not list:
        return
    identity = {'schema': schema, 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
    if not origin['inputs'] or origin['inputs'][0] != identity:
        origin['inputs'].insert(0, identity)
    error.source_sha256, error.source_bytes = identity['sha256'], identity['bytes']


def _locate_workspace_refusal(error, doc, raw, linked_names):
    """Join an actual checker context to the captured source inventory."""
    context = error.location
    if type(context) is not dict or type(context.get('function')) is not str:
        return
    if 'function_index' in context:
        index = context['function_index']
        if type(index) is not int or not 0 <= index < len(linked_names) or linked_names[index] != context['function']:
            return
    else:
        matches = [i for i, name in enumerate(linked_names) if name == context['function']]
        if len(matches) != 1:
            return
        index = matches[0]
    offset = 0
    for module_index, module in enumerate(doc['modules']):
        functions = module['core']['functions']
        if index < offset + len(functions):
            function_index = index - offset
            function = functions[function_index]
            break
        offset += len(functions)
    else:
        return
    path = '/modules/' + str(module_index) + '/core/functions/' + str(function_index)
    origin = {'module_index': module_index, 'module': module['core']['module'],
              'function_index': function_index, 'function': function['name'],
              'path': path, 'kind': 'function', 'inputs': [], 'mapping_grants_admission': False}
    blocks = function['blocks']
    if 'block_index' in context:
        block_index = context['block_index']
        matches = ([block_index] if type(block_index) is int and 0 <= block_index < len(blocks)
                   and blocks[block_index].get('id') == context.get('block') else [])
    else:
        matches = [i for i, block in enumerate(blocks) if block.get('id') == context.get('block')]
    if len(matches) == 1 and 'block' in context:
        block_index = matches[0]
        block = blocks[block_index]
        path += '/blocks/' + str(block_index)
        origin.update(path=path, kind='block')
        operation = context.get('operation')
        if context.get('kind') == 'instruction' and type(operation) is int and 0 <= operation < len(block['ops']):
            origin.update(path=path + '/ops/' + str(operation), kind='instruction')
        elif context.get('kind') == 'terminator' and 'term' in block:
            origin.update(path=path + '/term', kind='terminator')
    error.location = {**context, 'workspace_origin': origin}
    _bind_workspace_input(error, raw, doc['schema'])


def link_workspace(document, *, native, include_provenance=False):
    """Compose every declared function, resolving names only through HIA.

    Module exports are import visibility, not ABI exports. Only entry-module
    exports become public scalar exports; internal cross-module calls can carry
    resource loans. The ordinary whole-Core verifier still checks all resources,
    effects, types, recursion and returned-loan interfaces after substitution.
    """
    if type(include_provenance) is not bool:
        raise CoreModuleRejected("include_provenance must be a bool")
    function_origins = [] if include_provenance else None
    if include_provenance:
        wire, doc, definitions, callsites, source_raw = _encode_workspace(
            document, function_origins=function_origins)
        selected_image = native.image_sha256
    else:
        wire, doc, definitions, callsites, source_raw = encode_workspace(document)
    result = native.run(wire)
    if include_provenance and native.image_sha256 != selected_image:
        raise CoreModuleRejected("native module graph identity changed during materialization")
    _, nm, nf, ni, nc, nx, *_ = struct.unpack_from('<10Q', wire)
    size = 64 + 8 * (nm + ni + nc + nx)
    if len(result) != size:
        raise CoreModuleRejected('invalid Core module result size')
    magic, rm, rf, ri, rc, rx, entry, reserved = struct.unpack_from('<8Q', result)
    if (magic, rm, rf, ri, rc, rx, reserved) != (RESULT, nm, nf, ni, nc, nx, 0) or entry >= nm:
        raise CoreModuleRejected('invalid Core module result header')
    order = struct.unpack_from('<' + str(nm) + 'Q', result, 64)
    targets = struct.unpack_from('<' + str(ni + nc) + 'Q', result, 64 + 8 * nm)
    public_targets = struct.unpack_from('<' + str(nx) + 'Q', result, 64 + 8 * (nm + ni + nc))
    if (sorted(order) != list(range(nm)) or any(t >= nf for t in targets)
            or any(t != NONE and t >= nf for t in public_targets)):
        raise CoreModuleRejected('invalid Core module result indexes')
    # HIA selected the entry-module public targets using exact source names.
    # Copy those declarations verbatim through Core and the native ELF emitter;
    # do not turn a source ABI into a caller-visible generated fN ABI. Internal
    # names are only capture-avoiding materialization, never a second resolver.
    public_indexes = [t for t in public_targets if t != NONE]
    public_names = {t: definitions[t]['name'] for t in public_indexes}
    used_names = set(public_names.values())
    linked_names = []
    for fi in range(nf):
        if fi in public_names:
            linked_names.append(public_names[fi])
            continue
        suffix = fi
        while 'f' + str(suffix) in used_names:
            suffix += 1
        name = 'f' + str(suffix)
        used_names.add(name)
        linked_names.append(name)
    if include_provenance:
        linked, origin_nodes, inventory = _materialize_with_origins(
            definitions, function_origins, linked_names)
        origin_calls = []
    else:
        linked = copy.deepcopy(definitions)
        for fi, fn in enumerate(linked): fn['name'] = linked_names[fi]
    for call_index, ((fi, bi, oi), target) in enumerate(zip(callsites, targets[ni:])):
        linked[fi]['blocks'][bi]['ops'][oi]['attrs']['function'] = linked_names[target]
        if include_provenance:
            origin_calls.append({
                "native_call_index": call_index, "native_target_function_index": target,
                "source_path": f"{_function_source_path(function_origins[fi])}/blocks/{bi}/ops/{oi}",
                "linked_path": f"/functions/{fi}/blocks/{bi}/ops/{oi}",
                "provider_source_path": _function_source_path(function_origins[target]),
                "provider_linked_path": f"/functions/{target}",
            })
    public = [linked_names[t] for t in public_indexes]
    candidate = {'schema': doc['modules'][0]['core']['schema'], 'module': 'core_workspace', 'functions': linked, 'exports': public}
    try:
        verified = verify_program(candidate)
    except HIAProgramRejected as error:
        _locate_workspace_refusal(error, doc, source_raw, linked_names)
        raise
    receipt = {
        'schema': 'hepta.hia.core-workspace-link.v1', 'status': 'VERIFIED_UNPUBLISHED',
        'workspace_sha256': sha256(source_raw).hexdigest(), 'linked_core_sha256': verified.sha256,
        'module_order': list(order), 'entry_module_index': entry, 'native_image_sha256': native.image_sha256,
        'function_names': [{'module_index': row[0], 'source_name': fn['name'], 'linked_name': linked_names[i]}
                           for i, (row, fn) in enumerate(zip(struct.iter_unpack('<4Q', wire[80 + nm * 32:80 + (nm + nf) * 32]), definitions))],
        'public_export_names': public,
        'original_external_export_names_preserved': True,
        'host_JSON_Core_materialization_verification_and_build_bridge': True,
        'high_level_Hepta_resolver_used': False, 'reference_module_policy_fallback': False,
        'nominal_type_linking_package_filesystem_locks_native_install': 'OPEN',
        'whole_native_workspace_qualified': False, 'production_activated': False,
    }
    if include_provenance:
        # The map becomes observable only after whole-Core admission succeeds.
        expected_nodes = sum(inventory.values())
        if (inventory["functions"] != nf or inventory["blocks"] != inventory["terminators"]
                or len(origin_nodes) != expected_nodes or len(origin_calls) != nc):
            raise CoreModuleRejected("incomplete module materialization origin inventory")
        receipt["structural_origin"] = {
            "schema": "hepta.hia.core-workspace-origin.v1",
            "source_schema": doc["schema"], "workspace_input_sha256": sha256(source_raw).hexdigest(),
            "materialization_workspace_schema": doc["schema"],
            "materialization_workspace_sha256": sha256(source_raw).hexdigest(),
            "linked_core_sha256": verified.sha256,
            "native_graph_input_sha256": sha256(wire).hexdigest(),
            "native_graph_result_sha256": sha256(result).hexdigest(),
            "native_image_sha256": selected_image,
            "inventory": {**inventory, "call_sites": nc, "nodes": expected_nodes},
            "nodes": origin_nodes, "calls": origin_calls,
            "claims": {"complete_structural_inventory": True, "whole_core_admission_checked": True,
                       "source_byte_spans": False, "machine_locations": False,
                       "second_name_resolution": False},
        }
    return verified, receipt
