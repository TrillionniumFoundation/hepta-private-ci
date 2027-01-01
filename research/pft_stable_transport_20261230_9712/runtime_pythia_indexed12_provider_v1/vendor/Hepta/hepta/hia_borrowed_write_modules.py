"""Source-tree writable borrowed v2 build; never execute produced code.

Whole Core is admitted before real per-module source is selected. The HIA
frontend frames it; HIA objects check origin/types and emit actual instructions;
the separate HIA linker resolves typed symbols and publishes the explicit entry
descriptor. Python keeps whole-Core admission, module selection and file custody.
The old scalar and read-only borrowed profiles remain unchanged. The caller
must explicitly request the new write authority. That declaration alone does
not grant memory access: the external adapter must own the one mutable region,
keep its lifetime and exclusion, and construct all actual pointer/length slots.
"""
from __future__ import annotations
import copy
from hashlib import sha256
import os
from pathlib import Path

from .hia_borrowed_modules import _link_borrowed_internal_core
from .hia_program_tools import bounded_json_wire, decode_json
from .hia_native_helpers import native_helpers_scope_active
from .hia_scalar_module_object_native import ModuleImageSelection
from .hia_scalar_modules import (
    _check_module_images, _declared_effect_mask, _publish_scalar_module_payload,
    _write_scalar_module_build_record,
)
from .hia_borrowed_write_native import (
    BUILD_PROFILE, PROFILE, INPUT_SCHEMA, MEMORY_AUTHORITY, BorrowedWriteImageSelection,
    packet_assembly, public_entry_symbol, unpack_linked,
)

SCALAR_TYPES = frozenset(('u64', 'usize', 'u8'))
OPERATIONS = frozenset((
    'const', 'call', 'int.cast', 'buffer.load', 'buffer.store',
    'int.shl.checked', 'int.shr.checked',
    'int.add.wrap', 'int.sub.wrap', 'int.mul.wrap', 'bit.and', 'bit.or', 'bit.xor',
))


def _require_write_authority(value):
    if type(value) is not str or value != MEMORY_AUTHORITY:
        raise ValueError('writable borrowed v2 requires explicit owned-exclusive-mutbuf.v1 authority')


def _finite_borrowed_write_source(checked):
    document = checked.as_dict()
    if document['schema'] != 'hepta.hia.program.v8' or 'exports' in document:
        raise ValueError('borrowed module requires admitted internal Core v8 without scalar exports')
    for fn in document['functions']:
        params = fn['params']
        if (not 1 <= len(params) <= 16 or params[0]['type'] != 'mutbuf'
                or any(param['type'] != 'u64' for param in params[1:])
                or fn['returns'] != ['u64'] or 'return_loans' in fn
                or _declared_effect_mask(fn['effects']) != 14
                or len(fn['blocks']) != 1):
            raise ValueError('borrowed module requires first mutbuf, later u64, mask14 and one block')
        block = fn['blocks'][0]
        if (fn['entry'] != block['id'] or block['params'] != params
                or block['term']['op'] != 'ret'):
            raise ValueError('borrowed module rejects CFG, altered entry slots and resource transfer')
        origin = params[0]['name']
        types = {param['name']: param['type'] for param in params}
        for op in block['ops']:
            opcode, args, outs = op['op'], op['args'], op['out']
            if opcode == 'buffer.store':
                if (outs != [] or len(args) != 3 or args[0] != origin
                        or types.get(args[1]) != 'usize' or types.get(args[2]) != 'u8'
                        or op['attrs'] != {}):
                    raise ValueError('writable store requires the single original mutbuf, usize, u8 and no output')
                continue
            if (opcode not in OPERATIONS or len(outs) != 1
                    or outs[0]['type'] not in SCALAR_TYPES):
                raise ValueError('borrowed module rejects resource outputs and unsupported instructions')
            out_type = outs[0]['type']
            if opcode == 'buffer.load':
                if (len(args) != 2 or args[0] != origin
                        or types.get(args[1]) != 'usize' or out_type != 'u8'):
                    raise ValueError('borrowed load requires the original entry descriptor and usize index')
            elif opcode == 'int.cast':
                pair = (types.get(args[0]), out_type) if len(args) == 1 else ()
                if pair not in (('u64', 'usize'), ('u8', 'u64'), ('u64', 'u8')) or op['attrs'] != {'mode': 'wrap'}:
                    raise ValueError('outside explicit wrap and zero-extension casts')
            elif opcode == 'call':
                if (not args or args[0] != origin or any(types.get(arg) != 'u64' for arg in args[1:])
                        or out_type != 'u64' or op['attrs']['function'] == fn['name']):
                    raise ValueError('borrowed call must pass the original descriptor and u64 arguments')
            elif opcode in ('int.shl.checked', 'int.shr.checked'):
                if len(args) != 2 or any(types.get(arg) != 'u64' for arg in args) or out_type != 'u64':
                    raise ValueError('borrowed checked shift requires two u64 values')
            elif opcode != 'const':
                if len(args) != 2 or any(types.get(arg) != out_type for arg in args):
                    raise ValueError('borrowed scalar operation type mismatch')
            types[outs[0]['name']] = out_type
        values = block['term']['values']
        if len(values) != 1 or types.get(values[0]) != 'u64':
            raise ValueError('borrowed result must be one scalar u64')
    return document


def _borrowed_write_frames(raw, checked, graph_receipt, selections):
    original = decode_json(raw)
    linked = _finite_borrowed_write_source(checked)
    rows, functions = graph_receipt['function_names'], linked['functions']
    if len(rows) != len(functions) or not 1 <= len(original['modules']) <= 64:
        raise ValueError('outside original module object capacity')
    by_linked = {fn['name']: index for index, fn in enumerate(functions)}
    if len(by_linked) != len(functions):
        raise ValueError('native graph resolved duplicate functions')
    for row, fn in zip(rows, functions, strict=True):
        if row['linked_name'] != fn['name']:
            raise ValueError('native graph receipt and admitted Core differ')
    frames = []
    entry_index = graph_receipt['entry_module_index']
    for mi, module in enumerate(original['modules']):
        indexes = [index for index, row in enumerate(rows) if row['module_index'] == mi]
        if not indexes:
            raise ValueError('borrowed module requires a real local body')
        selected = [copy.deepcopy(functions[index]) for index in indexes]
        imports, targets = [], set()
        for fn in selected:
            for operation in fn['blocks'][0]['ops']:
                if operation['op'] != 'call':
                    continue
                target = by_linked[operation['attrs']['function']]
                if rows[target]['module_index'] == mi or target in targets:
                    continue
                targets.add(target)
                target_fn, target_row = functions[target], rows[target]
                imports.append({
                    'alias': target_fn['name'],
                    'module': original['modules'][target_row['module_index']]['core']['module'],
                    'symbol': target_row['source_name'],
                    'params': [param['type'] for param in target_fn['params']],
                    'returns': list(target_fn['returns']), 'effects': list(target_fn['effects']),
                })
        if len(indexes) + len(imports) > 128:
            raise ValueError('module bodies plus typed declarations exceed 128 records')
        names = {rows[index]['source_name']: rows[index]['linked_name'] for index in indexes}
        exports = [{'local': names[name], 'symbol': name} for name in module['exports']]
        core = {'schema': linked['schema'], 'module': module['core']['module'], 'functions': selected}
        if mi == entry_index:
            # This is an unadmitted per-module assembly representation. Its
            # export directive belongs only to the new borrowed object profile,
            # never to the verified internal Core or old public scalar ABI.
            core['exports'] = list(graph_receipt['logical_entry_export_names'])
        wire = bounded_json_wire({
            'schema': INPUT_SCHEMA, 'imports': imports, 'exports': exports, 'core': core,
        }, 8 << 20)
        _check_module_images(selections)
        packet = selections[3].native.pack_module(
            wire, output_profile='elf' if 'exports' in core else 'flat')
        _check_module_images(selections)
        frames.append({
            'module_index': mi, 'module': core['module'], 'imports': imports, 'exports': exports,
            'source': packet_assembly(packet), 'packet': packet, 'packet_json': wire,
        })
    return linked, frames


def build_borrowed_write_workspace(document, destination, *, entry, memory_authority,
                             graph_manifest, graph_manifest_sha256,
                             object_manifest, object_manifest_sha256,
                             linker_manifest, linker_manifest_sha256,
                             frontend_manifest, frontend_manifest_sha256):
    """Compile/link retained data with explicit write intent; grant no storage rights."""
    _require_write_authority(memory_authority)
    if (any(key.startswith('HEPTA_HIA_') and key.endswith('_MANIFEST') for key in os.environ)
            or native_helpers_scope_active()):
        raise ValueError('borrowed module cannot mix any ambient native selection or scope')
    output = Path(destination)
    if (not output.is_absolute() or output.exists() or output.is_symlink()
            or output.parent.resolve(strict=True) != output.parent):
        raise ValueError('a new absolute output under a real existing parent is required')
    from tools.build_hia_json_preflight import current_sources
    source_snapshot = current_sources()
    selections = (
        ModuleImageSelection('graph', graph_manifest, graph_manifest_sha256),
        BorrowedWriteImageSelection('borrowed-write-object', object_manifest, object_manifest_sha256),
        BorrowedWriteImageSelection('borrowed-write-linker', linker_manifest, linker_manifest_sha256),
        BorrowedWriteImageSelection('borrowed-write-module-frontend', frontend_manifest, frontend_manifest_sha256),
    )
    identities = tuple(dict(selected.identity) for selected in selections)
    if len({item['compiler_sha256'] for item in identities}) != 1:
        raise ValueError('all borrowed module owners require the same exact compiler SHA256')
    raw = bounded_json_wire(document, 8 << 20) if type(document) is not bytes else document
    if not raw or len(raw) > 8 << 20:
        raise ValueError('workspace exceeds original 8 MiB input')
    _check_module_images(selections)
    checked, graph_receipt = _link_borrowed_internal_core(raw, native=selections[0].native)
    linked = _finite_borrowed_write_source(checked)
    entry_fn = next((fn for fn in linked['functions'] if fn['name'] == entry), None)
    if entry not in graph_receipt['logical_entry_export_names'] or entry_fn is None:
        raise ValueError('borrowed entry must name the actual public admitted function')
    argc = len(entry_fn['params'])
    entry_symbol = public_entry_symbol(entry, argc)
    # This call repeats only the finite projection of the same VerifiedProgram;
    # it does not repeat graph or whole-Core admission and never fabricates a body.
    _linked, frames = _borrowed_write_frames(raw, checked, graph_receipt, selections)
    objects = []
    for row in frames:
        _check_module_images(selections)
        objects.append(selections[1].native.emit_module(row['packet']))
    objects = tuple(objects)
    _check_module_images(selections)
    payload = selections[2].native.link(objects, entry_symbol, argument_count=argc)
    image, descriptor, abi = unpack_linked(payload, objects, entry_symbol, argc)
    if abi['object_index'] != graph_receipt['entry_module_index']:
        raise ValueError('native entry belongs to a different admitted module')
    if current_sources() != source_snapshot:
        raise ValueError('borrowed build source authority changed')
    _check_module_images(selections)
    retained, image_path = _publish_scalar_module_payload(
        output, raw, checked, graph_receipt, frames, objects, image)
    for name, value in (('linked.borrowed-write.bin', payload), ('entry-abi.bin', descriptor)):
        with (output / name).open('xb') as stream:
            stream.write(value)
    record = {
        'schema': 'hepta.hia.borrowed-write-module-build.v2', 'profile': BUILD_PROFILE,
        'module_object_profile': PROFILE,
        'status': 'NATIVE_BORROWED_WRITE_MODULES_LINKED_UNEXECUTED',
        'workspace_sha256': sha256(raw).hexdigest(), 'core_sha256': checked.sha256,
        'native_graph_receipt': graph_receipt, 'native_images': identities,
        'core_scope': 'complete-internal-resource-core-without-scalar-exports',
        'logical_entry_export_names': list(graph_receipt['logical_entry_export_names']),
        'compiler_sha256': identities[0]['compiler_sha256'],
        'source_manifest': source_snapshot, 'modules': retained,
        'entry': entry, 'entry_symbol': entry_symbol.decode('ascii'),
        'entry_abi': abi,
        'executable_sha256': sha256(image).hexdigest(),
        'linked_payload': {'path': 'linked.borrowed-write.bin', 'bytes': len(payload),
                           'sha256': sha256(payload).hexdigest()},
        'entry_descriptor': {'path': 'entry-abi.bin', 'bytes': len(descriptor),
                             'sha256': sha256(descriptor).hexdigest()},
        'native_entries': {'graph': 1, 'module_frontend': len(frames),
                           'module_object': len(objects), 'borrowed_linker': 1},
        'host_JSON_Core_admission_module_slicing_and_filesystem_custody': True,
        'host_assembly_or_packet_rendering': False,
        'host_instruction_or_relocation_emission': False,
        'frontend_grants_semantic_admission': False,
        'borrowed_pointer_ownership_established': False,
        'memory_authority_requested': memory_authority,
        'memory_authority_established_by_build': False,
        'mutation_semantics': 'one-original-mutbuf-ordered-byte-stores-prefix-visible-on-trap',
        'os_entry_is_borrowed_C_ABI': False, 'os_entry_action': 'trap',
        'target_executed': False, 'all_input_refinement_proved': False,
        'general_resource_or_CFG_ABI': False,
        'ordinary_SysV_ELF_object_compatibility': False,
        'default_MCP_or_compiler_activated': False,
    }
    _check_module_images(selections)
    if current_sources() != source_snapshot:
        raise ValueError('source authority changed during borrowed publication')
    _write_scalar_module_build_record(output, record)
    _check_module_images(selections)
    if current_sources() != source_snapshot:
        raise ValueError('source authority changed after borrowed publication')
    return image_path
