"""Explicit repository-installed, development-only module compiler selection.

The legacy selector and its exact four-source contract remain unchanged. This
outer selector binds the module image, four objects, bridge, source closure and
new native installation observation, then reuses the ordinary sealed-executable
builder and object-only Agent path. Operator pins are not correctness proofs.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct
import time

from .hia_module_import_scope import select_repository_namespaces, check_repository_imports

# This explicit producer is lazily selected by the worker. Bind both namespace
# roots before the direct experiment imports or their tools imports can run.
select_repository_namespaces()

from hepta.hia_compiler_producer import SelfhostProducer
from hepta.hia_producer_scope_state import COMPILER_PRODUCER
from hepta.hia_program_selfhost import (
    SOURCE_FILES as LEGACY_SOURCES, TARGET, _Selection, _decode, _digest, _read,
    SelfhostBuildRejected,
)
from experiments.hia_compiler_modules_v5_install.generate_bridge import template
from experiments.hia_compiler_modules_v5_worker.module_seed import materialization

check_repository_imports()

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 'hepta.audit.module-built-worker-compiler-installation.v2'
PROFILE = 'hepta.audit.module-built-worker-core-json-linux-x86_64.v1'
WORKER_PROFILE = 'module-built-classic-object-development-v1'
PROVENANCE_SCHEMA = 'hepta.audit.module-built-worker-installation-provenance.v2'
LIMIT = 1 << 20
ARCHIVE_SHA = 'd543527385a6eb7c66ef46402e6826d289157cebd528918933df6a2990337123'
MANIFEST_LIMIT = 65536
PROVENANCE_LIMIT = 262144
ORIGINAL_SOURCE_SHA = 'aa97df7c4e635a6723ed4074f1b794ec8a2beab920754d055b8181ed94ac5b8c'
PAYLOAD_SHA = 'f6e05357800db48a5cfc50ae5cca686ffaacf5a17c9334f44e1d6d57e0a00a2d'
IMAGE_SHA = '93e5935307c5fcd08ba3d1714867982e0f35d3f460e0050d59fd42430d9a8c8f'
MODULE_OBSERVATION_SHA = 'b135dc4fc731167eb51e5e7e157269e3d2b9013c0a09acfcb915faa81c0ab7d4'
HISTORICAL_MODULE_SOURCES = (
    "docs/HIA_SELFHOST_CORE_SUPPORT.json",
    "examples/hia_bootstrap/bytesum.hepta",
    "examples/hia_bootstrap/core_module_graph.hepta",
    "examples/hia_bootstrap/selfhost.hepta",
    "experiments/hia_compiler_modules_v4/audit_full_compiler_gap.py",
    "experiments/hia_compiler_modules_v4/generate_compiler_module_v4.py",
    "experiments/hia_compiler_modules_v4/workspace.py",
    "experiments/hia_compiler_modules_v5/generate_compiler_module_v5.py",
    "experiments/hia_compiler_modules_v5/generate_compiler_module_v5_transport.py",
    "experiments/hia_compiler_modules_v5/native_transport_v5.py",
    "experiments/hia_compiler_modules_v5/owned_compiler_adapter.py",
    "experiments/hia_compiler_modules_v5/run_linked_compiler.py",
    "experiments/hia_compiler_modules_v5/run_native_admission.py",
    "experiments/hia_compiler_modules_v5/run_native_pipeline.py",
    "experiments/hia_compiler_modules_v5/run_owner_reproduction.py",
    "experiments/hia_compiler_modules_v5/sources/compiler_module_v5.hepta",
    "experiments/hia_compiler_modules_v5/sources/compiler_module_v5_frontend.hepta",
    "experiments/hia_compiler_modules_v5/sources/compiler_module_v5_linker.hepta",
    "experiments/hia_compiler_modules_v5/workspace_v5.py",
    "hepta/hia_agent_assembly.py",
    "hepta/hia_core_module_graph_image.py",
    "hepta/hia_core_module_graph_native.py",
    "hepta/hia_json_decode_native.py",
    "hepta/hia_json_preflight_native.py",
    "hepta/hia_native_helpers.py",
    "hepta/hia_program.py",
    "hepta/hia_program_aarch64.py",
    "hepta/hia_program_aarch64_direct.py",
    "hepta/hia_program_composite.py",
    "hepta/hia_program_llvm.py",
    "hepta/hia_program_native.py",
    "hepta/hia_program_runtime.py",
    "hepta/hia_program_selfhost.py",
    "hepta/hia_program_shape_native.py",
    "hepta/hia_program_tools.py",
    "hepta/hia_schema.py",
    "tests/hia_borrowed_cfg_owned_adapter.py",
    "tools/generate_hia_selfhost.py",
    "tools/hia_selfhost_bulk.py",
    "tools/hia_selfhost_cases.py",
    "tools/hia_selfhost_child.py",
    "tools/hia_selfhost_contract.py",
    "tools/hia_selfhost_limits.py",
    "tools/hia_selfhost_process_owner.py",
    "tools/qualify_hia_selfhost.py",
)
ENTRY_OFFSET = 676804
OBJECT_SHA = (
    '16a15f665bfc0e114680229ed0cafc2222b3c2071d726bcdd23fd36220652ec9',
    '0644c5282adb0a7b9918f1066a5427a0aff7687a30b7a0b38be331ee2540a023',
    'd19fc77bc331650e03699e02ddd3161da73939bd80497bc285282f429060031c',
    '0a50c376d2f1bfccc3368e2b6ab2986a6a3ed2a5317424af33489f7c71908254',
)
REFERENCE_CLASSIC_SHA = '515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a'
HISTORICAL_SOURCES = {
    'tools/hia_selfhost_contract.py': 'historical-support-contract.py',
    'docs/HIA_SELFHOST_CORE_SUPPORT.json': 'historical-support-contract.json',
}
EXPERIMENT = 'experiments/hia_compiler_modules_v5_install/'
SOURCE_FILES = tuple(sorted(set(LEGACY_SOURCES) | {
    EXPERIMENT + 'generate_bridge.py', EXPERIMENT + 'bridge_packer.hepta',
    EXPERIMENT + 'selection.py', EXPERIMENT + 'build_installation.py',
    'tools/generate_hia_core_json_cli.py', 'tools/generate_hia_selfhost.py',
    'tools/hia_selfhost_limits.py', 'tools/hia_selfhost_process_owner.py',
    'tools/hia_selfhost_child.py', 'tools/qualify_hia_selfhost.py',
    'tools/hia_selfhost_contract.py', 'tools/hia_selfhost_bulk.py',
    'tools/hia_selfhost_cases.py', 'tests/hia_borrowed_cfg_owned_adapter.py',
    'examples/hia_bootstrap/bytesum.hepta', 'examples/hia_bootstrap/core_module_graph.hepta',
    'experiments/hia_compiler_modules_v4/audit_full_compiler_gap.py',
    'experiments/hia_compiler_modules_v4/generate_compiler_module_v4.py',
    'experiments/hia_compiler_modules_v4/workspace.py',
    'experiments/hia_compiler_modules_v5/generate_compiler_module_v5.py',
    'experiments/hia_compiler_modules_v5/generate_compiler_module_v5_transport.py',
    'experiments/hia_compiler_modules_v5/native_transport_v5.py',
    'experiments/hia_compiler_modules_v5/owned_compiler_adapter.py',
    'experiments/hia_compiler_modules_v5/run_linked_compiler.py',
    'experiments/hia_compiler_modules_v5/run_native_admission.py',
    'experiments/hia_compiler_modules_v5/run_native_pipeline.py',
    'experiments/hia_compiler_modules_v5/run_owner_reproduction.py',
    'experiments/hia_compiler_modules_v5/workspace_v5.py',
    'experiments/hia_compiler_modules_v5/sources/compiler_module_v5.hepta',
    'experiments/hia_compiler_modules_v5/sources/compiler_module_v5_frontend.hepta',
    'experiments/hia_compiler_modules_v5/sources/compiler_module_v5_linker.hepta',
    'hepta/hia_agent_assembly.py', 'hepta/hia_core_module_graph_image.py',
    'hepta/hia_core_module_graph_native.py', 'hepta/hia_json_decode_native.py',
    'hepta/hia_json_preflight_native.py', 'hepta/hia_native_helpers.py',
    'hepta/hia_program.py', 'hepta/hia_program_aarch64.py',
    'hepta/hia_program_aarch64_direct.py', 'hepta/hia_program_composite.py',
    'hepta/hia_program_llvm.py', 'hepta/hia_program_native.py',
    'hepta/hia_program_runtime.py', 'hepta/hia_program_selfhost.py',
    'hepta/hia_program_shape_native.py', 'hepta/hia_program_tools.py',
    'hepta/hia_schema.py', 'hepta/hia_compiler_producer.py',
    'hepta/hia_producer_scope_state.py', 'hepta/hia_agent_service.py',
    'hepta/hia_module_compiler_producer.py', 'hepta/hia_agent_worker.py',
    'hepta/hia_module_import_scope.py',
    'experiments/hia_compiler_modules_v5_worker/build_worker_installation.py',
    'experiments/hia_compiler_modules_v5_worker/module_seed.py',
}))
IMAGE_FILES = (
    'f0.native.linked', *(f'compiler_part_{i}.native.o' for i in range(4)),
    'bridge-packer.image.bin', 'frontend.image.bin', 'cli-packer.image.bin',
    'adapted-compiler.image.bin', 'hia-core-json', 'reference-classic.image.bin',
)
RECORD_FILES = ('module-observation.json', 'build-observations.json',
                'historical-support-contract.py', 'historical-support-contract.json', 'native-owner.json')


def digest(raw):
    return sha256(raw).hexdigest()


def source_pins():
    return {name: digest((ROOT / name).read_bytes()) for name in SOURCE_FILES}


def fail(message):
    raise SelfhostBuildRejected('E_HIA_MODULE_INSTALLATION', message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def same_json(left, right):
    try:
        return type(left) is type(right) and canonical(left) == canonical(right)
    except (TypeError, ValueError, RecursionError):
        return False


def check_layout(files, provenance, legacy):
    """Recheck exact retained layout and provenance; never emit an executable."""
    payload = files['f0.native.linked']
    if digest(payload) != PAYLOAD_SHA or digest(payload[:-256]) != IMAGE_SHA:
        fail('only the retained complete original 126-function module compiler is admitted')
    for i, expected in enumerate(OBJECT_SHA):
        if digest(files[f'compiler_part_{i}.native.o']) != expected:
            fail('a retained original compiler module object differs')
    if digest(files['module-observation.json']) != MODULE_OBSERVATION_SHA:
        fail('historical module observation differs from its exact archived bytes')
    observation = _decode(files['module-observation.json'])
    if (observation.get('schema') != 'hepta.audit.compiler-v5-owner-reproduction.v1'
            or observation.get('status') != 'LINKED_COMPILER_REBUILT_ALL_NATIVE_OWNERS_AND_FULL_COMPILER_PASS'
            or observation.get('original_functions_rewritten') is not False
            or observation.get('retained_inputs_unchanged') is not True
            or observation.get('full_cold_qualification_passed') is not False):
        fail('exact retained module reproduction observation required')
    recorded_sources = observation.get('source_pins')
    expected_historical = {'/workspace/scratch/bb66f07966d4/selfhost/repo/' + name for name in HISTORICAL_MODULE_SOURCES}
    if (type(recorded_sources) is not dict or set(recorded_sources) != expected_historical
            or any(not _digest(v) for v in recorded_sources.values())):
        fail('module observation lacks its exact 45 source identities')
    for old_name, expected in recorded_sources.items():
        prefix = '/workspace/scratch/bb66f07966d4/selfhost/repo/'
        if not old_name.startswith(prefix):
            fail('module observation uses an unexpected source namespace')
        name = old_name[len(prefix):]
        if name not in SOURCE_FILES:
            fail('module observation has an unbound source: ' + name)
        raw = files[HISTORICAL_SOURCES[name]] if name in HISTORICAL_SOURCES else (ROOT / name).read_bytes()
        if digest(raw) != expected:
            fail('historical module observation source differs: ' + name)
    # These archived inventory files are evidence copies, never imported code.
    # The current files are separately bound by the new installation source map.
    old_contract = files['historical-support-contract.py'].decode('utf-8')
    # These six exact additions only inventory source files. The original R3
    # selector remains unchanged; this new profile binds its current source
    # separately and admits no change to the contract generator's executable
    # logic or the declared compiler semantics.
    inventory_additions = (
        'tools/hia_selfhost_failure_evidence.py',
        'tests/test_hia_selfhost_failure_evidence.py',
        'docs/HIA_SELFHOST_COLD_FAILURE_EVIDENCE.md',
        'docs/HIA_SAFE_CORE_SCALAR_CALLS_V1.md',
        'tests/test_hia_safe_core_calls.py',
        'tests/test_hia_agent_scalar_call_proof.py',
    )
    current_contract = (ROOT / 'tools/hia_selfhost_contract.py').read_text()
    original_contract = current_contract
    for name in inventory_additions:
        line = "    '" + name + "',\n"
        if original_contract.count(line) != 1:
            fail('current source inventory addition is missing or repeated: ' + name)
        original_contract = original_contract.replace(line, '', 1)
    if original_contract != old_contract:
        fail('current support source differs beyond the six explicit inventory additions')
    old_support = _decode(files['historical-support-contract.json'])
    new_support = _decode((ROOT / 'docs/HIA_SELFHOST_CORE_SUPPORT.json').read_bytes())
    old_support['source_identity']['files'] = {}
    new_support['source_identity']['files'] = {}
    if old_support != new_support:
        fail('current declared compiler limits or semantics differ from retained module evidence')
    entry = observation['pipeline']['entry']
    if (entry['payload_sha256'] != PAYLOAD_SHA or entry['image_sha256'] != IMAGE_SHA
            or entry['callable_offset'] != ENTRY_OFFSET
            or entry['parameters'] != ['readbuf', 'mutbuf', 'mutbuf'] or entry['returns'] != ['u32']
            or entry['entry_symbol'] != '.hia_compiler_v5_r6m7m7_r3_e0e_p03.f0'
            or observation['producer_entry'] != entry
            or observation['pipeline']['graph']['functions'] != 126
            or observation['pipeline']['graph']['calls'] != 1805
            or observation['pipeline']['graph']['imports'] != 122):
        fail('retained complete compiler entry or graph identity differs')
    prefix, holes = template()
    reference = bytearray(prefix)
    struct.pack_into('<i', reference, holes['call_displacement'],
                     len(prefix) + ENTRY_OFFSET - holes['call_displacement'] - 4)
    adapted = files['adapted-compiler.image.bin']
    if adapted != bytes(reference) + payload[:-256]:
        fail('native bridge differs from its exact stack/slot/call layout')
    executable = files['hia-core-json']
    from tools.generate_hia_core_json_cli import template as cli_template
    cli_prefix, cli_holes = cli_template()
    cli_prefix = bytearray(cli_prefix)
    frontend = files['frontend.image.bin']
    build = _decode(files['build-observations.json'])
    if (digest(files['reference-classic.image.bin']) != REFERENCE_CLASSIC_SHA
            or build.get('schema') != 'hepta.audit.module-worker-install-native.v1'
            or build.get('status') != 'NATIVE_BRIDGE_AND_CORE_JSON_FILTER_BUILT'
            or build.get('source_pins') != provenance['source_sha256']
            or build.get('module_entry') != entry
            or build.get('all_retained_inputs_unchanged') is not True):
        fail('new native installation observation differs')
    paired = build.get('paired_images')
    if type(paired) is not dict or set(paired) != {'bridge-packer', 'frontend', 'cli-packer'}:
        fail('new frontend and both HIA packers lack paired compiler observations')
    for role in paired:
        row = paired[role]
        if (row.get('image_sha256') != digest(files[role + '.image.bin'])
                or row.get('full_output_equal') is not True or row.get('full_workspace_equal') is not True):
            fail('paired native compiler observation differs: ' + role)
    expected_size = len(cli_prefix) + len(frontend) + len(adapted)
    struct.pack_into('<Q', cli_prefix, 96, expected_size)
    struct.pack_into('<Q', cli_prefix, 104, expected_size)
    struct.pack_into('<I', cli_prefix, cli_holes['profile'], 1)
    struct.pack_into('<i', cli_prefix, cli_holes['frontend'],
                     len(cli_prefix) - cli_holes['frontend'] - 4)
    struct.pack_into('<i', cli_prefix, cli_holes['compiler'],
                     len(cli_prefix) + len(frontend) - cli_holes['compiler'] - 4)
    if executable != bytes(cli_prefix) + frontend + adapted:
        fail('native CLI frontend/bridge/module byte regions or calls differ')
    if (legacy['cold_report_sha256'] is not None
            or legacy['compiler_sha256'] != digest(adapted)
            or legacy['frontend_sha256'] != digest(frontend)
            or legacy['packer_sha256'] != digest(files['cli-packer.image.bin'])
            or legacy['executable_sha256'] != digest(executable)):
        fail('legacy transport pins do not bind this development installation')
    owner = _decode(files['native-owner.json'])
    if (type(owner.get('returncode')) is not int or owner['returncode'] != 0
            or owner.get('timed_out') is not False
            or owner.get('exit_observed_before_deadline') is not True
            or owner.get('cleanup', {}).get('complete') is not True
            or owner['cleanup'].get('observed_echild') is not True
            or owner['cleanup'].get('leader_reaped') is not True
            or owner['cleanup'].get('remaining_direct_children') != []
            or owner['cleanup'].get('errors') != []
            or type(owner.get('qualification_seconds')) is not int or owner['qualification_seconds'] != 20
            or type(owner.get('cleanup_seconds')) is not int or owner['cleanup_seconds'] != 3):
        fail('new native build lacks its completed original owned process')
    expected_inputs = {
        'source_archive_sha256': ARCHIVE_SHA,
        'module_observation_sha256': digest(files['module-observation.json']),
        'reference_classic_sha256': REFERENCE_CLASSIC_SHA,
        'historical_source_copies': HISTORICAL_SOURCES,
        'archive_copy_preserves_original_physical_custody': False,
        'new_execution_uses_fresh_owned_inputs': True,
    }
    recorded_inputs = provenance.get('inputs')
    supplied_materialization = recorded_inputs.get('materialization') if type(recorded_inputs) is dict else None
    if not any(same_json(supplied_materialization, materialization(capsule)) for capsule in (False, True)):
        fail('installation seed materialization differs from either exact admitted format')
    expected_inputs['materialization'] = supplied_materialization
    if not same_json(recorded_inputs, expected_inputs):
        fail('installation input custody and archive identities differ')
    required_scope = installation_scope()
    if not same_json(provenance.get('scope'), required_scope):
        fail('installation scope differs from the explicit development profile')
    expected_layout = {
        'bridge_prefix_bytes': len(prefix), 'bridge_call_displacement_offset': holes['call_displacement'],
        'module_image_bytes': len(payload) - 256, 'module_entry_offset': ENTRY_OFFSET,
        'adapted_entry_target_offset': len(prefix) + ENTRY_OFFSET,
        'module_wrapper_hex': payload[ENTRY_OFFSET:ENTRY_OFFSET + 13].hex(),
        'frontend_offset': len(cli_prefix), 'frontend_bytes': len(frontend),
        'compiler_offset': len(cli_prefix) + len(frontend), 'compiler_bytes': len(adapted),
        'cli_bytes': expected_size, 'compiler_image_sha256': digest(adapted),
        'cli_sha256': digest(executable), 'module_entry': entry,
    }
    if not same_json(provenance.get('layout'), expected_layout):
        fail('installation layout record differs from actual bytes')


def installation_scope():
    return {
        'default_selected': False, 'release_qualified': False,
        'full_cold_qualification_passed': False, 'all_input_refinement_proved': False,
        'whole_worker_self_hosted': False, 'arbitrary_user_module_partitioning': False,
        'compiler_original_functions': 126, 'compiler_original_blocks': 1515,
        'compiler_original_operations': 8141, 'user_compiler_function_limit': 128,
        'user_compiler_operation_limit': 8192, 'output_kind': 'object',
        'execution_authority': False,
        'installation_kind': 'explicit_administrator_repository_checkout',
        'ordinary_cold_gate_replaced': False,
    }


class ModuleSelection:
    def __init__(self, path, expected_sha256):
        path = Path(path).absolute()
        if not _digest(expected_sha256):
            fail('exact lowercase module manifest SHA256 required')
        manifest = _read(path, MANIFEST_LIMIT)
        if digest(manifest.raw) != expected_sha256:
            fail('module installation manifest differs from its operator pin')
        value = _decode(manifest.raw)
        fields = {'schema', 'profile', 'target', 'legacy_manifest_sha256',
                  'provenance_sha256', 'source_sha256', 'qualification'}
        if (type(value) is not dict or set(value) != fields or value['schema'] != SCHEMA
                or value['profile'] != PROFILE or value['target'] != TARGET
                or value['qualification'] != 'development'
                or not _digest(value['legacy_manifest_sha256'])
                or not _digest(value['provenance_sha256'])
                or type(value['source_sha256']) is not dict
                or set(value['source_sha256']) != set(SOURCE_FILES)
                or any(not _digest(v) for v in value['source_sha256'].values())):
            fail('invalid explicit module installation manifest')
        self.snapshots = [(manifest, MANIFEST_LIMIT)]
        for name in SOURCE_FILES:
            snapshot = _read(ROOT / name, LIMIT)
            if digest(snapshot.raw) != value['source_sha256'][name]:
                fail('module installation source differs: ' + name)
            self.snapshots.append((snapshot, LIMIT))
        if value['source_sha256']['examples/hia_bootstrap/selfhost.hepta'] != ORIGINAL_SOURCE_SHA:
            fail('the complete original compiler source was rewritten')
        self.base_path = path.parent / 'compiler-manifest.json'
        self.base = _Selection(self.base_path, value['legacy_manifest_sha256'])
        provenance_file = _read(path.parent / 'installation-provenance.json', PROVENANCE_LIMIT)
        if digest(provenance_file.raw) != value['provenance_sha256']:
            fail('module installation provenance differs')
        self.snapshots.append((provenance_file, PROVENANCE_LIMIT))
        provenance = _decode(provenance_file.raw)
        if (type(provenance) is not dict
                or set(provenance) != {'schema', 'files', 'source_sha256', 'scope', 'inputs', 'layout'}
                or provenance['schema'] != PROVENANCE_SCHEMA
                or provenance['source_sha256'] != value['source_sha256']
                or type(provenance['files']) is not dict
                or set(provenance['files']) != set(IMAGE_FILES + RECORD_FILES)):
            fail('module installation provenance contract differs')
        files = {}
        for name in IMAGE_FILES + RECORD_FILES:
            maximum = LIMIT if name in IMAGE_FILES else PROVENANCE_LIMIT
            snapshot = _read(path.parent / name, maximum)
            if not same_json(provenance['files'][name], {'sha256': digest(snapshot.raw), 'bytes': len(snapshot.raw)}):
                fail('module installation retained file differs: ' + name)
            files[name] = snapshot.raw
            self.snapshots.append((snapshot, maximum))
        check_layout(files, provenance, self.base.value)
        self.value, self.sha256, self.provenance = value, expected_sha256, provenance
        self._metadata_preimage = canonical({'manifest': value, 'provenance': provenance})
        self.check()

    def check(self):
        check_repository_imports()
        if canonical({'manifest': self.value, 'provenance': self.provenance}) != self._metadata_preimage:
            fail('internal module selection metadata changed')
        self.base.check()
        for snapshot, maximum in self.snapshots:
            if _read(snapshot.path, maximum) != snapshot:
                fail('module installation changed during the operation')

    def identity(self):
        self.check()
        return deepcopy({'schema': SCHEMA, 'profile': PROFILE, 'manifest_sha256': self.sha256,
                'provenance_sha256': self.value['provenance_sha256'],
                'source_sha256': self.value['source_sha256'], 'qualification': 'development',
                'linked_payload_sha256': PAYLOAD_SHA, 'linked_image_sha256': IMAGE_SHA,
                'legacy_transport_profile': self.base.value['profile'],
                'scope': self.provenance['scope']})


class ModuleProducer(SelfhostProducer):
    """Same ordinary object-only build path with an additional explicit pin."""
    def __init__(self, manifest, manifest_sha256):
        self.module_selection = ModuleSelection(manifest, manifest_sha256)
        super().__init__(self.module_selection.base_path,
                         self.module_selection.value['legacy_manifest_sha256'])

    def description(self):
        value = super().description()
        value['module_installation'] = self.module_selection.identity()
        return value

    def build(self, program, output, **kwargs):
        deadline = time.monotonic() + kwargs['timeout_seconds']
        self.module_selection.check()
        kwargs['timeout_seconds'] = deadline - time.monotonic()
        result = super().build(program, output, **kwargs)
        result['module_installation'] = self.module_selection.identity()
        if time.monotonic() >= deadline:
            raise SelfhostBuildRejected('E_HIA_SELFHOST_TIMEOUT',
                                        'module installation exhausted the original build deadline')
        return result

    def check_receipt(self, receipt, program, data):
        super().check_receipt(receipt, program, data)
        if not same_json(receipt.get('module_installation'), self.module_selection.identity()):
            fail('retained build receipt belongs to another module installation')


@contextmanager
def module_compiler_scope(manifest, manifest_sha256):
    """Explicit administrator scope; never selected from MCP tool arguments."""
    if COMPILER_PRODUCER.get() is not None:
        fail('another compiler producer is already selected')
    producer = ModuleProducer(manifest, manifest_sha256)
    token = COMPILER_PRODUCER.set(producer)
    try:
        yield producer
    finally:
        COMPILER_PRODUCER.reset(token)

