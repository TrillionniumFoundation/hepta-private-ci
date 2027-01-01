"""Finite HIA module objects and the existing HIA ELF linker.

HIA owns name/dependency resolution, each actual module's scalar type checking,
instruction bytes, signature-coded internal names, ELF objects and linking.
Python retains JSON/Core admission, mechanical framing and file publication.
Public source-tree builds retain the complete source contract; the separate
installed entry requires the issued worker and its three fixed scalar owners.
No fabricated import definitions, host call stubs or output execution API.
"""
from __future__ import annotations
import copy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct

from .hia_agent_assembly import _render_assembly_document
from .hia_core_module_graph_native import link_workspace
from .hia_program_tools import bounded_json_wire, decode_json
from .hia_scalar_module_object_native import (
    LIMIT, MAGIC, PROFILE, HELPER_MAGIC, HELPER_PROFILE, NATIVE_RENDER_PROFILE,
    ModuleImageSelection,
)

TYPE_CODES = {'u64': 1, 'usize': 2, 'u32': 3, 'u8': 4, 'bool': 5, 'u16': 10}
OPS = frozenset(('const', 'int.add.wrap', 'int.sub.wrap', 'int.mul.wrap',
                 'bit.and', 'bit.or', 'bit.xor', 'call'))


def _name_bytes(value):
    if type(value) is not str:
        raise ValueError('module identities must be strings')
    try:
        raw = value.encode('ascii')
    except UnicodeError as exc:
        raise ValueError('module identities must be ASCII') from exc
    if not 1 <= len(raw) <= 128:
        raise ValueError('module identities exceed the existing name bound')
    return raw


def _declared_effect_mask(effects):
    bits = {'read': 2, 'write': 4, 'trap': 8}
    if (type(effects) is not list or any(type(e) is not str or e not in bits for e in effects)
            or len(effects) != len(set(effects))):
        raise ValueError('helper module supports only unique read/write/trap declarations')
    return sum(bits[e] for e in effects)


def module_packet(module, imports, exports, source):
    return _module_packet(module, imports, exports, source, helper_v2=False)


def _module_packet(module, imports, exports, source, *, helper_v2):
    """Marshal either fixed packet version; native HIA checks every field/body."""
    if type(helper_v2) is not bool:
        raise ValueError("a fixed module profile is required")
    module_raw = _name_bytes(module)
    if (type(imports) is not list or len(imports) > 127
            or type(exports) is not list or len(exports) > 128
            or type(source) is not bytes or not 0 < len(source) <= LIMIT):
        raise ValueError('outside finite typed module framing')
    data = bytearray(struct.pack('<8Q', HELPER_MAGIC if helper_v2 else MAGIC,
                                 2 if helper_v2 else 1, len(module_raw),
                                 len(imports), len(exports), len(source), 0, 0))
    data.extend(module_raw)
    for item in imports:
        fields = {'alias', 'module', 'symbol', 'params', 'returns'}
        if helper_v2:
            fields.add('effects')
        if type(item) is not dict or set(item) != fields:
            raise ValueError('invalid exact typed import fields')
        alias, target, symbol = (_name_bytes(item[k]) for k in ('alias', 'module', 'symbol'))
        params, returns = item['params'], item['returns']
        if (type(params) is not list or len(params) > 16 or type(returns) is not list
                or len(returns) != 1 or any(type(t) is not str or t not in TYPE_CODES for t in params + returns)):
            raise ValueError('only a complete finite scalar import signature is supported')
        codes = [TYPE_CODES[t] for t in params]
        words = [len(alias), len(target), len(symbol), len(codes),
                 TYPE_CODES[returns[0]], *codes, *([0] * (16 - len(codes)))]
        if helper_v2:
            words.append(_declared_effect_mask(item['effects']))
        data.extend(struct.pack('<22Q' if helper_v2 else '<21Q', *words))
        data.extend(alias + target + symbol)
    for item in exports:
        if type(item) is not dict or set(item) != {'local', 'symbol'}:
            raise ValueError('invalid exact typed export fields')
        local, symbol = _name_bytes(item['local']), _name_bytes(item['symbol'])
        data.extend(struct.pack('<2Q', len(local), len(symbol)))
        data.extend(local + symbol)
    data.extend(source)
    if len(data) > LIMIT:
        raise OverflowError('module frame exceeds unchanged 1 MiB source capacity')
    return bytes(data)


def _finite_source(checked):
    document = checked.as_dict()
    if document['schema'] != 'hepta.hia.program.v8':
        raise ValueError('typed module v1 requires actual primitive Core v8')
    for fn in document['functions']:
        if (fn['effects'] != [] or 'return_loans' in fn or len(fn['params']) > 16
                or len(fn['returns']) != 1 or fn['returns'][0] not in TYPE_CODES
                or any(p['type'] not in TYPE_CODES for p in fn['params'])
                or len(fn['blocks']) != 1):
            raise ValueError('typed module v1 requires pure one-block scalar functions')
        block = fn['blocks'][0]
        if block['term']['op'] != 'ret' or any(op['op'] not in OPS for op in block['ops']):
            raise ValueError('unsupported typed module instruction or control flow')
        for op in block['ops']:
            if (len(op['out']) != 1 or op['out'][0]['type'] not in TYPE_CODES
                    or (op['op'] == 'call' and op['attrs']['function'] == fn['name'])):
                raise ValueError('typed module v1 rejects resources, multiple results and recursion')
    return document


def _frames(raw, checked, graph_receipt, *, helper_v2=False,
            native_frontend=None, selected_images=(), native_packet=False):
    """Copy already resolved definitions; never perform fallback name policy."""
    if type(native_packet) is not bool or (native_packet and (
            not helper_v2 or native_frontend is None)):
        raise ValueError("native packet framing requires its fixed helper frontend")
    original = decode_json(raw)
    if helper_v2:
        from .hia_scalar_helper_modules import _finite_helper_source
        linked = _finite_helper_source(checked)
    else:
        linked = _finite_source(checked)
    rows = graph_receipt['function_names']
    functions = linked['functions']
    if len(rows) != len(functions) or len(original['modules']) > 64:
        raise ValueError('outside existing linker object capacity')
    # The unique linked names were chosen by the native graph's result through
    # its original materializer. These lookups only copy that admitted mapping.
    by_linked = {fn['name']: i for i, fn in enumerate(functions)}
    if len(by_linked) != len(functions):
        raise ValueError('resolved function identity differs')
    for row, fn in zip(rows, functions, strict=True):
        if row['linked_name'] != fn['name']:
            raise ValueError('native graph receipt and actual Core differ')
    result = []
    entry_index = graph_receipt['entry_module_index']
    for mi, module in enumerate(original['modules']):
        indexes = [i for i, row in enumerate(rows) if row['module_index'] == mi]
        if not indexes:
            raise ValueError('typed module requires a real local body')
        selected = [copy.deepcopy(functions[i]) for i in indexes]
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
                    'params': [p['type'] for p in target_fn['params']],
                    'returns': list(target_fn['returns']),
                })
                if helper_v2:
                    imports[-1]['effects'] = list(target_fn['effects'])
        if len(indexes) + len(imports) > 128:
            raise ValueError('module definitions plus typed imports exceed 128 records')
        original_to_linked = {rows[i]['source_name']: rows[i]['linked_name'] for i in indexes}
        exports = [{'local': original_to_linked[name], 'symbol': name}
                   for name in module['exports']]
        source_document = {'schema': linked['schema'], 'module': module['core']['module'],
                           'functions': selected}
        if mi == entry_index:
            source_document['exports'] = list(graph_receipt['public_export_names'])
        # This renderer explicitly grants no VerifiedProgram. The exact real
        # whole workspace was admitted above; imports remain declarations and
        # are reparsed/checked by the native module compiler, never stub bodies.
        source_json = None
        packet_json = None
        if native_packet:
            from .hia_scalar_helper_module_frontend_native import INPUT_SCHEMA, packet_assembly
            # Original names/type/effect strings, never host-assigned codes or
            # lengths. The selected HIA image renders and frames these bytes.
            packet_json = bounded_json_wire({
                'schema': INPUT_SCHEMA, 'imports': imports, 'exports': exports,
                'core': source_document,
            }, 8 << 20)
            for selected in selected_images:
                selected.check()
            packet = native_frontend.native.pack_module(
                packet_json, output_profile='elf' if 'exports' in source_document else 'flat')
            for selected in selected_images:
                selected.check()
            source = packet_assembly(packet)
        else:
            source_json = None
            if native_frontend is None:
                source = _render_assembly_document(source_document).encode()
            else:
                # This image represents the real partial module document; it does
                # not invent imported bodies or grant VerifiedProgram authority.
                # The existing typed HIA object producer checks those declarations
                # against actual local bodies and the linker matches full symbols.
                source_json = bounded_json_wire(source_document, 8 << 20)
                for selected in selected_images:
                    selected.check()
                source = native_frontend.native.render(
                    source_json, output_profile='elf' if 'exports' in source_document else 'flat')
                for selected in selected_images:
                    selected.check()
            packet = _module_packet(module['core']['module'], imports, exports, source,
                                    helper_v2=helper_v2)
        row = {'module_index': mi, 'module': module['core']['module'],
               'imports': imports, 'exports': exports, 'source': source, 'packet': packet}
        if source_json is not None:
            row['source_json'] = source_json
        if packet_json is not None:
            row['packet_json'] = packet_json
        result.append(row)
    return linked, result


_INSTALLED_TYPED_PROFILE = 'hepta.hia.agent.typed-scalar-workspace-elf.v1'
_INSTALLED_TYPED_SOURCE_SCOPE = 'installed-worker-and-three-typed-module-owners.v1'


def _current_installed_scalar_scope():
    """Resolve only the currently issued fixed worker composition, never a callback."""
    from .hia_native_helpers import require_typed_workspace_composition
    from .hia_typed_workspace_producer import selected_typed_workspace_producer
    composition = require_typed_workspace_composition()
    producer = selected_typed_workspace_producer()
    if (producer is None or producer.composition is not composition
            or producer.profile != _INSTALLED_TYPED_PROFILE
            or composition.profile != _INSTALLED_TYPED_PROFILE):
        raise ValueError('typed installed build requires the selected current worker composition')
    producer.check_selection()
    composition.check()
    selections = composition.selections
    if (type(selections) is not tuple or len(selections) != 3
            or any(type(selected) is not ModuleImageSelection for selected in selections)):
        raise ValueError('typed installed build requires exactly three fixed module selections')
    identities = tuple(dict(selected.identity) for selected in selections)
    if (tuple(identity['role'] for identity in identities) != ('graph', 'object', 'linker')
            or type(composition.compiler_sha256) is not str
            or re.fullmatch('[0-9a-f]{64}', composition.compiler_sha256) is None
            or any(identity['compiler_sha256'] != composition.compiler_sha256
                   for identity in identities)):
        raise ValueError('typed installed module roles or compiler identity differ')
    return composition, producer


def _capture_installed_scalar_scope():
    from .hia_agent_contract import installation_manifest
    composition, producer = _current_installed_scalar_scope()
    installation = installation_manifest()
    if (type(installation) is not dict
            or set(installation) != {'worker_sha256', 'backend_sha256', 'catalog_sha256'}
            or any(type(value) is not str or re.fullmatch('[0-9a-f]{64}', value) is None
                   for value in installation.values())):
        raise ValueError('the actual issued installed worker/catalog/backend identity is required')
    if producer.backend_identity(installation['worker_sha256']) != installation['backend_sha256']:
        raise ValueError('installed backend identity does not select the current typed producer')
    after_composition, after_producer = _current_installed_scalar_scope()
    if after_composition is not composition or after_producer is not producer:
        raise ValueError('typed installed composition changed while capturing its source identity')
    binding = {
        'schema': 'hepta.hia.typed-scalar-installed-source.v1',
        'source_scope': _INSTALLED_TYPED_SOURCE_SCOPE,
        'producer_profile': _INSTALLED_TYPED_PROFILE,
        'module_object_profile': PROFILE,
        'target_triple': 'x86_64-unknown-linux-gnu',
        'object_format': 'elf',
        'installation': dict(installation),
        'native_images': [dict(selected.identity) for selected in composition.selections],
        'compiler_sha256': composition.compiler_sha256,
    }
    return composition, producer, binding


def _check_module_images(selections, installed_scope=None):
    if installed_scope is not None:
        captured_composition, captured_producer, captured_binding = installed_scope
        composition, producer, current_binding = _capture_installed_scalar_scope()
        if (composition is not captured_composition or producer is not captured_producer
                or current_binding != captured_binding
                or len(selections) != 3
                or any(a is not b for a, b in zip(
                    selections, composition.selections, strict=True))
                or [dict(selected.identity) for selected in selections]
                    != captured_binding['native_images']
                or composition.compiler_sha256 != captured_binding['compiler_sha256']):
            raise ValueError('typed installed composition identity changed')
    for selected in selections:
        selected.check()


def _check_installed_scalar_source(installed_scope):
    # The same fixed check covers owner custody and all actual installed digests.
    composition, _producer, _binding = installed_scope
    _check_module_images(composition.selections, installed_scope)


def _prepare_scalar_module_workspace(document, entry, selections, *, helper_v2,
                                     native_render=False, native_packet=False,
                                     expected_canonical_core=None,
                                     installed_scope=None):
    raw = bounded_json_wire(document, 8 << 20) if type(document) is not bytes else document
    if len(raw) > 8 << 20:
        raise ValueError('workspace exceeds original 8 MiB input')
    _check_module_images(selections, installed_scope)
    checked, graph_receipt = link_workspace(raw, native=selections[0].native)
    if (expected_canonical_core is not None
            and checked.canonical_bytes != expected_canonical_core):
        raise ValueError('fresh typed workspace Core differs from the retained canonical candidate')
    linked, frames = _frames(
        raw, checked, graph_receipt, helper_v2=helper_v2,
        native_frontend=selections[3] if native_render else None,
        selected_images=selections if native_render else (), native_packet=native_packet)
    entry_bytes = _scalar_workspace_entry(linked, graph_receipt, entry)
    return raw, checked, graph_receipt, frames, entry_bytes


def _scalar_workspace_entry(linked, graph_receipt, entry):
    entry_bytes = _name_bytes(entry)
    public = graph_receipt['public_export_names']
    entry_fn = next((fn for fn in linked['functions'] if fn['name'] == entry), None)
    if entry not in public or entry_fn is None or entry_fn['params']:
        raise ValueError('existing native linker entry must be an explicit zero-argument scalar export')
    return entry_bytes


def _emit_scalar_module_workspace(frames, entry_bytes, selections, installed_scope=None):
    objects = []
    for row in frames:
        _check_module_images(selections, installed_scope)
        objects.append(selections[1].native.emit_module(row['packet']))
    _check_module_images(selections, installed_scope)
    executable = selections[2].native.link(tuple(objects), entry_bytes)
    return objects, executable


def _publish_scalar_module_payload(output, raw, checked, graph_receipt, frames, objects, executable):
    if output.exists() or output.is_symlink() or output.parent.resolve(strict=True) != output.parent:
        raise ValueError('typed module publication path changed')
    output.mkdir(mode=0o700)
    with (output / 'workspace.json').open('xb') as stream:
        stream.write(raw)
    with (output / 'linked-core.json').open('xb') as stream:
        stream.write(checked.canonical_bytes)
    retained = []
    for row, obj in zip(frames, objects, strict=True):
        base = 'module-' + str(row['module_index'])
        for suffix, value in (('.hepta', row['source']), ('.packet.bin', row['packet']), ('.o', obj)):
            with (output / (base + suffix)).open('xb') as stream:
                stream.write(value)
        if 'source_json' in row:
            with (output / (base + '.source.json')).open('xb') as stream:
                stream.write(row['source_json'])
        if 'packet_json' in row:
            with (output / (base + '.packet.json')).open('xb') as stream:
                stream.write(row['packet_json'])
        retained.append({k: v for k, v in row.items()
                         if k not in ('source', 'packet', 'source_json', 'packet_json')} | {
            'source_sha256': sha256(row['source']).hexdigest(),
            'packet_sha256': sha256(row['packet']).hexdigest(),
            'object_path': base + '.o', 'object_bytes': len(obj), 'object_sha256': sha256(obj).hexdigest(),
        })
        if 'source_json' in row:
            retained[-1]['native_frontend_input'] = {
                'path': base + '.source.json', 'bytes': len(row['source_json']),
                'sha256': sha256(row['source_json']).hexdigest(),
                'output_profile': 'elf' if row['module_index'] == graph_receipt['entry_module_index'] else 'flat',
                'output_assembly_sha256': sha256(row['source']).hexdigest(),
            }
        if 'packet_json' in row:
            retained[-1]['native_module_frontend_input'] = {
                'path': base + '.packet.json', 'bytes': len(row['packet_json']),
                'sha256': sha256(row['packet_json']).hexdigest(),
                'output_profile': 'elf' if row['module_index'] == graph_receipt['entry_module_index'] else 'flat',
                'output_assembly_sha256': sha256(row['source']).hexdigest(),
                'output_packet_sha256': sha256(row['packet']).hexdigest(),
            }
    executable_path = output / 'linked.elf'
    with executable_path.open('xb') as stream:
        stream.write(executable)
    return retained, executable_path


def _scalar_module_build_record(raw, checked, graph_receipt, identities, source_snapshot,
                                retained, entry, executable, objects, frames, *,
                                helper_v2, native_render, native_packet=False):
    # Producing an executable object does not authorize running it.
    record = {
        'schema': ('hepta.hia.typed-scalar-helper-module-build.v2' if helper_v2
                   else 'hepta.hia.typed-scalar-module-build.v1'),
        'profile': HELPER_PROFILE if helper_v2 else PROFILE,
        'status': 'NATIVE_MODULE_OBJECTS_LINKED_UNEXECUTED',
        'workspace_sha256': sha256(raw).hexdigest(), 'core_sha256': checked.sha256,
        'native_graph_receipt': graph_receipt, 'native_images': identities,
        'compiler_sha256': identities[0]['compiler_sha256'], 'source_manifest': source_snapshot,
        'modules': retained, 'entry': entry, 'executable_sha256': sha256(executable).hexdigest(),
        'native_entries': {'graph': 1, 'module_object': len(objects), 'linker': 1},
        'type_interface_match_owner': 'HIA-signature-coded-symbols-and-HIA-linker',
        'host_JSON_Core_admission_framing_filesystem_custody': True,
        'fake_import_bodies': False, 'host_instruction_or_relocation_emission': False,
        'target_executed': False, 'all_input_refinement_proved': False,
        'general_module_ABI': False, 'default_MCP_or_compiler_activated': False,
    }
    if helper_v2:
        record['declared_effect_mask_part_of_interface'] = True
        record['body_memory_resource_CFG_operations_supported'] = False
        record['declared_effects_erased'] = False
    if native_render and not native_packet:
        record['schema'] = 'hepta.hia.typed-scalar-helper-native-render-build.v3'
        record['profile'] = NATIVE_RENDER_PROFILE
        record['module_object_profile'] = HELPER_PROFILE
        record['native_entries']['core_frontend'] = len(frames)
        record['host_assembly_text_rendering'] = False
        record['frontend_grants_semantic_admission'] = False
        record['partial_module_imports_rechecked_by_HIA_object_owner'] = True
        record['native_frontend_identity'] = identities[3]
    if native_packet:
        from .hia_scalar_helper_module_frontend_native import PROFILE as PACKET_PROFILE
        record['schema'] = 'hepta.hia.typed-scalar-helper-native-packet-build.v4'
        record['profile'] = PACKET_PROFILE
        record['module_object_profile'] = HELPER_PROFILE
        record['native_entries']['module_frontend'] = len(frames)
        record['native_module_frontend_identity'] = identities[3]
        del record['host_JSON_Core_admission_framing_filesystem_custody']
        record['host_JSON_Core_admission_module_slicing_and_filesystem_custody'] = True
        record['host_assembly_text_rendering'] = False
        record['host_HIAMODC2_packet_framing'] = False
        record['frontend_grants_semantic_admission'] = False
        record['partial_module_imports_rechecked_by_HIA_object_owner'] = True
    return record


def _write_scalar_module_build_record(output, record):
    with (output / 'build.json').open('x') as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write('\n')


def _build_scalar_workspace(document, destination, *, entry,
                            graph_manifest, graph_manifest_sha256,
                            object_manifest, object_manifest_sha256,
                            linker_manifest, linker_manifest_sha256,
                            helper_v2, frontend_manifest=None,
                            frontend_manifest_sha256=None, native_packet=False):
    if type(helper_v2) is not bool or type(native_packet) is not bool:
        raise ValueError('a fixed module profile is required')
    native_render = frontend_manifest is not None or frontend_manifest_sha256 is not None
    if native_packet and not native_render:
        raise ValueError('the native packet profile requires its explicit frontend image')
    if native_render and (not helper_v2 or frontend_manifest is None
            or type(frontend_manifest_sha256) is not str
            or re.fullmatch('[0-9a-f]{64}', frontend_manifest_sha256) is None):
        raise ValueError('native helper rendering requires its complete explicit frontend selection')
    if any(key.startswith('HEPTA_HIA_') and key.endswith('_MANIFEST')
           for key in os.environ):
        raise ValueError('typed scalar module profile cannot mix ambient native helper selections')
    output = Path(destination)
    if (not output.is_absolute() or output.exists() or output.is_symlink()
            or output.parent.resolve(strict=True) != output.parent):
        raise ValueError('a new absolute output under an existing non-symlink parent is required')
    from tools.build_hia_json_preflight import current_sources
    source_snapshot = current_sources()
    selections = (
        ModuleImageSelection('graph', graph_manifest, graph_manifest_sha256),
        ModuleImageSelection('helper-object' if helper_v2 else 'object',
                             object_manifest, object_manifest_sha256),
        ModuleImageSelection('linker', linker_manifest, linker_manifest_sha256),
    )
    if native_render:
        selections += (ModuleImageSelection(
            'helper-module-frontend' if native_packet else 'core-frontend',
            frontend_manifest, frontend_manifest_sha256),)
    identities = tuple(dict(s.identity) for s in selections)
    if len({value['compiler_sha256'] for value in identities}) != 1:
        raise ValueError('all four native module roles require the same compiler SHA256'
                         if native_render else
                         'all three native module roles require the same compiler SHA256')
    raw, checked, graph_receipt, frames, entry_bytes = _prepare_scalar_module_workspace(
        document, entry, selections, helper_v2=helper_v2, native_render=native_render,
        native_packet=native_packet)
    objects, executable = _emit_scalar_module_workspace(frames, entry_bytes, selections)
    if current_sources() != source_snapshot:
        raise ValueError('typed module build source authority changed')
    _check_module_images(selections)
    retained, executable_path = _publish_scalar_module_payload(
        output, raw, checked, graph_receipt, frames, objects, executable)
    record = _scalar_module_build_record(
        raw, checked, graph_receipt, identities, source_snapshot,
        retained, entry, executable, objects, frames,
        helper_v2=helper_v2, native_render=native_render, native_packet=native_packet)
    _check_module_images(selections)
    if current_sources() != source_snapshot:
        raise ValueError('source authority changed during publication')
    _write_scalar_module_build_record(output, record)
    return executable_path


def admit_installed_scalar_workspace(raw: bytes, *, entry: str):
    """Admit one actual workspace under the selected installed three-owner scope.

    The graph entry is called for this input. The original finite framing and
    entry checks are performed, but no module object or linker entry is called.
    This does not grant machine-code equivalence or output execution authority.
    """
    if type(raw) is not bytes:
        raise ValueError('installed typed workspace admission requires retained raw bytes')
    installed_scope = _capture_installed_scalar_scope()
    selections = installed_scope[0].selections
    _raw, checked, graph_receipt, _frames_result, _entry_bytes = _prepare_scalar_module_workspace(
        raw, entry, selections, helper_v2=False, installed_scope=installed_scope)
    _check_installed_scalar_source(installed_scope)
    return checked, graph_receipt, installed_scope[2]


def build_installed_scalar_workspace(raw: bytes, destination, *, entry: str,
                                     expected_canonical_core: bytes):
    """Build data only from an issued installed scope and an exact retained Core.

    No caller supplies an owner selection, identity, source snapshot or callback.
    This separate scope never substitutes for the source-tree current_sources
    contract and never runs the generated ELF.
    """
    if type(raw) is not bytes or type(expected_canonical_core) is not bytes or not expected_canonical_core:
        raise ValueError('installed typed build requires retained workspace and canonical Core bytes')
    output = Path(destination)
    if (not output.is_absolute() or output.exists() or output.is_symlink()
            or output.parent.resolve(strict=True) != output.parent):
        raise ValueError('a new absolute output under an existing non-symlink parent is required')
    installed_scope = _capture_installed_scalar_scope()
    selections = installed_scope[0].selections
    identities = tuple(dict(selected.identity) for selected in selections)
    raw, checked, graph_receipt, frames, entry_bytes = _prepare_scalar_module_workspace(
        raw, entry, selections, helper_v2=False,
        expected_canonical_core=expected_canonical_core, installed_scope=installed_scope)
    objects, executable = _emit_scalar_module_workspace(
        frames, entry_bytes, selections, installed_scope=installed_scope)
    _check_installed_scalar_source(installed_scope)
    retained, executable_path = _publish_scalar_module_payload(
        output, raw, checked, graph_receipt, frames, objects, executable)
    record = _scalar_module_build_record(
        raw, checked, graph_receipt, identities, None,
        retained, entry, executable, objects, frames,
        helper_v2=False, native_render=False)
    del record['source_manifest']
    record.update(
        schema='hepta.hia.typed-scalar-module-installed-build.v1',
        producer_profile=_INSTALLED_TYPED_PROFILE,
        installed_binding=installed_scope[2],
        ordinary_mcp_producer_selected=True,
    )
    _check_installed_scalar_source(installed_scope)
    _write_scalar_module_build_record(output, record)
    _check_installed_scalar_source(installed_scope)
    return executable_path



def build_scalar_workspace(document, destination, *, entry,
                           graph_manifest, graph_manifest_sha256,
                           object_manifest, object_manifest_sha256,
                           linker_manifest, linker_manifest_sha256):
    """The original effect-zero v1 profile; no inferred or fallback selection."""
    return _build_scalar_workspace(
        document, destination, entry=entry,
        graph_manifest=graph_manifest, graph_manifest_sha256=graph_manifest_sha256,
        object_manifest=object_manifest, object_manifest_sha256=object_manifest_sha256,
        linker_manifest=linker_manifest, linker_manifest_sha256=linker_manifest_sha256,
        helper_v2=False)
