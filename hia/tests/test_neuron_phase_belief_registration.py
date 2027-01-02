#!/usr/bin/env python3
"""Exact Phase registration controls; no native, Rust, or owner execution."""

import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/memory_projection_digest_composition.py"
SPEC = importlib.util.spec_from_file_location("phase_registration_controls", SOURCE)
assert SPEC is not None and SPEC.loader is not None
API = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = API
SPEC.loader.exec_module(API)

ORIGINAL_190 = {
    "hia/toolchain.json": (6404, "84fc6b0d2d7c3f32dff3db4903b60872a3b42e3f6dbdd2425df6d103a6654386"),
    "hia/joint_module_roles.json": (312025, "acebd4801f95ad2716befefc84348a18d365472a56608c5e2062601517f7f110"),
}
ORIGINAL_SOURCES = {
    "hia/memory_projection_digest_composition.py": (8603, "7a4216387035ef15893bc26f2f4119ae2b8f56f631a7437f91962ae37c4ea216"),
    "hia/tests/test_memory_projection_digest_composition.py": (7336, "4e9a67e7d4af11d41583b8ab96209a8f6c0b884ad95aef7b74ed3c6d343c1922"),
    "hia/tests/test_memory_projection_digest_source.py": (17641, "9f159c071fe6b90ebca173bc6abbffc55b9766d4a8ba1202575021f177db22a4"),
}
LAYER_SHA256 = "ee73e04d5f084475911364b0ac1cd51e993e85c2a8cb93af5a3e457d980e25bd"
CALL = """        lock, roles = project_phase_registration(self.root, lock, roles)
        modules, module_roles = lock["modules"], roles["modules"]
"""
SETUP = """        cls.lock, cls.roles = MODULE.project_phase_registration(
            ROOT, cls.lock, cls.roles
        )
"""
ADDED_INPUT_LINES = (
    '  "hia/neuron_phase_belief.hepta",\n',
    '  "hia/tests/test_neuron_phase_belief_registration.py",\n',
)

NATIVE_PROFILE_BLOCK = "        entry_profiles = {'token_budget': 'u64-pair-to-u64-v1', 'prefix_admission': 'u64-pair-to-u64-v1'}\n        if profile == 'current-locked' and 'neuron_phase_belief' in modules:\n            entry_profiles['neuron_phase_belief'] = 'borrowed-buffers-u32-v1'\n"
NATIVE_PROFILE_OLD = "                or lock.get('entry_profiles') != {'token_budget': 'u64-pair-to-u64-v1', 'prefix_admission': 'u64-pair-to-u64-v1'}):"
NATIVE_PROFILE_NEW = "                or lock.get('entry_profiles') != entry_profiles):"


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


# BEGIN EXACT GAUSSIAN192 ORIGINAL CONTROL INVERSES
GAUSSIAN_HELPER_BEFORE = (30084, '8e94e0f28aa260146292e399f70b45b4931e54cd4e21af2e2feeb97376bcba54')
GAUSSIAN_HELPER_AFTER = (97103, '7fdcb6e04a1751830ab66362659e4c0edc3975fc32a72242fa927a73c9efdfe2')
GAUSSIAN_HELPER_BLOCK_SHA256 = '805d1b84f9764994a97ad5d7729f3462a30730b1fb2691203bacb9af3851cccc'
GAUSSIAN_HELPER_OPERATIONS = json.loads('[{"occurrences": 1, "previous_text": "        return project_main3d7_source(path, content)\\n", "current_text": "        return project_main3d7_source(\\n            path, project_gaussian_source(path, content))\\n"}, {"occurrences": 1, "previous_text": "            content = project_main3d7_source(path, content)\\n", "current_text": "            content = project_main3d7_source(\\n                path, project_gaussian_source(path, content))\\n"}, {"occurrences": 1, "previous_text": "            item[\\"path\\"], (Path(root) / item[\\"path\\"]).read_bytes()))\\n", "current_text": "            item[\\"path\\"], project_gaussian_source(\\n                item[\\"path\\"], (Path(root) / item[\\"path\\"]).read_bytes())))\\n"}, {"occurrences": 1, "previous_text": "        lock, roles = project_phase_registration(self.root, lock, roles)\\n", "current_text": "        lock, roles = project_gaussian_registration(self.root, lock, roles)\\n        lock, roles = project_phase_registration(self.root, lock, roles)\\n"}]')
GAUSSIAN_NATIVE_BEFORE = (30924, '780acce5444816413a3cb1350d32f73661050d51a9c316d43a91b1fcd3e5b86f')
GAUSSIAN_NATIVE_AFTER = (35853, '4effeb4282e58c3f224a1103704ab1c0983b3cbcb7444832c4627c0ded9be33e')
GAUSSIAN_NATIVE_OPERATIONS = json.loads('[{"previous_text": "\\ndef native_inputs(library, source, profile, report):\\n", "current_text": "\\n# BEGIN EXACT GAUSSIAN OWNED ARTIFACT ADMISSION\\ndef gaussian_owned_inputs(source, lock, build, bind):\\n    \\"\\"\\"Bind the one owned profile without changing the pure-module admission.\\"\\"\\"\\n    import importlib.util\\n    module = \\"gaussian_pairwise_frame\\"\\n    field = \\"gaussian_pairwise_allocator_profile\\"\\n    if module not in lock[\\"modules\\"]:\\n        if field in lock or field in build:\\n            raise RuntimeError(\\"orphan Gaussian allocator profile\\")\\n        return None\\n    if (lock.get(field) != \\"libc-calloc-free-v1\\"\\n            or build.get(field) != \\"libc-calloc-free-v1\\"\\n            or build.get(\\"schema\\") != \\"codex.hia.native-build.v1\\"\\n            or build.get(\\"build_mode\\") != \\"native-selfhost\\"):\\n        raise RuntimeError(\\"Gaussian allocator requires the exact complete native-selfhost profile\\")\\n    for path, key in (\\n            (\\"owned_allocator_backend.py\\", \\"owned_build_helper_sha256\\"),\\n            (\\"cargo_owned_build.rs\\", \\"owned_cargo_helper_sha256\\"),\\n            (\\"cargo_owned_object.rs\\", \\"owned_object_helper_sha256\\")):\\n        bind(source.parent / path, build[key])\\n    path = source.parent / \\"owned_allocator_backend.py\\"\\n    spec = importlib.util.spec_from_file_location(\\"current_gaussian_owned_admission\\", path)\\n    if spec is None or spec.loader is None:\\n        raise RuntimeError(\\"cannot load the bound Gaussian object admission\\")\\n    api = importlib.util.module_from_spec(spec)\\n    spec.loader.exec_module(api)\\n    if (api.MODULE != module or api.PROFILE != \\"libc-calloc-free-v1\\"\\n            or api.admitted_profile(lock, seed_only=False) != api.PROFILE\\n            or api.PROFILE_FIELDS != (\\n                \\"allocator_profile\\", \\"owned_build_helper_sha256\\",\\n                \\"owned_cargo_helper_sha256\\", \\"owned_object_helper_sha256\\")):\\n        raise RuntimeError(\\"bound Gaussian allocator helper contract differs\\")\\n    return api\\n\\n\\ndef gaussian_owned_link(api, directory, name, module, build, fields, bind):\\n    \\"\\"\\"Verify the complete named object and the distinct canonical owned receipt.\\"\\"\\"\\n    if name != api.MODULE or module.get(\\"allocator_profile\\") != api.PROFILE:\\n        raise RuntimeError(\\"allocator artifacts require their sole explicit module\\")\\n    original_fields = (\\n        \\"module\\", \\"target\\", \\"mode\\", \\"revision\\", \\"symbol\\", \\"object\\", \\"archive\\",\\n        \\"archive_member\\", \\"source_sha256\\", \\"toolchain_lock_sha256\\",\\n        \\"build_driver_sha256\\", \\"cargo_helper_sha256\\", \\"object_sha256\\",\\n        \\"text_sha256\\", \\"archive_sha256\\", \\"compiler_sha256\\", \\"build_report_sha256\\",\\n    )\\n    if tuple(fields) != original_fields:\\n        raise RuntimeError(\\"Gaussian owned receipt lost original field order\\")\\n    domain = {\\n        \\"maximum_live_payload_bytes\\": 62984,\\n        \\"maximum_seed_allocations\\": 3,\\n        \\"maximum_step_allocations\\": 4,\\n        \\"scope\\": \\"source bound; allocator bookkeeping and call time measured separately\\",\\n    }\\n    canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False)\\n    if canonical(module.get(\\"allocation_domain\\")) != canonical(domain):\\n        raise RuntimeError(\\"Gaussian allocation domain differs\\")\\n    link = module[\\"codex_link_abi\\"]\\n    named_path = directory / link[\\"object\\"]\\n    bind(named_path, link[\\"object_sha256\\"])\\n    actual = api.inspect_named_object(named_path.read_bytes(), fields[\\"symbol\\"])\\n    if (canonical(actual) != canonical(module.get(\\"named_owned_inventory\\"))\\n            or actual[\\"text_sha256\\"] != link[\\"text_sha256\\"]):\\n        raise RuntimeError(\\"Gaussian named object inventory differs\\")\\n    api.require_same_relocations(module[\\"object_inventory\\"], actual)\\n    values = dict(fields)\\n    values.update(allocator_profile=api.PROFILE,\\n                  owned_build_helper_sha256=build[\\"owned_build_helper_sha256\\"],\\n                  owned_cargo_helper_sha256=build[\\"owned_cargo_helper_sha256\\"],\\n                  owned_object_helper_sha256=build[\\"owned_object_helper_sha256\\"])\\n    expected = (\\"codex.hia.owned-static-link.v1\\\\n\\"\\n                + \\"\\".join(f\\"{key}={value}\\\\n\\" for key, value in values.items()))\\n    return expected, directory / f\\"{name}.owned.link\\"\\n# END EXACT GAUSSIAN OWNED ARTIFACT ADMISSION\\n\\n\\ndef native_inputs(library, source, profile, report):\\n", "occurrences": 1}, {"previous_text": "            entry_profiles[\'neuron_phase_belief\'] = \'borrowed-buffers-u32-v1\'\\n", "current_text": "            entry_profiles[\'neuron_phase_belief\'] = \'borrowed-buffers-u32-v1\'\\n        if profile == \'current-locked\' and \'gaussian_pairwise_frame\' in modules:\\n            entry_profiles[\'gaussian_pairwise_frame\'] = \'borrowed-buffers-u32-v1\'\\n", "occurrences": 1}, {"previous_text": "        bind(source.parent / \'cargo_build.rs\', build[\'cargo_helper_sha256\'])\\n", "current_text": "        bind(source.parent / \'cargo_build.rs\', build[\'cargo_helper_sha256\'])\\n        owned_api = (gaussian_owned_inputs(source, lock, build, bind)\\n                     if profile == \'current-locked\' else None)\\n", "occurrences": 1}, {"previous_text": "            link = module[\'codex_link_abi\']\\n", "current_text": "            link = module[\'codex_link_abi\']\\n            owned = owned_api is not None and name == owned_api.MODULE\\n", "occurrences": 1}, {"previous_text": "                    or link[\'undefined_symbols\'] or link[\'archive_member\'] != \'hia.o\'\\n", "current_text": "                    or (link[\'undefined_symbols\'] != [\'calloc\', \'free\']\\n                        if owned else link[\'undefined_symbols\'])\\n                    or link[\'archive_member\'] != \'hia.o\'\\n", "occurrences": 1}, {"previous_text": "            version = build[\'schema\'].rsplit(\'.\', 1)[1]\\n            expected_link = (f\'codex.hia.static-link.{version}\\\\n\'\\n                             + \'\'.join(f\'{key}={value}\\\\n\' for key, value in fields.items()))\\n            receipt = directory / f\'{name}.link\'\\n", "current_text": "            if owned:\\n                expected_link, receipt = gaussian_owned_link(\\n                    owned_api, directory, name, module, build, fields, bind)\\n            else:\\n                if module.get(\'allocator_profile\') is not None:\\n                    raise RuntimeError(\'allocator profile on an ordinary module\')\\n                version = build[\'schema\'].rsplit(\'.\', 1)[1]\\n                expected_link = (f\'codex.hia.static-link.{version}\\\\n\'\\n                                 + \'\'.join(f\'{key}={value}\\\\n\' for key, value in fields.items()))\\n                receipt = directory / f\'{name}.link\'\\n", "occurrences": 1}]')
GAUSSIAN_COMPOSITION_CONTROL_BEFORE = (7449, 'd4a35dc23e3b697546e35e195b4127a3afa626f2fdcf7d1463c569b3180e32ce')
GAUSSIAN_COMPOSITION_CONTROL_AFTER = (7565, '6714879d973ff821915800dfd6d0837730ef78f3fd35de02fe06b451fae09898')
GAUSSIAN_COMPOSITION_SETUP = '        cls.lock, cls.roles = MODULE.project_gaussian_registration(\n            ROOT, cls.lock, cls.roles\n        )\n'
GAUSSIAN_REGISTRATION_CONTROL_BEFORE = (64208, 'ba567437bc5f224ff7dc73704cee4a033dac7ae89ca03026ba00a5d848723c06')
GAUSSIAN_REGISTRATION_OPERATIONS = json.loads('[{"occurrences": 1, "previous_text": "    def setUpClass(cls):\\n        cls.lock = json.loads((ROOT / \\"hia/toolchain.json\\").read_bytes())\\n        cls.roles = json.loads((ROOT / \\"hia/joint_module_roles.json\\").read_bytes())\\n        cls.roles[\\"modules\\"][-1] = API.project_phase_consumer_role(ROOT, cls.roles[\\"modules\\"][-1])\\n        cls.composition = API.Composition(ROOT)\\n", "current_text": "    def setUpClass(cls):\\n        cls.lock = json.loads((ROOT / \\"hia/toolchain.json\\").read_bytes())\\n        cls.roles = json.loads((ROOT / \\"hia/joint_module_roles.json\\").read_bytes())\\n        cls.lock, cls.roles = API.project_gaussian_registration(ROOT, cls.lock, cls.roles)\\n        cls.roles[\\"modules\\"][-1] = API.project_phase_consumer_role(ROOT, cls.roles[\\"modules\\"][-1])\\n        cls.composition = API.Composition(ROOT)\\n"}, {"occurrences": 1, "previous_text": "def inverse_mainff52_helper(raw):\\n    assert type(raw) is str and pin(raw.encode()) == MAINFF52_HELPER_AFTER\\n    begin = \\"\\\\n# BEGIN EXACT MAINFF52 BUILD SOURCE COMPOSITION\\\\n\\"\\n    end = \\"# END EXACT MAINFF52 BUILD SOURCE COMPOSITION\\\\n\\\\n\\"\\n    assert raw.count(begin) == raw.count(end) == 1\\n    first, last = raw.index(begin), raw.index(end) + len(end)\\n    assert hashlib.sha256(raw[first:last].encode()).hexdigest() == MAINFF52_HELPER_BLOCK_SHA256\\n    raw = raw[:first] + raw[last:]\\n    assert raw.count(MAINFF52_ADAPTER_CALL) == 1\\n    raw = raw.replace(MAINFF52_ADAPTER_CALL, \\"\\", 1)\\n    assert pin(raw.encode()) == MAINFF52_HELPER_BEFORE\\n    return raw\\n", "current_text": "def inverse_mainff52_helper(raw):\\n    raw = inverse_gaussian_helper(raw)\\n    assert type(raw) is str and pin(raw.encode()) == MAINFF52_HELPER_AFTER\\n    begin = \\"\\\\n# BEGIN EXACT MAINFF52 BUILD SOURCE COMPOSITION\\\\n\\"\\n    end = \\"# END EXACT MAINFF52 BUILD SOURCE COMPOSITION\\\\n\\\\n\\"\\n    assert raw.count(begin) == raw.count(end) == 1\\n    first, last = raw.index(begin), raw.index(end) + len(end)\\n    assert hashlib.sha256(raw[first:last].encode()).hexdigest() == MAINFF52_HELPER_BLOCK_SHA256\\n    raw = raw[:first] + raw[last:]\\n    assert raw.count(MAINFF52_ADAPTER_CALL) == 1\\n    raw = raw.replace(MAINFF52_ADAPTER_CALL, \\"\\", 1)\\n    assert pin(raw.encode()) == MAINFF52_HELPER_BEFORE\\n    return raw\\n"}, {"occurrences": 1, "previous_text": "def inverse_mainff52_registration_test(raw):\\n    assert type(raw) is str\\n    for begin, end in (\\n            (\\"\\\\n# BEGIN EXACT MAINFF52 BUILD CONTROLS\\\\n\\",\\n             \\"# END EXACT MAINFF52 BUILD CONTROLS\\\\n\\\\n\\"),\\n            (\\"\\\\n    # BEGIN EXACT MAINFF52 BUILD TEST METHODS\\\\n\\",\\n             \\"    # END EXACT MAINFF52 BUILD TEST METHODS\\\\n\\\\n\\")):\\n        raw = remove_phase_owner_block(raw, begin, end)\\n    for line in (\\"    raw = inverse_mainff52_helper(raw)\\\\n\\",\\n                 \\"    raw = inverse_mainff52_registration_test(raw)\\\\n\\",\\n                 \'            current = API.project_mainff52_build(item[\\"path\\"], current)\\\\n\'):\\n        assert raw.count(line) == 1\\n        raw = raw.replace(line, \\"\\", 1)\\n    assert pin(raw.encode()) == MAINFF52_REGISTRATION_BEFORE\\n    return raw\\n", "current_text": "def inverse_mainff52_registration_test(raw):\\n    raw = inverse_gaussian_controls(raw)\\n    assert type(raw) is str\\n    for begin, end in (\\n            (\\"\\\\n# BEGIN EXACT MAINFF52 BUILD CONTROLS\\\\n\\",\\n             \\"# END EXACT MAINFF52 BUILD CONTROLS\\\\n\\\\n\\"),\\n            (\\"\\\\n    # BEGIN EXACT MAINFF52 BUILD TEST METHODS\\\\n\\",\\n             \\"    # END EXACT MAINFF52 BUILD TEST METHODS\\\\n\\\\n\\")):\\n        raw = remove_phase_owner_block(raw, begin, end)\\n    for line in (\\"    raw = inverse_mainff52_helper(raw)\\\\n\\",\\n                 \\"    raw = inverse_mainff52_registration_test(raw)\\\\n\\",\\n                 \'            current = API.project_mainff52_build(item[\\"path\\"], current)\\\\n\'):\\n        assert raw.count(line) == 1\\n        raw = raw.replace(line, \\"\\", 1)\\n    assert pin(raw.encode()) == MAINFF52_REGISTRATION_BEFORE\\n    return raw\\n"}, {"occurrences": 1, "previous_text": "    def test_original_memory_implementation_and_controls_have_complete_inverses(self):\\n        raw = SOURCE.read_text()\\n        raw = inverse_phase_owner_helper(raw)\\n        begin = \\"\\\\n# BEGIN EXACT PHASE REGISTRATION LAYER\\\\n\\"\\n        end = \\"# END EXACT PHASE REGISTRATION LAYER\\\\n\\\\n\\"\\n        self.assertEqual(raw.count(begin), 1)\\n        self.assertEqual(raw.count(end), 1)\\n        start, stop = raw.index(begin), raw.index(end) + len(end)\\n        block = raw[start:stop]\\n        self.assertEqual(hashlib.sha256(block.encode()).hexdigest(), LAYER_SHA256)\\n        restored = raw[:start] + raw[stop:]\\n        self.assertEqual(restored.count(CALL), 1)\\n        restored = restored.replace(CALL, \\"\\", 1).encode()\\n        restored = inverse_main_phase_binding(restored)\\n        self.assertEqual(pin(restored), ORIGINAL_SOURCES[\\"hia/memory_projection_digest_composition.py\\"])\\n        path = \\"hia/tests/test_memory_projection_digest_composition.py\\"\\n        raw = (ROOT / path).read_text()\\n        self.assertEqual(raw.count(SETUP), 1)\\n        self.assertEqual(pin(raw.replace(SETUP, \\"\\", 1).encode()), ORIGINAL_SOURCES[path])\\n        path = \\"hia/tests/test_memory_projection_digest_source.py\\"\\n        raw = (ROOT / path).read_text()\\n        raw = inverse_phase_owner_input_lines(raw)\\n        for line in ADDED_INPUT_LINES:\\n            self.assertEqual(raw.count(line), 1)\\n            raw = raw.replace(line, \\"\\", 1)\\n        self.assertEqual(pin(raw.encode()), ORIGINAL_SOURCES[path])\\n", "current_text": "    def test_original_memory_implementation_and_controls_have_complete_inverses(self):\\n        raw = SOURCE.read_text()\\n        raw = inverse_phase_owner_helper(raw)\\n        begin = \\"\\\\n# BEGIN EXACT PHASE REGISTRATION LAYER\\\\n\\"\\n        end = \\"# END EXACT PHASE REGISTRATION LAYER\\\\n\\\\n\\"\\n        self.assertEqual(raw.count(begin), 1)\\n        self.assertEqual(raw.count(end), 1)\\n        start, stop = raw.index(begin), raw.index(end) + len(end)\\n        block = raw[start:stop]\\n        self.assertEqual(hashlib.sha256(block.encode()).hexdigest(), LAYER_SHA256)\\n        restored = raw[:start] + raw[stop:]\\n        self.assertEqual(restored.count(CALL), 1)\\n        restored = restored.replace(CALL, \\"\\", 1).encode()\\n        restored = inverse_main_phase_binding(restored)\\n        self.assertEqual(pin(restored), ORIGINAL_SOURCES[\\"hia/memory_projection_digest_composition.py\\"])\\n        path = \\"hia/tests/test_memory_projection_digest_composition.py\\"\\n        raw = (ROOT / path).read_text()\\n        raw = inverse_gaussian_composition_control(raw)\\n        self.assertEqual(raw.count(SETUP), 1)\\n        self.assertEqual(pin(raw.replace(SETUP, \\"\\", 1).encode()), ORIGINAL_SOURCES[path])\\n        path = \\"hia/tests/test_memory_projection_digest_source.py\\"\\n        raw = (ROOT / path).read_text()\\n        raw = inverse_phase_owner_input_lines(raw)\\n        for line in ADDED_INPUT_LINES:\\n            self.assertEqual(raw.count(line), 1)\\n            raw = raw.replace(line, \\"\\", 1)\\n        self.assertEqual(pin(raw.encode()), ORIGINAL_SOURCES[path])\\n"}, {"occurrences": 1, "previous_text": "    def test_native_admission_changes_have_complete_original_inverses(self):\\n        path = ROOT / \\"hia/tests/test_network_host_abi.py\\"\\n        raw = path.read_text()\\n        self.assertEqual(raw.count(NATIVE_PROFILE_BLOCK), 1)\\n        self.assertEqual(raw.count(NATIVE_PROFILE_NEW), 1)\\n        restored = raw.replace(NATIVE_PROFILE_BLOCK, \\"\\", 1).replace(\\n            NATIVE_PROFILE_NEW, NATIVE_PROFILE_OLD, 1).encode()\\n        self.assertEqual(pin(restored), (\\n            30729, \\"f329c092770692a47595dcf4cc9d961d7a04d89884d661f1e6aad33bf0888c8c\\"))\\n        path = ROOT / \\"hia/tests/test_memory_projection_digest_abi.py\\"\\n        raw = path.read_text()\\n        raw = inverse_phase_owner_input_lines(raw)\\n        for line in ADDED_INPUT_LINES:\\n            self.assertEqual(raw.count(line), 1)\\n            raw = raw.replace(line, \\"\\", 1)\\n        self.assertEqual(pin(raw.encode()), (\\n            14171, \\"053cff2b5357a7551cda7f41b862bc0b396649b76648c36d6b27a11d37058a4b\\"))\\n        inventories = []\\n        for name in (\\"test_memory_projection_digest_source.py\\",\\n                     \\"test_memory_projection_digest_abi.py\\"):\\n            tree = ast.parse((ROOT / \\"hia/tests\\" / name).read_bytes())\\n            rows = [node.value for node in tree.body if isinstance(node, ast.Assign)\\n                    and any(isinstance(target, ast.Name) and target.id == \\"CURRENT_INPUTS\\"\\n                            for target in node.targets)]\\n            self.assertEqual(len(rows), 1)\\n            inventories.append(ast.literal_eval(rows[0]))\\n        self.assertEqual(inventories[0], inventories[1])\\n        actual = json.loads((ROOT / \\"hia/memory_projection_digest.buffer_contract.json\\").read_bytes())\\n        self.assertEqual(set(inventories[0]),\\n                         {item[\\"path\\"] for item in actual[\\"qualification_inputs\\"]})\\n        self.assertEqual(len(inventories[0]), len(actual[\\"qualification_inputs\\"]))\\n", "current_text": "    def test_native_admission_changes_have_complete_original_inverses(self):\\n        path = ROOT / \\"hia/tests/test_network_host_abi.py\\"\\n        raw = path.read_text()\\n        raw = inverse_gaussian_native_reader(raw)\\n        self.assertEqual(raw.count(NATIVE_PROFILE_BLOCK), 1)\\n        self.assertEqual(raw.count(NATIVE_PROFILE_NEW), 1)\\n        restored = raw.replace(NATIVE_PROFILE_BLOCK, \\"\\", 1).replace(\\n            NATIVE_PROFILE_NEW, NATIVE_PROFILE_OLD, 1).encode()\\n        self.assertEqual(pin(restored), (\\n            30729, \\"f329c092770692a47595dcf4cc9d961d7a04d89884d661f1e6aad33bf0888c8c\\"))\\n        path = ROOT / \\"hia/tests/test_memory_projection_digest_abi.py\\"\\n        raw = path.read_text()\\n        raw = inverse_phase_owner_input_lines(raw)\\n        for line in ADDED_INPUT_LINES:\\n            self.assertEqual(raw.count(line), 1)\\n            raw = raw.replace(line, \\"\\", 1)\\n        self.assertEqual(pin(raw.encode()), (\\n            14171, \\"053cff2b5357a7551cda7f41b862bc0b396649b76648c36d6b27a11d37058a4b\\"))\\n        inventories = []\\n        for name in (\\"test_memory_projection_digest_source.py\\",\\n                     \\"test_memory_projection_digest_abi.py\\"):\\n            tree = ast.parse((ROOT / \\"hia/tests\\" / name).read_bytes())\\n            rows = [node.value for node in tree.body if isinstance(node, ast.Assign)\\n                    and any(isinstance(target, ast.Name) and target.id == \\"CURRENT_INPUTS\\"\\n                            for target in node.targets)]\\n            self.assertEqual(len(rows), 1)\\n            inventories.append(ast.literal_eval(rows[0]))\\n        self.assertEqual(inventories[0], inventories[1])\\n        actual = json.loads((ROOT / \\"hia/memory_projection_digest.buffer_contract.json\\").read_bytes())\\n        self.assertEqual(set(inventories[0]),\\n                         {item[\\"path\\"] for item in actual[\\"qualification_inputs\\"]})\\n        self.assertEqual(len(inventories[0]), len(actual[\\"qualification_inputs\\"]))\\n"}, {"occurrences": 1, "previous_text": "    def test_phase_owner_current_role_has_complete_retained_role_inverse(self):\\n        roles = json.loads((ROOT / \\"hia/joint_module_roles.json\\").read_bytes())\\n        self.assertEqual(roles[\\"modules\\"][-1], API.PHASE_CONSUMER_ROLE)\\n        before = copy.deepcopy(roles)\\n        projected = API.project_phase_consumer_role(ROOT, roles[\\"modules\\"][-1])\\n        self.assertEqual(projected, API.PHASE_ROLE)\\n        self.assertEqual(roles, before)\\n        roles[\\"modules\\"][-1] = projected\\n        self.assertEqual(pin(API.encoded(roles)), PHASE_OWNER_PREVIOUS_ROLES)\\n        self.assertEqual(API.project_phase_consumer_role(ROOT, API.PHASE_ROLE),\\n                         API.PHASE_ROLE)\\n", "current_text": "    def test_phase_owner_current_role_has_complete_retained_role_inverse(self):\\n        roles = json.loads((ROOT / \\"hia/joint_module_roles.json\\").read_bytes())\\n        lock = json.loads((ROOT / \\"hia/toolchain.json\\").read_bytes())\\n        _, roles = API.project_gaussian_registration(ROOT, lock, roles)\\n        self.assertEqual(roles[\\"modules\\"][-1], API.PHASE_CONSUMER_ROLE)\\n        before = copy.deepcopy(roles)\\n        projected = API.project_phase_consumer_role(ROOT, roles[\\"modules\\"][-1])\\n        self.assertEqual(projected, API.PHASE_ROLE)\\n        self.assertEqual(roles, before)\\n        roles[\\"modules\\"][-1] = projected\\n        self.assertEqual(pin(API.encoded(roles)), PHASE_OWNER_PREVIOUS_ROLES)\\n        self.assertEqual(API.project_phase_consumer_role(ROOT, API.PHASE_ROLE),\\n                         API.PHASE_ROLE)\\n"}, {"occurrences": 1, "previous_text": "    def test_main3d7_four_complete_sources_have_exact_previous_images(self):\\n        layer = API.validated_main3d7_source_layer(API.MAIN3D7_SOURCE_LAYER)\\n        self.assertEqual(layer[\\"previous_source\\"], \\"400e3f64bdad23a41aa46977b2e5ee27d9747602\\")\\n        self.assertEqual(layer[\\"incoming_source\\"], \\"3d7ef8c15f402afd165e5e231f5fb716ffed4c89\\")\\n        self.assertEqual([row[\\"path\\"] for row in layer[\\"sources\\"]], [\\n            \\"codex-rs/hepta-neuron/Cargo.toml\\",\\n            \\"codex-rs/hepta-memory/src/cognitive_store.rs\\",\\n            \\"codex-rs/hepta-memory/src/lib.rs\\",\\n            \\"codex-rs/hepta-memory/src/cognitive_store_tests.rs\\",\\n        ])\\n        self.assertEqual(sum(len(row[\\"operations\\"]) for row in layer[\\"sources\\"]), 9)\\n        for row in layer[\\"sources\\"]:\\n            current = (ROOT / row[\\"path\\"]).read_bytes()\\n            API.exact(row[\\"current_identity\\"], current)\\n            restored = API.project_main3d7_source(row[\\"path\\"], current)\\n            API.exact(row[\\"previous_identity\\"], restored)\\n            self.assertNotEqual(current, restored)\\n            for operation in reversed(row[\\"operations\\"]):\\n                # Insertion inverses carry empty previous text, so the exact\\n                # current/previous complete hashes, not an empty-string replace,\\n                # establish those images.\\n                self.assertEqual(operation[\\"occurrences\\"], 1)\\n            self.assertEqual(API.project_main3d7_source(row[\\"path\\"], current), restored)\\n        frozen = layer[\\"sources\\"][-1]\\n        self.assertIn(b\'\\"1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17\\"\',\\n                      (ROOT / frozen[\\"path\\"]).read_bytes())\\n        self.assertIn(b\'\\"1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16\\"\',\\n                      API.project_main3d7_source(frozen[\\"path\\"], (ROOT / frozen[\\"path\\"]).read_bytes()))\\n", "current_text": "    def test_main3d7_four_complete_sources_have_exact_previous_images(self):\\n        layer = API.validated_main3d7_source_layer(API.MAIN3D7_SOURCE_LAYER)\\n        self.assertEqual(layer[\\"previous_source\\"], \\"400e3f64bdad23a41aa46977b2e5ee27d9747602\\")\\n        self.assertEqual(layer[\\"incoming_source\\"], \\"3d7ef8c15f402afd165e5e231f5fb716ffed4c89\\")\\n        self.assertEqual([row[\\"path\\"] for row in layer[\\"sources\\"]], [\\n            \\"codex-rs/hepta-neuron/Cargo.toml\\",\\n            \\"codex-rs/hepta-memory/src/cognitive_store.rs\\",\\n            \\"codex-rs/hepta-memory/src/lib.rs\\",\\n            \\"codex-rs/hepta-memory/src/cognitive_store_tests.rs\\",\\n        ])\\n        self.assertEqual(sum(len(row[\\"operations\\"]) for row in layer[\\"sources\\"]), 9)\\n        for row in layer[\\"sources\\"]:\\n            current = API.project_gaussian_source(\\n                row[\\"path\\"], (ROOT / row[\\"path\\"]).read_bytes())\\n            API.exact(row[\\"current_identity\\"], current)\\n            restored = API.project_main3d7_source(row[\\"path\\"], current)\\n            API.exact(row[\\"previous_identity\\"], restored)\\n            self.assertNotEqual(current, restored)\\n            for operation in reversed(row[\\"operations\\"]):\\n                # Insertion inverses carry empty previous text, so the exact\\n                # current/previous complete hashes, not an empty-string replace,\\n                # establish those images.\\n                self.assertEqual(operation[\\"occurrences\\"], 1)\\n            self.assertEqual(API.project_main3d7_source(row[\\"path\\"], current), restored)\\n        frozen = layer[\\"sources\\"][-1]\\n        self.assertIn(b\'\\"1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17\\"\',\\n                      (ROOT / frozen[\\"path\\"]).read_bytes())\\n        self.assertIn(b\'\\"1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16\\"\',\\n                      API.project_main3d7_source(frozen[\\"path\\"], (ROOT / frozen[\\"path\\"]).read_bytes()))\\n"}, {"occurrences": 1, "previous_text": "    def test_main3d7_rejects_changed_bytes_before_any_previous_identity(self):\\n        for row in API.MAIN3D7_SOURCE_LAYER[\\"sources\\"]:\\n            current = (ROOT / row[\\"path\\"]).read_bytes()\\n            for changed in (current + b\\"\\\\n\\", current[:-1],\\n                            bytes([current[0] ^ 1]) + current[1:],\\n                            bytearray(current), current.decode()):\\n                with self.subTest(path=row[\\"path\\"], kind=type(changed).__name__):\\n                    with self.assertRaises((AssertionError, TypeError, ValueError)):\\n                        API.project_main3d7_source(row[\\"path\\"], changed)\\n            previous = API.project_main3d7_source(row[\\"path\\"], current)\\n            with self.assertRaises(AssertionError):\\n                API.project_main3d7_source(row[\\"path\\"], previous)\\n        untouched = b\\"unregistered exact bytes\\"\\n        self.assertIs(API.project_main3d7_source(\\"unregistered-path\\", untouched), untouched)\\n        with self.assertRaises(AssertionError):\\n            API.project_main3d7_source(Path(\\"unregistered-path\\"), untouched)\\n", "current_text": "    def test_main3d7_rejects_changed_bytes_before_any_previous_identity(self):\\n        for row in API.MAIN3D7_SOURCE_LAYER[\\"sources\\"]:\\n            current = API.project_gaussian_source(\\n                row[\\"path\\"], (ROOT / row[\\"path\\"]).read_bytes())\\n            for changed in (current + b\\"\\\\n\\", current[:-1],\\n                            bytes([current[0] ^ 1]) + current[1:],\\n                            bytearray(current), current.decode()):\\n                with self.subTest(path=row[\\"path\\"], kind=type(changed).__name__):\\n                    with self.assertRaises((AssertionError, TypeError, ValueError)):\\n                        API.project_main3d7_source(row[\\"path\\"], changed)\\n            previous = API.project_main3d7_source(row[\\"path\\"], current)\\n            with self.assertRaises(AssertionError):\\n                API.project_main3d7_source(row[\\"path\\"], previous)\\n        untouched = b\\"unregistered exact bytes\\"\\n        self.assertIs(API.project_main3d7_source(\\"unregistered-path\\", untouched), untouched)\\n        with self.assertRaises(AssertionError):\\n            API.project_main3d7_source(Path(\\"unregistered-path\\"), untouched)\\n"}, {"occurrences": 1, "previous_text": "    def test_main3d7_retained_189_preimages_still_use_the_original_exact_admission(self):\\n        lock, roles, _ = self.composition.project_registrations(self.lock, self.roles)\\n        with tempfile.TemporaryDirectory(prefix=\\"main3d7-original189-\\") as directory:\\n            root = Path(directory)\\n            (root / \\"hia\\").mkdir()\\n            (root / \\"hia/toolchain.json\\").write_bytes(API.encoded(lock))\\n            (root / \\"hia/joint_module_roles.json\\").write_bytes(API.encoded(roles))\\n            (root / API.MANIFEST).write_bytes((ROOT / API.MANIFEST).read_bytes())\\n            (root / \\"hia/memory_projection_digest.hepta\\").write_bytes(\\n                (ROOT / \\"hia/memory_projection_digest.hepta\\").read_bytes())\\n            retained = API.Composition(root)\\n            self.assertIs(retained.composed, False)\\n            for path in self.composition.production:\\n                current = (ROOT / path).read_bytes()\\n                previous = self.composition.project_production(path, current)\\n                self.assertEqual(retained.project_production(path, previous), previous)\\n                with self.assertRaises(AssertionError):\\n                    retained.project_production(path, previous + b\\"\\\\n\\")\\n            for row in API.MAIN3D7_SOURCE_LAYER[\\"sources\\"]:\\n                current = (ROOT / row[\\"path\\"]).read_bytes()\\n                previous = API.project_main3d7_source(row[\\"path\\"], current)\\n                self.assertIs(retained.project_current_main_source(row[\\"path\\"], previous), previous)\\n", "current_text": "    def test_main3d7_retained_189_preimages_still_use_the_original_exact_admission(self):\\n        lock, roles, _ = self.composition.project_registrations(self.lock, self.roles)\\n        with tempfile.TemporaryDirectory(prefix=\\"main3d7-original189-\\") as directory:\\n            root = Path(directory)\\n            (root / \\"hia\\").mkdir()\\n            (root / \\"hia/toolchain.json\\").write_bytes(API.encoded(lock))\\n            (root / \\"hia/joint_module_roles.json\\").write_bytes(API.encoded(roles))\\n            (root / API.MANIFEST).write_bytes((ROOT / API.MANIFEST).read_bytes())\\n            (root / \\"hia/memory_projection_digest.hepta\\").write_bytes(\\n                (ROOT / \\"hia/memory_projection_digest.hepta\\").read_bytes())\\n            retained = API.Composition(root)\\n            self.assertIs(retained.composed, False)\\n            for path in self.composition.production:\\n                current = (ROOT / path).read_bytes()\\n                previous = self.composition.project_production(path, current)\\n                self.assertEqual(retained.project_production(path, previous), previous)\\n                with self.assertRaises(AssertionError):\\n                    retained.project_production(path, previous + b\\"\\\\n\\")\\n            for row in API.MAIN3D7_SOURCE_LAYER[\\"sources\\"]:\\n                current = API.project_gaussian_source(\\n                row[\\"path\\"], (ROOT / row[\\"path\\"]).read_bytes())\\n                previous = API.project_main3d7_source(row[\\"path\\"], current)\\n                self.assertIs(retained.project_current_main_source(row[\\"path\\"], previous), previous)\\n"}, {"occurrences": 1, "previous_text": "    def test_mainff52_complete_build_and_original_controls_have_exact_inverses(self):\\n        layer = API.validated_mainff52_build_layer(API.MAINFF52_BUILD_LAYER)\\n        self.assertEqual(layer[\\"previous_source\\"], \\"825dfc915cebc46cb3ea0f133d5946f8278481ff\\")\\n        self.assertEqual(layer[\\"incoming_source\\"], \\"ff52f085d221f648186fbedeae70999da33e1626\\")\\n        row, = layer[\\"sources\\"]\\n        self.assertEqual(row[\\"path\\"], \\"codex-rs/utils/hia-native/build.rs\\")\\n        self.assertEqual(len(row[\\"operations\\"]), 3)\\n        current = (ROOT / row[\\"path\\"]).read_bytes()\\n        API.exact(row[\\"current_identity\\"], current)\\n        previous = API.project_mainff52_build(row[\\"path\\"], current)\\n        API.exact(row[\\"previous_identity\\"], previous)\\n        self.assertEqual(API.project_main3d7_source(row[\\"path\\"], current), previous)\\n        replay = previous.decode()\\n        for operation in reversed(row[\\"operations\\"]):\\n            self.assertEqual(replay.count(operation[\\"previous_text\\"]), 1)\\n            replay = replay.replace(operation[\\"previous_text\\"], operation[\\"current_text\\"], 1)\\n        self.assertEqual(replay.encode(), current)\\n        self.assertEqual(pin(inverse_mainff52_helper(SOURCE.read_text()).encode()),\\n                         MAINFF52_HELPER_BEFORE)\\n        self.assertEqual(pin(inverse_mainff52_registration_test(\\n            Path(__file__).read_text()).encode()), MAINFF52_REGISTRATION_BEFORE)\\n        for text, inverse in (\\n                (SOURCE.read_text(), inverse_mainff52_helper),\\n                (Path(__file__).read_text(), inverse_mainff52_registration_test)):\\n            for changed in (text + \\"\\\\n\\", text[:-1],\\n                            text.replace(\\"import hashlib\\", \\"import hashlib\\\\n# unreviewed\\", 1)):\\n                with self.assertRaises(AssertionError):\\n                    inverse(changed)\\n", "current_text": "    def test_mainff52_complete_build_and_original_controls_have_exact_inverses(self):\\n        layer = API.validated_mainff52_build_layer(API.MAINFF52_BUILD_LAYER)\\n        self.assertEqual(layer[\\"previous_source\\"], \\"825dfc915cebc46cb3ea0f133d5946f8278481ff\\")\\n        self.assertEqual(layer[\\"incoming_source\\"], \\"ff52f085d221f648186fbedeae70999da33e1626\\")\\n        row, = layer[\\"sources\\"]\\n        self.assertEqual(row[\\"path\\"], \\"codex-rs/utils/hia-native/build.rs\\")\\n        self.assertEqual(len(row[\\"operations\\"]), 3)\\n        current = API.project_gaussian_source(\\n            row[\\"path\\"], (ROOT / row[\\"path\\"]).read_bytes())\\n        API.exact(row[\\"current_identity\\"], current)\\n        previous = API.project_mainff52_build(row[\\"path\\"], current)\\n        API.exact(row[\\"previous_identity\\"], previous)\\n        self.assertEqual(API.project_main3d7_source(row[\\"path\\"], current), previous)\\n        replay = previous.decode()\\n        for operation in reversed(row[\\"operations\\"]):\\n            self.assertEqual(replay.count(operation[\\"previous_text\\"]), 1)\\n            replay = replay.replace(operation[\\"previous_text\\"], operation[\\"current_text\\"], 1)\\n        self.assertEqual(replay.encode(), current)\\n        self.assertEqual(pin(inverse_mainff52_helper(SOURCE.read_text()).encode()),\\n                         MAINFF52_HELPER_BEFORE)\\n        self.assertEqual(pin(inverse_mainff52_registration_test(\\n            Path(__file__).read_text()).encode()), MAINFF52_REGISTRATION_BEFORE)\\n        for text, inverse in (\\n                (SOURCE.read_text(), inverse_mainff52_helper),\\n                (Path(__file__).read_text(), inverse_mainff52_registration_test)):\\n            for changed in (text + \\"\\\\n\\", text[:-1],\\n                            text.replace(\\"import hashlib\\", \\"import hashlib\\\\n# unreviewed\\", 1)):\\n                with self.assertRaises(AssertionError):\\n                    inverse(changed)\\n"}, {"occurrences": 1, "previous_text": "    def test_mainff52_rejects_changed_build_and_typed_metadata(self):\\n        original = copy.deepcopy(API.MAINFF52_BUILD_LAYER)\\n        row, = original[\\"sources\\"]\\n        current = (ROOT / row[\\"path\\"]).read_bytes()\\n        for changed in (current + b\\"\\\\n\\", current[:-1],\\n                        bytes([current[0] ^ 1]) + current[1:],\\n                        bytearray(current), current.decode(),\\n                        API.project_mainff52_build(row[\\"path\\"], current)):\\n            with self.subTest(kind=type(changed).__name__):\\n                with self.assertRaises((AssertionError, TypeError, ValueError)):\\n                    API.project_mainff52_build(row[\\"path\\"], changed)\\n        variants = []\\n        for field in original:\\n            value = copy.deepcopy(original); del value[field]; variants.append(value)\\n        for field in (\\"historical_qualification_transferred\\",\\n                      \\"native_qualification_transferred\\",\\n                      \\"performance_qualification_transferred\\"):\\n            self.assertIs(original[field], False)\\n            for changed in (True, 0, 0.0, None):\\n                value = copy.deepcopy(original); value[field] = changed; variants.append(value)\\n        for field in (\\"bytes\\", \\"sha256\\", \\"git_blob\\"):\\n            value = copy.deepcopy(original)\\n            value[\\"sources\\"][0][\\"current_identity\\"][field] = 0\\n            variants.append(value)\\n        for mode in (\\"missing\\", \\"duplicate\\", \\"reordered\\", \\"bool-count\\", \\"wrong-path\\", \\"extra\\"):\\n            value = copy.deepcopy(original)\\n            if mode == \\"missing\\": value[\\"sources\\"].clear()\\n            elif mode == \\"duplicate\\": value[\\"sources\\"].append(copy.deepcopy(value[\\"sources\\"][0]))\\n            elif mode == \\"reordered\\": value[\\"sources\\"][0][\\"operations\\"].reverse()\\n            elif mode == \\"bool-count\\": value[\\"sources\\"][0][\\"operations\\"][0][\\"occurrences\\"] = True\\n            elif mode == \\"wrong-path\\": value[\\"sources\\"][0][\\"path\\"] += \\".unknown\\"\\n            else: value[\\"extra\\"] = False\\n            variants.append(value)\\n        for value in variants:\\n            with self.assertRaises((AssertionError, TypeError, ValueError)):\\n                API.validated_mainff52_build_layer(value)\\n        untouched = b\\"unregistered exact bytes\\"\\n        self.assertIs(API.project_mainff52_build(\\"unregistered-path\\", untouched), untouched)\\n        with self.assertRaises(AssertionError):\\n            API.project_mainff52_build(Path(\\"unregistered-path\\"), untouched)\\n        self.assertEqual(API.MAINFF52_BUILD_LAYER, original)\\n", "current_text": "    def test_mainff52_rejects_changed_build_and_typed_metadata(self):\\n        original = copy.deepcopy(API.MAINFF52_BUILD_LAYER)\\n        row, = original[\\"sources\\"]\\n        current = API.project_gaussian_source(\\n            row[\\"path\\"], (ROOT / row[\\"path\\"]).read_bytes())\\n        for changed in (current + b\\"\\\\n\\", current[:-1],\\n                        bytes([current[0] ^ 1]) + current[1:],\\n                        bytearray(current), current.decode(),\\n                        API.project_mainff52_build(row[\\"path\\"], current)):\\n            with self.subTest(kind=type(changed).__name__):\\n                with self.assertRaises((AssertionError, TypeError, ValueError)):\\n                    API.project_mainff52_build(row[\\"path\\"], changed)\\n        variants = []\\n        for field in original:\\n            value = copy.deepcopy(original); del value[field]; variants.append(value)\\n        for field in (\\"historical_qualification_transferred\\",\\n                      \\"native_qualification_transferred\\",\\n                      \\"performance_qualification_transferred\\"):\\n            self.assertIs(original[field], False)\\n            for changed in (True, 0, 0.0, None):\\n                value = copy.deepcopy(original); value[field] = changed; variants.append(value)\\n        for field in (\\"bytes\\", \\"sha256\\", \\"git_blob\\"):\\n            value = copy.deepcopy(original)\\n            value[\\"sources\\"][0][\\"current_identity\\"][field] = 0\\n            variants.append(value)\\n        for mode in (\\"missing\\", \\"duplicate\\", \\"reordered\\", \\"bool-count\\", \\"wrong-path\\", \\"extra\\"):\\n            value = copy.deepcopy(original)\\n            if mode == \\"missing\\": value[\\"sources\\"].clear()\\n            elif mode == \\"duplicate\\": value[\\"sources\\"].append(copy.deepcopy(value[\\"sources\\"][0]))\\n            elif mode == \\"reordered\\": value[\\"sources\\"][0][\\"operations\\"].reverse()\\n            elif mode == \\"bool-count\\": value[\\"sources\\"][0][\\"operations\\"][0][\\"occurrences\\"] = True\\n            elif mode == \\"wrong-path\\": value[\\"sources\\"][0][\\"path\\"] += \\".unknown\\"\\n            else: value[\\"extra\\"] = False\\n            variants.append(value)\\n        for value in variants:\\n            with self.assertRaises((AssertionError, TypeError, ValueError)):\\n                API.validated_mainff52_build_layer(value)\\n        untouched = b\\"unregistered exact bytes\\"\\n        self.assertIs(API.project_mainff52_build(\\"unregistered-path\\", untouched), untouched)\\n        with self.assertRaises(AssertionError):\\n            API.project_mainff52_build(Path(\\"unregistered-path\\"), untouched)\\n        self.assertEqual(API.MAINFF52_BUILD_LAYER, original)\\n"}, {"occurrences": 1, "previous_text": "    def test_main_phase_manifest_preserves_complete_previous_document(self):\\n        raw = (ROOT / API.MANIFEST).read_bytes()\\n        restored = inverse_main_phase_manifest(raw)\\n        self.assertEqual(pin(restored), MAIN_PHASE_OLD_MANIFEST)\\n        self.assertEqual(len(MAIN_PHASE_LAYER), 3)\\n        self.assertEqual({item[\\"path\\"] for item in MAIN_PHASE_LAYER}, {\\n            \\"codex-rs/utils/hia-native/Cargo.toml\\",\\n            \\"codex-rs/utils/hia-native/build.rs\\",\\n            \\"codex-rs/utils/hia-native/src/lib.rs\\",\\n        })\\n        for item in MAIN_PHASE_LAYER:\\n            current = (ROOT / item[\\"path\\"]).read_bytes()\\n            current = API.project_mainff52_build(item[\\"path\\"], current)\\n            API.exact(item[\\"current_identity\\"], current)\\n            previous = current\\n            for operation in item[\\"operations\\"]:\\n                self.assertEqual(previous.count(operation[\\"current_text\\"].encode()), 1)\\n                previous = previous.replace(operation[\\"current_text\\"].encode(),\\n                                            operation[\\"predecessor_text\\"].encode(), 1)\\n            API.exact(item[\\"previous_identity\\"], previous)\\n", "current_text": "    def test_main_phase_manifest_preserves_complete_previous_document(self):\\n        raw = (ROOT / API.MANIFEST).read_bytes()\\n        restored = inverse_main_phase_manifest(raw)\\n        self.assertEqual(pin(restored), MAIN_PHASE_OLD_MANIFEST)\\n        self.assertEqual(len(MAIN_PHASE_LAYER), 3)\\n        self.assertEqual({item[\\"path\\"] for item in MAIN_PHASE_LAYER}, {\\n            \\"codex-rs/utils/hia-native/Cargo.toml\\",\\n            \\"codex-rs/utils/hia-native/build.rs\\",\\n            \\"codex-rs/utils/hia-native/src/lib.rs\\",\\n        })\\n        for item in MAIN_PHASE_LAYER:\\n            current = API.project_gaussian_source(\\n                item[\\"path\\"], (ROOT / item[\\"path\\"]).read_bytes())\\n            current = API.project_mainff52_build(item[\\"path\\"], current)\\n            API.exact(item[\\"current_identity\\"], current)\\n            previous = current\\n            for operation in item[\\"operations\\"]:\\n                self.assertEqual(previous.count(operation[\\"current_text\\"].encode()), 1)\\n                previous = previous.replace(operation[\\"current_text\\"].encode(),\\n                                            operation[\\"predecessor_text\\"].encode(), 1)\\n            API.exact(item[\\"previous_identity\\"], previous)\\n"}]')


def inverse_gaussian_helper(raw):
    assert type(raw) is str
    raw = API.project_reviewed_cfg_source(
        "hia/memory_projection_digest_composition.py", raw.encode()).decode()
    assert pin(raw.encode()) == GAUSSIAN_HELPER_AFTER
    begin = "\n# BEGIN EXACT GAUSSIAN192 REGISTRATION\n"
    end = "# END EXACT GAUSSIAN192 REGISTRATION\n\n"
    assert raw.count(begin) == raw.count(end) == 1
    first, last = raw.index(begin), raw.index(end) + len(end)
    assert hashlib.sha256(raw[first:last].encode()).hexdigest() == GAUSSIAN_HELPER_BLOCK_SHA256
    raw = raw[:first] + raw[last:]
    for operation in reversed(GAUSSIAN_HELPER_OPERATIONS):
        assert raw.count(operation["current_text"]) == 1
        raw = raw.replace(operation["current_text"], operation["previous_text"], 1)
    assert pin(raw.encode()) == GAUSSIAN_HELPER_BEFORE
    return raw


def inverse_gaussian_native_reader(raw):
    assert type(raw) is str
    raw = API.project_reviewed_cfg_source(
        "hia/tests/test_network_host_abi.py", raw.encode()).decode()
    assert pin(raw.encode()) == GAUSSIAN_NATIVE_AFTER
    for operation in reversed(GAUSSIAN_NATIVE_OPERATIONS):
        assert raw.count(operation["current_text"]) == 1
        raw = raw.replace(operation["current_text"], operation["previous_text"], 1)
    assert pin(raw.encode()) == GAUSSIAN_NATIVE_BEFORE
    return raw


def inverse_gaussian_composition_control(raw):
    assert type(raw) is str and pin(raw.encode()) == GAUSSIAN_COMPOSITION_CONTROL_AFTER
    assert raw.count(GAUSSIAN_COMPOSITION_SETUP) == 1
    raw = raw.replace(GAUSSIAN_COMPOSITION_SETUP, "", 1)
    assert pin(raw.encode()) == GAUSSIAN_COMPOSITION_CONTROL_BEFORE
    return raw


def inverse_gaussian_controls(raw):
    assert type(raw) is str
    assert pin(raw.encode()) == pin(Path(__file__).read_bytes())
    raw = API.project_reviewed_cfg_source(
        "hia/tests/test_neuron_phase_belief_registration.py", raw.encode()).decode()
    begin = "\n# BEGIN EXACT GAUSSIAN192 ORIGINAL CONTROL INVERSES\n"
    end = "# END EXACT GAUSSIAN192 ORIGINAL CONTROL INVERSES\n\n"
    assert raw.count(begin) == raw.count(end) == 1
    first, last = raw.index(begin), raw.index(end) + len(end)
    raw = raw[:first] + raw[last:]
    for operation in reversed(GAUSSIAN_REGISTRATION_OPERATIONS):
        assert raw.count(operation["current_text"]) == 1
        raw = raw.replace(operation["current_text"], operation["previous_text"], 1)
    assert pin(raw.encode()) == GAUSSIAN_REGISTRATION_CONTROL_BEFORE
    return raw
# END EXACT GAUSSIAN192 ORIGINAL CONTROL INVERSES


# BEGIN EXACT MAINFF52 BUILD CONTROLS
MAINFF52_HELPER_BEFORE = (25866, '39f37ae8ba101fd0fcba5b783bf0096cb58be31e73436e97de40abd3cade26df')
MAINFF52_HELPER_AFTER = (30084, '8e94e0f28aa260146292e399f70b45b4931e54cd4e21af2e2feeb97376bcba54')
MAINFF52_REGISTRATION_BEFORE = (57605, '9d310f96f89e6e1dd3785205a254082cb9a7be460954aedaf7cf1c79c5f60446')
MAINFF52_HELPER_BLOCK_SHA256 = '8d87366de2920253d47a26e0ec0bece8d93b627ca7c2ad3b01f8856f5652305b'
MAINFF52_ADAPTER_CALL = '    content = project_mainff52_build(path, content)\n'


def inverse_mainff52_helper(raw):
    raw = inverse_gaussian_helper(raw)
    assert type(raw) is str and pin(raw.encode()) == MAINFF52_HELPER_AFTER
    begin = "\n# BEGIN EXACT MAINFF52 BUILD SOURCE COMPOSITION\n"
    end = "# END EXACT MAINFF52 BUILD SOURCE COMPOSITION\n\n"
    assert raw.count(begin) == raw.count(end) == 1
    first, last = raw.index(begin), raw.index(end) + len(end)
    assert hashlib.sha256(raw[first:last].encode()).hexdigest() == MAINFF52_HELPER_BLOCK_SHA256
    raw = raw[:first] + raw[last:]
    assert raw.count(MAINFF52_ADAPTER_CALL) == 1
    raw = raw.replace(MAINFF52_ADAPTER_CALL, "", 1)
    assert pin(raw.encode()) == MAINFF52_HELPER_BEFORE
    return raw


def inverse_mainff52_registration_test(raw):
    raw = inverse_gaussian_controls(raw)
    assert type(raw) is str
    for begin, end in (
            ("\n# BEGIN EXACT MAINFF52 BUILD CONTROLS\n",
             "# END EXACT MAINFF52 BUILD CONTROLS\n\n"),
            ("\n    # BEGIN EXACT MAINFF52 BUILD TEST METHODS\n",
             "    # END EXACT MAINFF52 BUILD TEST METHODS\n\n")):
        raw = remove_phase_owner_block(raw, begin, end)
    for line in ("    raw = inverse_mainff52_helper(raw)\n",
                 "    raw = inverse_mainff52_registration_test(raw)\n",
                 '            current = API.project_mainff52_build(item["path"], current)\n'):
        assert raw.count(line) == 1
        raw = raw.replace(line, "", 1)
    assert pin(raw.encode()) == MAINFF52_REGISTRATION_BEFORE
    return raw
# END EXACT MAINFF52 BUILD CONTROLS


# BEGIN EXACT MAIN3D7 SOURCE CONTROLS
MAIN3D7_HELPER_BEFORE = (19439, '83c11c8232fcb366a5964b0b010cd90665f15546c9e6c8a466ab305f71238232')
MAIN3D7_HELPER_AFTER = (25866, '39f37ae8ba101fd0fcba5b783bf0096cb58be31e73436e97de40abd3cade26df')
MAIN3D7_DIGEST_BEFORE = (18529, '0f6052c7e5c2fc5d0393345da6a1e23b79d17873a5036d8e21d2d1d84921756e')
MAIN3D7_DIGEST_AFTER = (18605, 'c87f99859e13254225852391abbf2d5366dee9c99fb43f9846c797749fe7d9bb')
MAIN3D7_ABI_UNCHANGED = (15059, 'f17bcfbf6bd1e3e2d92391799e412623988cb88b708e846d233bf74e4ced847b')
MAIN3D7_REGISTRATION_BEFORE = (46403, '5f487e89016b39862356952b2873cd1cbacf2e2aa4fdc60a6e1546d53216421a')
MAIN3D7_HELPER_BLOCK_SHA256 = '1fb1aba965a56ba05dfa6fc32fd08a5cd40d0964964a1d788605023ea7f75914'
MAIN3D7_PHASE_CALL_BEFORE = '        exact(item, (Path(root) / item["path"]).read_bytes())\n'
MAIN3D7_PHASE_CALL_AFTER = '        exact(item, project_main3d7_source(\n            item["path"], (Path(root) / item["path"]).read_bytes()))\n'
MAIN3D7_PRODUCTION_CALL_BEFORE = '        assert type(content) is bytes\n        row = self.production[path]\n'
MAIN3D7_PRODUCTION_CALL_AFTER = '        assert type(content) is bytes\n        if self.composed:\n            content = project_main3d7_source(path, content)\n        row = self.production[path]\n'
MAIN3D7_DIGEST_CALL_BEFORE = '        for row in frozen:\n            exact(row, (ROOT / row["path"]).read_bytes())\n'
MAIN3D7_DIGEST_CALL_AFTER = '        for row in frozen:\n            exact(row, self.composition.project_current_main_source(\n                row["path"], (ROOT / row["path"]).read_bytes()))\n'


def inverse_main3d7_helper(raw):
    raw = inverse_mainff52_helper(raw)
    assert type(raw) is str and pin(raw.encode()) == MAIN3D7_HELPER_AFTER
    begin = "\n# BEGIN EXACT MAIN3D7 SOURCE COMPOSITION\n"
    end = "# END EXACT MAIN3D7 SOURCE COMPOSITION\n\n"
    assert raw.count(begin) == raw.count(end) == 1
    first, last = raw.index(begin), raw.index(end) + len(end)
    assert hashlib.sha256(raw[first:last].encode()).hexdigest() == MAIN3D7_HELPER_BLOCK_SHA256
    raw = raw[:first] + raw[last:]
    raw = remove_phase_owner_block(
        raw, "\n    # BEGIN EXACT MAIN3D7 COMPOSITION ADAPTER\n",
        "    # END EXACT MAIN3D7 COMPOSITION ADAPTER\n\n")
    for current, previous in (
            (MAIN3D7_PHASE_CALL_AFTER, MAIN3D7_PHASE_CALL_BEFORE),
            (MAIN3D7_PRODUCTION_CALL_AFTER, MAIN3D7_PRODUCTION_CALL_BEFORE)):
        assert raw.count(current) == 1
        raw = raw.replace(current, previous, 1)
    assert pin(raw.encode()) == MAIN3D7_HELPER_BEFORE
    return raw


def inverse_main3d7_digest_control(raw, path="hia/tests/test_memory_projection_digest_source.py"):
    assert type(raw) is str
    assert path in ("hia/tests/test_memory_projection_digest_source.py",
                    "hia/tests/test_memory_projection_digest_abi.py")
    raw = API.project_reviewed_cfg_source(path, raw.encode()).decode()
    observed = pin(raw.encode())
    if observed == MAIN3D7_ABI_UNCHANGED:
        return raw
    assert observed == MAIN3D7_DIGEST_AFTER
    assert raw.count(MAIN3D7_DIGEST_CALL_AFTER) == 1
    raw = raw.replace(MAIN3D7_DIGEST_CALL_AFTER, MAIN3D7_DIGEST_CALL_BEFORE, 1)
    assert pin(raw.encode()) == MAIN3D7_DIGEST_BEFORE
    return raw


def inverse_main3d7_registration_test(raw):
    raw = inverse_mainff52_registration_test(raw)
    assert type(raw) is str
    for begin, end in (
            ("\n# BEGIN EXACT MAIN3D7 SOURCE CONTROLS\n",
             "# END EXACT MAIN3D7 SOURCE CONTROLS\n\n"),
            ("\n    # BEGIN EXACT MAIN3D7 TEST METHODS\n",
             "    # END EXACT MAIN3D7 TEST METHODS\n\n")):
        raw = remove_phase_owner_block(raw, begin, end)
    for line in (
            "    raw = inverse_main3d7_helper(raw)\n",
            "    raw = inverse_main3d7_digest_control(raw)\n",
            "    raw = inverse_main3d7_registration_test(raw)\n"):
        assert raw.count(line) == 1
        raw = raw.replace(line, "", 1)
    assert pin(raw.encode()) == MAIN3D7_REGISTRATION_BEFORE
    return raw
# END EXACT MAIN3D7 SOURCE CONTROLS


# BEGIN EXACT MAIN PHASE PRODUCTION LAYER
MAIN_PHASE_MANIFEST_SHA256 = '5998e9c1d407b0f62b2fbd44c6a16c1399d8ac0e1227f039a2efe04ba3901720'
MAIN_PHASE_OLD_MANIFEST = (60364, "061d9cbb4e2184fc9c3b56dbe24d7679c680d79578046bcfd02afb5bff3495bd")
MAIN_PHASE_LAYER = json.loads('[{"path": "codex-rs/utils/hia-native/Cargo.toml", "current_identity": {"bytes": 6035, "sha256": "b529511e6eecd32d544bb21bebb2281a9f3b9a5132ef054875a9ddd2bf431cf1", "git_blob": "3be44e41cb89c9b477d5478ffba055b79f58f66e"}, "previous_identity": {"bytes": 5998, "sha256": "753c0f7f1853060c81ce1fba644283267c3f6f9182a0dcbbdb20954cca3dbe7b", "git_blob": "47c060069e84c3c47f72829d6eadfc417765225f"}, "operations": [{"occurrences": 1, "current_text": "neuron-phase-belief = [\\"hia-native\\"]\\n", "predecessor_text": ""}]}, {"path": "codex-rs/utils/hia-native/build.rs", "current_identity": {"bytes": 19241, "sha256": "6ce57033123da9c12311619ddd5d67cb01f7d1d5dff77e516c2f35e1af05d1d2", "git_blob": "db4148160bc0e7104aff4b8c01c20e917c1110a5"}, "previous_identity": {"bytes": 18626, "sha256": "a79080bba2390e0bb6ee11f504f8a2396e08f1f5239b663c73f7b9975bd25255", "git_blob": "813abacfa7f2db0768c719338a6faf78fc86ea12"}, "operations": [{"occurrences": 1, "current_text": "    if std::env::var_os(\\"CARGO_FEATURE_NEURON_PHASE_BELIEF\\").is_some() {\\n        link_native(\\"neuron_phase_belief\\");\\n        // link_native has admitted and captured these exact archive bytes.\\n        let out =\\n            std::path::PathBuf::from(std::env::var_os(\\"OUT_DIR\\").expect(\\"Cargo output directory\\"));\\n        let archive = std::fs::read(out.join(\\"libcodex_hia_neuron_phase_belief.a\\"))\\n            .expect(\\"read admitted Phase archive from Cargo output directory\\");\\n        println!(\\n            \\"cargo:rustc-env=CODEX_HIA_PHASE_BELIEF_ARCHIVE_SHA256={}\\",\\n            hia_sha256(&archive)\\n        );\\n    }\\n", "predecessor_text": ""}]}, {"path": "codex-rs/utils/hia-native/src/lib.rs", "current_identity": {"bytes": 32557, "sha256": "32710ba02df654c383ed869dc6f1a789cc622459a707de964f4b17e9adcc39f3", "git_blob": "7e2b45f1fa3541617e93c74f73b5da39da864c54"}, "previous_identity": {"bytes": 32259, "sha256": "c09e02c688e7c1a09252951fe8703f69c9f867126c97b9eecb0cfbbae220fce5", "git_blob": "34ae71c422d749107ebdbd465f19b2461e61911f"}, "operations": [{"occurrences": 1, "current_text": "    feature = \\"neuron-phase-belief\\",\\n", "predecessor_text": ""}, {"occurrences": 1, "current_text": "\\n#[cfg(feature = \\"neuron-phase-belief\\")]\\nmod neuron_phase_belief;\\n#[cfg(feature = \\"neuron-phase-belief\\")]\\npub use neuron_phase_belief::NEURON_PHASE_BELIEF_ARCHIVE_SHA256;\\n#[cfg(feature = \\"neuron-phase-belief\\")]\\npub use neuron_phase_belief::neuron_phase_belief;\\n", "predecessor_text": ""}]}]')


def inverse_main_phase_manifest(raw):
    assert type(raw) is bytes
    assert hashlib.sha256(raw).hexdigest() == MAIN_PHASE_MANIFEST_SHA256
    value = json.loads(raw)
    for item in MAIN_PHASE_LAYER:
        row, = [row for row in value["production_sources"]
                if row["path"] == item["path"]]
        assert json.dumps(row["current_identity"], sort_keys=True, allow_nan=False) == json.dumps(
            item["current_identity"], sort_keys=True, allow_nan=False)
        assert json.dumps(row["operations"][:len(item["operations"])], sort_keys=True, allow_nan=False) == json.dumps(
            item["operations"], sort_keys=True, allow_nan=False)
        del row["operations"][:len(item["operations"])]
        row["current_identity"] = copy.deepcopy(item["previous_identity"])
    restored = API.encoded(value)
    assert pin(restored) == MAIN_PHASE_OLD_MANIFEST
    return restored


def inverse_main_phase_binding(raw):
    assert type(raw) is bytes
    inverse_main_phase_manifest((ROOT / API.MANIFEST).read_bytes())
    before = ('MANIFEST_SHA256 = "' + MAIN_PHASE_MANIFEST_SHA256 + '"').encode()
    after = ('MANIFEST_SHA256 = "' + MAIN_PHASE_OLD_MANIFEST[1] + '"').encode()
    assert raw.count(before) == 1
    return raw.replace(before, after, 1)
# END EXACT MAIN PHASE PRODUCTION LAYER


# BEGIN EXACT PHASE OWNER CONTROL LAYER
PHASE_OWNER_ADDED_INPUT_LINES = ('  "codex-rs/hepta-neuron/BUILD.bazel",\n', '  "codex-rs/hepta-neuron/Cargo.toml",\n', '  "codex-rs/hepta-neuron/src/cell_phase_belief_clone_tests.rs",\n', '  "codex-rs/hepta-neuron/src/cell_phase_belief_hia_evidence.rs",\n', '  "codex-rs/hepta-neuron/src/cell_phase_belief_hia_tests.rs",\n', '  "codex-rs/hepta-neuron/src/phase_belief_cell.rs",\n', '  "codex-rs/hepta-neuron/src/phase_belief_clone.rs",\n', '  "codex-rs/hepta-neuron/src/phase_belief_forecast.rs",\n', '  "codex-rs/hepta-neuron/src/phase_belief_native.rs",\n', '  "codex-rs/hepta-neuron/src/phase_belief_native_test_calls.rs",\n', '  "codex-rs/hepta-neuron/src/phase_belief_native_tests.rs",\n', '  "codex-rs/utils/hia-native/fixtures/phase_belief_oracle_v1.tsv",\n', '  "codex-rs/utils/hia-native/src/neuron_phase_belief.rs",\n', '  "codex-rs/utils/hia-native/src/neuron_phase_belief_tests.rs",\n')
PHASE_OWNER_PREVIOUS_ROLES = (313203, '931514d4201be3947a08dee26ad8dcc0f1aa0bb7059e62200657bba89de26c81')
PHASE_OWNER_PREVIOUS_CONTRACT = (38256, '2301b02bf3cc912da5a3d24fc95066b02509189e7fe6bf766c08d385c2474b07')
PHASE_OWNER_PREVIOUS_CURRENT_ROWS = json.loads('[{"path": "codex-rs/.config/nextest.toml", "bytes": 10655, "sha256": "74de4be3fc73f97ff774b1087fa64569e689e2784cd5e66e47b504752eafdb8c", "git_blob": "475488627a84f6dba72a209f93c0ea125774a224"}, {"path": "codex-rs/Cargo.lock", "bytes": 426853, "sha256": "e761f34c0388cfaad6f981e8a77acca463ac788bf435025399019792ed86dbc5", "git_blob": "f63387c35f512f071e74c5e2f45ee4083e477dc3"}, {"path": "codex-rs/Cargo.toml", "bytes": 24979, "sha256": "2be7065f024e5dc1d22d594d0792061329cf2b61d7bd483cb4a0fc70b9da91f6", "git_blob": "725fb4f2439f163bd6bc2a20c7a25ea2348091fb"}, {"path": "codex-rs/hepta-contracts/src/receipt.rs", "bytes": 4973, "sha256": "06d7bef52524048e0f9e2577dcc4a0d80b5043bcc780dacadca792e7d5f561eb", "git_blob": "bc8bb81d4e29d54877fb406899aa9269a924c444"}, {"path": "codex-rs/hepta-memory/BUILD.bazel", "bytes": 965, "sha256": "a64d91f9d0e09e60bd924e685986607231c84c98df0d5623c5d5e9bf7ba2fbe6", "git_blob": "c0aac1d0da511e08b52e96e5d2198d16c5ba8e6a"}, {"path": "codex-rs/hepta-memory/Cargo.toml", "bytes": 2977, "sha256": "1e1963c1ab78ab05d204bcd51aa035ba2a3d9e60af8bf51c4ed2d9e17da715d1", "git_blob": "691c152893fdeb35473530d854eb97358d284ef3"}, {"path": "codex-rs/hepta-memory/src/cognitive_kg_benchmark_tests.rs", "bytes": 21192, "sha256": "abfb970c3931af5c7de8219762425fb2fe94d1c9455806976191c5044b390716", "git_blob": "44ef4b5f7357123fa6a3f4e2c12025508aab01a1"}, {"path": "codex-rs/hepta-memory/src/cognitive_kg_calculation_reference.rs", "bytes": 9903, "sha256": "11410bbf3b0795eaef1b9db85a15806b3e2ac739f2c270cf17e931a9e4968d49", "git_blob": "e048c4e4584d634cc21779388907fd068d578648"}, {"path": "codex-rs/hepta-memory/src/cognitive_kg_history_tests.rs", "bytes": 9992, "sha256": "a1b1b0dd64ac6472f2e8504d921c73c16724e456388d94ebbb722e9b6a56105f", "git_blob": "6c25e1a74eb7e83751b2019ee1a04bf389f9a9b6"}, {"path": "codex-rs/hepta-memory/src/cognitive_kg_oracle_tests.rs", "bytes": 20842, "sha256": "2b68fb785bc1278f173e913898ad9b5c3e161caa370a0f81db009a4e502d64ce", "git_blob": "2298a8a467918d0f484618a803019e38ed6ae358"}, {"path": "codex-rs/hepta-memory/src/cognitive_kg_store.rs", "bytes": 55407, "sha256": "10d92bc90aa176e9909c62240ff4c59650d65ad4cb1ac407f26206c80c122061", "git_blob": "ab2726f03ca69f1c2c96bc6b9c00137f7270ee6b"}, {"path": "codex-rs/hepta-memory/src/cognitive_kg_store_tests.rs", "bytes": 5576, "sha256": "63bf89ec0d13eadf4f380182eadc6ea8b86336a2127b03c2fe331a88bf39b328", "git_blob": "4a322d333003a44930c275f908dfc8bf6900c9c6"}, {"path": "codex-rs/hepta-memory/src/cognitive_retrieval_tests.rs", "bytes": 24231, "sha256": "07ee84661d2d00019a1da776ed24913c19b70d875c8f89fa211ccbfee9657c03", "git_blob": "b0a0c3b6c9b73512624f877cb7d842dcb05e18fa"}, {"path": "codex-rs/hepta-memory/src/cognitive_store.rs", "bytes": 76235, "sha256": "a43d22d596e5b8f6d08e0ba59c5ae137d81bbeb38ed550556ed688693f290553", "git_blob": "f576ec173e21c81dc1c659a5b6a21a4c51dd1db2"}, {"path": "codex-rs/hepta-memory/src/cognitive_store_tests.rs", "bytes": 44078, "sha256": "0ea9edce63c4073cb370353cf19afc64f3a192b7baf46173f80f6a4b6bae5e21", "git_blob": "5b6993b778883d1bc2f5e3e7bfcaa6e4c26360e3"}, {"path": "codex-rs/hepta-memory/src/framing.rs", "bytes": 1280, "sha256": "95af3ea198d77dfd1012d43d65159ccfedd1d4c668aec738772c4044c3d14483", "git_blob": "cab115c3246c0dfc2f0f262e0cf536c38b0f9878"}, {"path": "codex-rs/hepta-memory/src/lib.rs", "bytes": 26412, "sha256": "00b3ee79bbc96c76c19fb0e7f127cfa4ae48a3bdec353c63b5be4276d39a5bb4", "git_blob": "1cde060e74b6b61e580fdf7af28ccfa9bcbc31c7"}, {"path": "codex-rs/hepta-memory/src/local_compact_executor_tests.rs", "bytes": 90072, "sha256": "06c68d472e875063cc89fccb25004f5d71a2bad9df9fd62966d508584f0ce8be", "git_blob": "ca204c87736108aa0b83847a187023cf7aa0d4a0"}, {"path": "codex-rs/hepta-memory/src/memory_projection_digest.rs", "bytes": 1121, "sha256": "fccfe436eadb435f8c71b522fc1b17bc5890e697899f480fc1c630f8b900af9f", "git_blob": "c79df4a2b45d10a90133e6859d7639167e6d7b7c"}, {"path": "codex-rs/hepta-memory/src/memory_projection_digest_native.rs", "bytes": 14859, "sha256": "229cbe09dd97893ba9b5c518eb8b6a72615b1e958dfc4c070b79d543051cd7f2", "git_blob": "dacf7a643465074a22813ff170ee6029bb13b60c"}, {"path": "codex-rs/hepta-memory/src/memory_projection_digest_native_tests.rs", "bytes": 14888, "sha256": "640b581137ae66c566b341a25cdb564ae8fb78697508c38e81484c7a1048d821", "git_blob": "ad0c92b5291f7446e44476318090791efe530ea4"}, {"path": "codex-rs/rust-toolchain.toml", "bytes": 78, "sha256": "e8b379eaa492bf59d35187de269afd1c4f55d85e0322f6fea32803a3fec1a380", "git_blob": "917d2492264a35bc9c0feaef41878d8825870866"}, {"path": "codex-rs/utils/hia-native/BUILD.bazel", "bytes": 738, "sha256": "0f90c99a4ec92ea8b319d0298fed3c38c6e37775c8ab7690a70b998fe1d52424", "git_blob": "38c0a1a0fcd91165a38fea68a8425e25df2a4d61"}, {"path": "codex-rs/utils/hia-native/Cargo.toml", "bytes": 6035, "sha256": "b529511e6eecd32d544bb21bebb2281a9f3b9a5132ef054875a9ddd2bf431cf1", "git_blob": "3be44e41cb89c9b477d5478ffba055b79f58f66e"}, {"path": "codex-rs/utils/hia-native/build.rs", "bytes": 19241, "sha256": "6ce57033123da9c12311619ddd5d67cb01f7d1d5dff77e516c2f35e1af05d1d2", "git_blob": "db4148160bc0e7104aff4b8c01c20e917c1110a5"}, {"path": "codex-rs/utils/hia-native/src/borrowed.rs", "bytes": 1583, "sha256": "64befd08864665eaa9bfe8d9bd8364e6ad07eb3bfa47a8a72da7ab423e910228", "git_blob": "2f93b71eaea6ed258360c0963553820531b8998a"}, {"path": "codex-rs/utils/hia-native/src/lib.rs", "bytes": 32557, "sha256": "32710ba02df654c383ed869dc6f1a789cc622459a707de964f4b17e9adcc39f3", "git_blob": "7e2b45f1fa3541617e93c74f73b5da39da864c54"}, {"path": "codex-rs/utils/hia-native/src/memory_projection_digest.rs", "bytes": 624, "sha256": "344e259c15e0f5592184ed7cb5a80171fdf896b58d42a0d6940fb58f6836f6b0", "git_blob": "0fc5512b14f5b50020681753d8707e771a9a3a41"}, {"path": "hia/author_memory_projection_digest.py", "bytes": 29627, "sha256": "a924f25004d2cbbc3267d6abc8a837db2fc99d4aa63feb3bf69684e9010b1a28", "git_blob": "64e32af73f60b34ca78e8ad139851f943abd6bb6"}, {"path": "hia/build.py", "bytes": 44993, "sha256": "0e98dceacb4202534bd09946b4740b7382fada2d2ca8901d6b41daf9aceca55b", "git_blob": "6085e6bad0beb600782d81b2a443fca8ac3a6765"}, {"path": "hia/cargo_build.rs", "bytes": 18654, "sha256": "14c86695afacc5b2698738c206e3a4b5e069da525c378aa76b76700d39eeb48b", "git_blob": "3dd73ee702936c4ef8802aaf782bfd034b20940a"}, {"path": "hia/consumer_manifest.py", "bytes": 12708, "sha256": "eea04aefa9c4fef21e2617fd5e810c3caec8e0d9989b1821491cc96162898b45", "git_blob": "db4ac91bcc8713740564cf47432277c709468448"}, {"path": "hia/control_candidate_digest.hepta", "bytes": 213943, "sha256": "d754b276c6a541c67c9c65122093ad869d9e3aea85f1c0c0ae05b79711b7983b", "git_blob": "693d6b714aaf79dc486f0b3b03e641d68030f408"}, {"path": "hia/joint_module_roles.json", "bytes": 313203, "sha256": "931514d4201be3947a08dee26ad8dcc0f1aa0bb7059e62200657bba89de26c81", "git_blob": "02cdad409b20e0d343a1eb1c6bdb06f56a926cdb"}, {"path": "hia/memory_projection_canonicalize.hepta", "bytes": 280530, "sha256": "d9ffd93ce2ef81a24b3151dd48d3635aa7ea2f34301d0ef654703e8a11a06f1a", "git_blob": "470be5a467b120af1cf2b0fb5803c9333f84a472"}, {"path": "hia/memory_projection_digest.hepta", "bytes": 196737, "sha256": "00628e131e2880186db698e36517cfa409e266975e4a581bc5327f28112ac09f", "git_blob": "ce7312c228014f85db142fcd2d0a511f97779de1"}, {"path": "hia/memory_projection_digest_composition.json", "bytes": 61807, "sha256": "5998e9c1d407b0f62b2fbd44c6a16c1399d8ac0e1227f039a2efe04ba3901720", "git_blob": "49d2439e93f7836034758756e71c9e8a346f7b19"}, {"path": "hia/memory_projection_digest_composition.py", "bytes": 12269, "sha256": "f6522d522226e5263e81dea509933c4dff1937e61c41e17cf5547f5ce427034d", "git_blob": "bcbedb3b0a819f6aaaa3ac608299e08cf75f21ee"}, {"path": "hia/neuron_phase_belief.hepta", "bytes": 54770, "sha256": "beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676", "git_blob": "e6094b9d7f16dfe103a17a98dace3824f279a52d"}, {"path": "hia/tests/memory_projection_digest_raw.py", "bytes": 24355, "sha256": "ddcdc7dfe034f20d505d57884679b9468a6046e201090e47903e9d3329d564ab", "git_blob": "d3f4c60d9539e12e056c8df86e5675ba04983774"}, {"path": "hia/tests/test_memory_projection_digest_abi.py", "bytes": 14262, "sha256": "8ac2ba5416cd5a71964e829747fe572e94f6ffe065f26b2d4a55d686a6649754", "git_blob": "ceb08658d87ff1802c07bc6edfec5a59dca54782"}, {"path": "hia/tests/test_memory_projection_digest_composition.py", "bytes": 7449, "sha256": "d4a35dc23e3b697546e35e195b4127a3afa626f2fdcf7d1463c569b3180e32ce", "git_blob": "f8fb90a7a61d4475496991492598c13b8310b79a"}, {"path": "hia/tests/test_memory_projection_digest_source.py", "bytes": 17732, "sha256": "b54a0a5b1f16369113d315440773c5ce2bc6133dcaf9d5cc5b63f5c8520450f7", "git_blob": "516bf922c4e20ce9c7e865d6d88845b2e5edbfde"}, {"path": "hia/tests/test_network_host_abi.py", "bytes": 30924, "sha256": "780acce5444816413a3cb1350d32f73661050d51a9c316d43a91b1fcd3e5b86f", "git_blob": "ec6dd387b14db878c0c464c9d81d83731cd39285"}, {"path": "hia/tests/test_neuron_phase_belief_registration.py", "bytes": 26542, "sha256": "d829bb387c0a4716f55e941f766e8fdcb78978156c72fbe0fb719a05d203a391", "git_blob": "06456da7a5665bd6324a855f603338bb7c8325ab"}, {"path": "hia/toolchain.json", "bytes": 6485, "sha256": "b7428f551ca9fe8022b9e2d7f0d3bf9e9b799ed4f0576805f133a7fa1aaa1bb7", "git_blob": "4d900f355baefbdb368e5e1e2e68c3715b50240a"}, {"path": "justfile", "bytes": 8121, "sha256": "8f0566b32f7c54bbc1bc6ce9ed777da277e33d9031ae6a5f4ef2f35db99162ed", "git_blob": "619dd8663edee70e2511edbaddcee80ebd811145"}, {"path": "scripts/run-nextest.py", "bytes": 15229, "sha256": "5efad4a09c28a097698fc30bf53cb798e47ac3a7fa2739b265602536dfc804aa", "git_blob": "d6c66d5de62b45279bd88ba1f58b4fcdf6e7ef9d"}]')
PHASE_OWNER_ORIGINAL_HELPER = (12269, 'f6522d522226e5263e81dea509933c4dff1937e61c41e17cf5547f5ce427034d')


def remove_phase_owner_block(raw, begin, end):
    assert type(raw) is str
    assert raw.count(begin) == raw.count(end) == 1
    first, last = raw.index(begin), raw.index(end) + len(end)
    return raw[:first] + raw[last:]


def inverse_phase_owner_helper(raw):
    raw = inverse_main3d7_helper(raw)
    raw = remove_phase_owner_block(
        raw, "\n# BEGIN EXACT PHASE OWNER SOURCE REGISTRATION\n",
        "# END EXACT PHASE OWNER SOURCE REGISTRATION\n\n")
    call = "    row = project_phase_consumer_role(root, row)\n    rows[-1] = row\n"
    assert raw.count(call) == 1
    raw = raw.replace(call, "", 1)
    assert pin(raw.encode()) == PHASE_OWNER_ORIGINAL_HELPER
    return raw


def inverse_phase_owner_input_lines(raw, path):
    raw = inverse_main3d7_digest_control(raw, path)
    assert type(raw) is str
    for line in PHASE_OWNER_ADDED_INPUT_LINES:
        assert raw.count(line) == 1
        raw = raw.replace(line, "", 1)
    return raw


def inverse_phase_owner_test(raw):
    raw = inverse_main3d7_registration_test(raw)
    raw = remove_phase_owner_block(
        raw, "\n# BEGIN EXACT PHASE OWNER CONTROL LAYER\n",
        "# END EXACT PHASE OWNER CONTROL LAYER\n\n")
    raw = remove_phase_owner_block(
        raw, "\n    # BEGIN EXACT PHASE OWNER CONTROLS\n",
        "    # END EXACT PHASE OWNER CONTROLS\n\n")
    for line, count in [('        cls.roles["modules"][-1] = API.project_phase_consumer_role(ROOT, cls.roles["modules"][-1])\n', 1), ('        raw = inverse_phase_owner_helper(raw)\n', 1), ('        raw = inverse_phase_owner_input_lines(raw)\n', 2), ('        raw = inverse_phase_owner_test(raw)\n', 1)]:
        assert raw.count(line) == count
        raw = raw.replace(line, "")
    assert pin(raw.encode()) == (26542, "d829bb387c0a4716f55e941f766e8fdcb78978156c72fbe0fb719a05d203a391")
    return raw
# END EXACT PHASE OWNER CONTROL LAYER


class PhaseRegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        cls.roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())
        cls.lock, cls.roles = API.project_gaussian_registration(ROOT, cls.lock, cls.roles)
        cls.roles["modules"][-1] = API.project_phase_consumer_role(ROOT, cls.roles["modules"][-1])
        cls.composition = API.Composition(ROOT)

    def reject(self, lock, roles):
        with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
            self.composition.project_registrations(lock, roles)

    def test_complete_191_has_exact_190_inverse_without_mutation(self):
        before_lock = copy.deepcopy(self.lock)
        before_roles = copy.deepcopy(self.roles)
        self.assertEqual(len(self.lock["modules"]), 191)
        self.assertEqual(len(self.roles["modules"]), 191)
        lock, roles = API.project_phase_registration(ROOT, self.lock, self.roles)
        self.assertEqual(pin(API.encoded(lock)), ORIGINAL_190["hia/toolchain.json"])
        self.assertEqual(pin(API.encoded(roles)), ORIGINAL_190["hia/joint_module_roles.json"])
        self.assertEqual(self.lock, before_lock)
        self.assertEqual(self.roles, before_roles)
        self.assertIsNot(lock, self.lock)
        self.assertIsNot(roles, self.roles)

    def test_original_190_and_189_views_are_idempotent(self):
        lock, roles = API.project_phase_registration(ROOT, self.lock, self.roles)
        self.assertEqual(API.project_phase_registration(ROOT, lock, roles), (lock, roles))
        old_lock, old_roles, composed = self.composition.project_registrations(lock, roles)
        self.assertIs(composed, True)
        self.assertEqual(len(old_lock["modules"]), 189)
        self.assertEqual(API.project_phase_registration(ROOT, old_lock, old_roles),
                         (old_lock, old_roles))
        self.assertEqual(self.composition.project_registrations(self.lock, self.roles),
                         (old_lock, old_roles, True))

    def test_missing_duplicate_reordered_and_unknown_phase_entries_reject(self):
        variants = []
        lock = copy.deepcopy(self.lock)
        lock["modules"].pop()
        variants.append((lock, self.roles))
        roles = copy.deepcopy(self.roles)
        roles["modules"].pop()
        variants.append((self.lock, roles))
        for name in ("neuron_phase_belief", "unexpected_phase_module"):
            lock, roles = copy.deepcopy(self.lock), copy.deepcopy(self.roles)
            lock["modules"].append(name)
            roles["modules"].append(dict(roles["modules"][-1], module=name))
            variants.append((lock, roles))
        lock, roles = copy.deepcopy(self.lock), copy.deepcopy(self.roles)
        lock["modules"][-2:] = lock["modules"][-2:][::-1]
        roles["modules"][-2:] = roles["modules"][-2:][::-1]
        variants.append((lock, roles))
        for lock, roles in variants:
            with self.subTest(modules=lock["modules"][-3:]):
                self.reject(lock, roles)

    def test_phase_profile_is_exact_and_never_a_memory_profile(self):
        for value in (None, False, 0, [], {}, "u64-pair-to-u64-v1"):
            lock = copy.deepcopy(self.lock)
            lock["entry_profiles"]["neuron_phase_belief"] = value
            with self.subTest(value=value):
                self.reject(lock, self.roles)
        lock = copy.deepcopy(self.lock)
        del lock["entry_profiles"]["neuron_phase_belief"]
        self.reject(lock, self.roles)
        lock = copy.deepcopy(self.lock)
        lock["memory_profiles"]["neuron_phase_belief"] = "borrowed-buffers-u32-v1"
        self.reject(lock, self.roles)
        old_lock, old_roles = API.project_phase_registration(ROOT, self.lock, self.roles)
        old_lock["entry_profiles"]["neuron_phase_belief"] = "borrowed-buffers-u32-v1"
        self.reject(old_lock, old_roles)

    def test_all_phase_authority_booleans_have_exact_types(self):
        fields = (
            "production_protocol_superseded", "historical_qualification_transferred",
            "performance_qualified", "production_owner_linked",
        )
        for field in fields:
            for value in (True, 0, 0.0, None, "false"):
                roles = copy.deepcopy(self.roles)
                roles["modules"][-1][field] = value
                with self.subTest(field=field, value=value):
                    self.reject(self.lock, roles)
        for value in (False, 1, 1.0, None, "true"):
            roles = copy.deepcopy(self.roles)
            roles["modules"][-1]["static_native_qualification_required"] = value
            with self.subTest(value=value):
                self.reject(self.lock, roles)

    def test_every_phase_metadata_field_and_extra_field_are_bound(self):
        row = self.roles["modules"][-1]
        for field in row:
            roles = copy.deepcopy(self.roles)
            del roles["modules"][-1][field]
            with self.subTest(missing=field):
                self.reject(self.lock, roles)
        for field, value in (
            ("role", "current_opt_in_production"),
            ("replacement", "memory_projection_canonicalize"),
            ("production_link_sites", ["codex-rs/utils/hia-native/build.rs"]),
            ("consumer_packages", [{"package": "codex-hepta-neuron"}]),
            ("source_sha256", "0" * 64),
            ("source_git_blob", "0" * 40),
            ("hia_source", "hia/memory_projection_canonicalize.hepta"),
            ("authored_from_revision", "0" * 40),
            ("raw_abi_gate", "test_neuron_phase_belief_abi.py"),
            ("unexpected", False),
        ):
            roles = copy.deepcopy(self.roles)
            roles["modules"][-1][field] = value
            with self.subTest(field=field):
                self.reject(self.lock, roles)

    def test_complete_static_source_is_read_and_bound(self):
        source = (ROOT / "hia/neuron_phase_belief.hepta").read_bytes()
        API.exact(API.PHASE_IDENTITY, source)
        for changed in (source + b"\n", source[:-1], bytes([source[0] ^ 1]) + source[1:]):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                path = root / "hia/neuron_phase_belief.hepta"
                path.parent.mkdir()
                path.write_bytes(changed)
                with self.assertRaises(AssertionError):
                    API.project_phase_registration(root, self.lock, self.roles)

    def test_other_module_and_root_metadata_are_not_normalized(self):
        for field, value in (("source_sha256", "0" * 64), ("role", "retained_oracle_only")):
            roles = copy.deepcopy(self.roles)
            roles["modules"][0][field] = value
            with self.subTest(field=field):
                self.reject(self.lock, roles)
        roles = copy.deepcopy(self.roles)
        roles["unexpected"] = False
        self.reject(self.lock, roles)
        lock = copy.deepcopy(self.lock)
        lock["borrowed_buffer_capacity"] += 1
        self.reject(lock, self.roles)
        lock = copy.deepcopy(self.lock)
        lock["unexpected"] = False
        self.reject(lock, self.roles)

    def test_phase_removal_preserves_every_other_registration_item(self):
        lock, roles = API.project_phase_registration(ROOT, self.lock, self.roles)
        expected_lock, expected_roles = copy.deepcopy(self.lock), copy.deepcopy(self.roles)
        self.assertEqual(expected_lock["modules"].pop(), API.PHASE_MODULE)
        self.assertEqual(expected_roles["modules"].pop(), API.PHASE_ROLE)
        self.assertEqual(expected_lock["entry_profiles"].pop(API.PHASE_MODULE), API.PHASE_PROFILE)
        self.assertEqual(API.encoded(lock), API.encoded(expected_lock))
        self.assertEqual(API.encoded(roles), API.encoded(expected_roles))

    def test_original_memory_implementation_and_controls_have_complete_inverses(self):
        raw = SOURCE.read_text()
        raw = inverse_phase_owner_helper(raw)
        begin = "\n# BEGIN EXACT PHASE REGISTRATION LAYER\n"
        end = "# END EXACT PHASE REGISTRATION LAYER\n\n"
        self.assertEqual(raw.count(begin), 1)
        self.assertEqual(raw.count(end), 1)
        start, stop = raw.index(begin), raw.index(end) + len(end)
        block = raw[start:stop]
        self.assertEqual(hashlib.sha256(block.encode()).hexdigest(), LAYER_SHA256)
        restored = raw[:start] + raw[stop:]
        self.assertEqual(restored.count(CALL), 1)
        restored = restored.replace(CALL, "", 1).encode()
        restored = inverse_main_phase_binding(restored)
        self.assertEqual(pin(restored), ORIGINAL_SOURCES["hia/memory_projection_digest_composition.py"])
        path = "hia/tests/test_memory_projection_digest_composition.py"
        raw = (ROOT / path).read_text()
        raw = inverse_gaussian_composition_control(raw)
        self.assertEqual(raw.count(SETUP), 1)
        self.assertEqual(pin(raw.replace(SETUP, "", 1).encode()), ORIGINAL_SOURCES[path])
        path = "hia/tests/test_memory_projection_digest_source.py"
        raw = (ROOT / path).read_text()
        raw = inverse_phase_owner_input_lines(raw, path)
        for line in ADDED_INPUT_LINES:
            self.assertEqual(raw.count(line), 1)
            raw = raw.replace(line, "", 1)
        self.assertEqual(pin(raw.encode()), ORIGINAL_SOURCES[path])

    def test_current_input_declarations_are_explicit_and_complete(self):
        contract = json.loads((ROOT / "hia/memory_projection_digest.buffer_contract.json").read_bytes())
        rows = contract["qualification_inputs"]
        names = [row["path"] for row in rows]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(names.count("hia/neuron_phase_belief.hepta"), 1)
        self.assertEqual(names.count("hia/tests/test_neuron_phase_belief_registration.py"), 1)
        for name in ("hia/neuron_phase_belief.hepta", "hia/tests/test_neuron_phase_belief_registration.py"):
            row, = [item for item in rows if item["path"] == name]
            API.exact(row, API.project_reviewed_cfg_source(name, (ROOT / name).read_bytes()))

    def test_retained_source_registration_transfers_no_production_qualification(self):
        role = self.roles["modules"][-1]
        self.assertEqual(role, API.PHASE_ROLE)
        self.assertEqual(role["role"], "retained_oracle_only")
        self.assertEqual(role["production_link_sites"], [])
        self.assertEqual(role["consumer_packages"], [])
        self.assertNotIn("raw_abi_gate", role)
        self.assertIs(role["historical_qualification_transferred"], False)
        self.assertIs(role["performance_qualified"], False)
        self.assertIs(role["production_owner_linked"], False)
        self.assertIs(role["static_native_qualification_required"], True)


    def test_native_admission_changes_have_complete_original_inverses(self):
        path = ROOT / "hia/tests/test_network_host_abi.py"
        raw = path.read_text()
        raw = inverse_gaussian_native_reader(raw)
        self.assertEqual(raw.count(NATIVE_PROFILE_BLOCK), 1)
        self.assertEqual(raw.count(NATIVE_PROFILE_NEW), 1)
        restored = raw.replace(NATIVE_PROFILE_BLOCK, "", 1).replace(
            NATIVE_PROFILE_NEW, NATIVE_PROFILE_OLD, 1).encode()
        self.assertEqual(pin(restored), (
            30729, "f329c092770692a47595dcf4cc9d961d7a04d89884d661f1e6aad33bf0888c8c"))
        path = ROOT / "hia/tests/test_memory_projection_digest_abi.py"
        raw = path.read_text()
        raw = inverse_phase_owner_input_lines(raw, path.relative_to(ROOT).as_posix())
        for line in ADDED_INPUT_LINES:
            self.assertEqual(raw.count(line), 1)
            raw = raw.replace(line, "", 1)
        self.assertEqual(pin(raw.encode()), (
            14171, "053cff2b5357a7551cda7f41b862bc0b396649b76648c36d6b27a11d37058a4b"))
        inventories = []
        for name in ("test_memory_projection_digest_source.py",
                     "test_memory_projection_digest_abi.py"):
            tree = ast.parse((ROOT / "hia/tests" / name).read_bytes())
            rows = [node.value for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "CURRENT_INPUTS"
                            for target in node.targets)]
            self.assertEqual(len(rows), 1)
            inventories.append(ast.literal_eval(rows[0]))
        self.assertEqual(inventories[0], inventories[1])
        actual = json.loads((ROOT / "hia/memory_projection_digest.buffer_contract.json").read_bytes())
        self.assertEqual(set(inventories[0]),
                         {item["path"] for item in actual["qualification_inputs"]})
        self.assertEqual(len(inventories[0]), len(actual["qualification_inputs"]))

    def test_actual_native_reader_rejects_unregistered_profiles_before_artifacts(self):
        # These intentionally incomplete fixtures can only prove early rejection.
        # The original ABI gate separately admits all real artifacts and executes them.
        saved_path = sys.path[:]
        try:
            sys.path.insert(0, str(ROOT / "hia/tests"))
            spec = importlib.util.spec_from_file_location(
                "phase_native_admission_rejections", ROOT / "hia/tests/test_network_host_abi.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            sys.path[:] = saved_path
        variants = []
        for key in ("neuron_phase_belief", "token_budget", "prefix_admission"):
            lock = copy.deepcopy(self.lock)
            del lock["entry_profiles"][key]
            variants.append(("missing-" + key, lock))
            for value in (None, False, 0, "unknown-profile", "u64-pair-to-u32-v1"):
                lock = copy.deepcopy(self.lock)
                lock["entry_profiles"][key] = value
                variants.append(("invalid-" + key + "-" + repr(value), lock))
        lock = copy.deepcopy(self.lock)
        lock["entry_profiles"]["unregistered_module"] = "borrowed-buffers-u32-v1"
        variants.append(("additional-profile", lock))
        lock = copy.deepcopy(self.lock)
        lock["modules"].remove("neuron_phase_belief")
        variants.append(("phase-profile-without-module", lock))
        with tempfile.TemporaryDirectory(prefix="phase-profile-rejection-") as directory:
            root = Path(directory)
            source_root, library_root = root / "hia", root / "library"
            source_root.mkdir()
            library_root.mkdir()
            source = source_root / "network_host.hepta"
            source.write_bytes(b"intentional negative fixture; never executed\n")
            library = library_root / "network_host.so"
            library.write_bytes(b"intentional non-ELF; never loaded\n")
            for name, lock in variants:
                with self.subTest(case=name):
                    _revision, compiler_sha = module.compiler_identity(lock)
                    build = {
                        "schema": "codex.hia.native-build.v1", "status": "built",
                        "build_mode": "native-selfhost", "compiler_fixed_point": True,
                        "compiler_sha256": compiler_sha, "toolchain": lock,
                        "modules": {item: {} for item in lock["modules"]},
                    }
                    (source_root / "toolchain.json").write_bytes(API.encoded(lock))
                    (library_root / "build.json").write_bytes(API.encoded(build))
                    before = {p.relative_to(root).as_posix(): p.read_bytes()
                              for p in root.rglob("*") if p.is_file()}
                    report = {"inputs": {}}
                    with self.assertRaisesRegex(
                            RuntimeError, "^current-locked lock/compiler/module contract is invalid$"):
                        module.native_inputs(library, source, "current-locked", report)
                    self.assertEqual(set(report["inputs"]), {
                        str(library_root / "build.json"), str(source),
                        str(ROOT / "hia/tests/test_network_host_abi.py")})
                    self.assertEqual(before, {p.relative_to(root).as_posix(): p.read_bytes()
                                              for p in root.rglob("*") if p.is_file()})


    # BEGIN EXACT MAIN PHASE PRODUCTION CONTROLS
    def test_main_phase_manifest_preserves_complete_previous_document(self):
        raw = (ROOT / API.MANIFEST).read_bytes()
        restored = inverse_main_phase_manifest(raw)
        self.assertEqual(pin(restored), MAIN_PHASE_OLD_MANIFEST)
        self.assertEqual(len(MAIN_PHASE_LAYER), 3)
        self.assertEqual({item["path"] for item in MAIN_PHASE_LAYER}, {
            "codex-rs/utils/hia-native/Cargo.toml",
            "codex-rs/utils/hia-native/build.rs",
            "codex-rs/utils/hia-native/src/lib.rs",
        })
        for item in MAIN_PHASE_LAYER:
            current = API.project_gaussian_source(
                item["path"], (ROOT / item["path"]).read_bytes())
            current = API.project_mainff52_build(item["path"], current)
            API.exact(item["current_identity"], current)
            previous = current
            for operation in item["operations"]:
                self.assertEqual(previous.count(operation["current_text"].encode()), 1)
                previous = previous.replace(operation["current_text"].encode(),
                                            operation["predecessor_text"].encode(), 1)
            API.exact(item["previous_identity"], previous)

    def test_main_phase_manifest_and_binding_reject_any_unreviewed_change(self):
        raw = (ROOT / API.MANIFEST).read_bytes()
        variants = [bytearray(raw), raw + b"\n", raw[:-1]]
        for item in MAIN_PHASE_LAYER:
            for field in ("bytes", "sha256", "git_blob"):
                value = json.loads(raw)
                row, = [row for row in value["production_sources"]
                        if row["path"] == item["path"]]
                row["current_identity"][field] = 0
                variants.append(API.encoded(value))
            for mutation in ("missing", "duplicated", "reordered", "boolean-count"):
                value = json.loads(raw)
                row, = [row for row in value["production_sources"]
                        if row["path"] == item["path"]]
                if mutation == "missing":
                    row["operations"].pop(0)
                elif mutation == "duplicated":
                    row["operations"].insert(0, copy.deepcopy(row["operations"][0]))
                elif mutation == "reordered":
                    row["operations"] = row["operations"][::-1]
                else:
                    row["operations"][0]["occurrences"] = True
                variants.append(API.encoded(value))
        value = json.loads(raw)
        value["unexpected"] = False
        variants.append(API.encoded(value))
        value = json.loads(raw)
        value["original_189_qualification_transferred"] = True
        variants.append(API.encoded(value))
        for changed in variants:
            with self.subTest(kind=type(changed).__name__, size=len(changed)):
                with self.assertRaises(AssertionError):
                    inverse_main_phase_manifest(changed)
                if type(changed) is bytes:
                    with self.assertRaises(AssertionError):
                        API.Composition(ROOT, manifest_bytes=changed)

    def test_all_original_fourteen_phase_controls_have_complete_inverse(self):
        raw = Path(__file__).read_text()
        raw = inverse_phase_owner_test(raw)
        begin = "\n# BEGIN EXACT MAIN PHASE PRODUCTION LAYER\n"
        end = "# END EXACT MAIN PHASE PRODUCTION LAYER\n\n"
        self.assertEqual(raw.count(begin), 1)
        self.assertEqual(raw.count(end), 1)
        start, stop = raw.index(begin), raw.index(end) + len(end)
        raw = raw[:start] + raw[stop:]
        begin = "\n    # BEGIN EXACT MAIN PHASE PRODUCTION CONTROLS\n"
        end = "    # END EXACT MAIN PHASE PRODUCTION CONTROLS\n\n"
        self.assertEqual(raw.count(begin), 1)
        self.assertEqual(raw.count(end), 1)
        start, stop = raw.index(begin), raw.index(end) + len(end)
        raw = raw[:start] + raw[stop:]
        call = "        restored = inverse_main_phase_binding(restored)\n"
        self.assertEqual(raw.count(call), 1)
        raw = raw.replace(call, "", 1)
        self.assertEqual(pin(raw.encode()), (18226, 'd7fbf06f3f677bd0c8cef8ea3dd7b8839412a7c6bd4746ce0b0480073e2e9206'))
    # END EXACT MAIN PHASE PRODUCTION CONTROLS


    # BEGIN EXACT PHASE OWNER CONTROLS
    def test_phase_owner_current_role_has_complete_retained_role_inverse(self):
        roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())
        lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        _, roles = API.project_gaussian_registration(ROOT, lock, roles)
        self.assertEqual(roles["modules"][-1], API.PHASE_CONSUMER_ROLE)
        before = copy.deepcopy(roles)
        projected = API.project_phase_consumer_role(ROOT, roles["modules"][-1])
        self.assertEqual(projected, API.PHASE_ROLE)
        self.assertEqual(roles, before)
        roles["modules"][-1] = projected
        self.assertEqual(pin(API.encoded(roles)), PHASE_OWNER_PREVIOUS_ROLES)
        self.assertEqual(API.project_phase_consumer_role(ROOT, API.PHASE_ROLE),
                         API.PHASE_ROLE)

    def test_phase_owner_all_route_metadata_and_authority_types_are_bound(self):
        role = copy.deepcopy(API.PHASE_CONSUMER_ROLE)
        variants = []
        for field in role:
            value = copy.deepcopy(role)
            del value[field]
            variants.append(value)
        for field in ("production_protocol_superseded", "historical_qualification_transferred",
                      "performance_qualified", "whole_product_qualified",
                      "production_owner_linked", "static_native_qualification_required",
                      "owner_qualification_required"):
            for changed in (None, 0, 0.0, 1, 1.0, "true", not role[field]):
                value = copy.deepcopy(role); value[field] = changed; variants.append(value)
        for field, changed in (
                ("production_link_sites", []), ("consumer_packages", []),
                ("production_source_revision", "0" * 40),
                ("raw_abi_gate", "test_unregistered_abi.py"), ("unexpected", False)):
            value = copy.deepcopy(role); value[field] = changed; variants.append(value)
        for value in variants:
            with self.subTest(value=value):
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    API.project_phase_consumer_role(ROOT, value)

    def test_phase_owner_complete_reviewed_source_bytes_are_required(self):
        self.assertEqual(len(API.PHASE_CONSUMER_SOURCE_FILES), 21)
        self.assertEqual(len({x["path"] for x in API.PHASE_CONSUMER_SOURCE_FILES}), 21)
        with tempfile.TemporaryDirectory(prefix="phase-owner-source-rejection-") as directory:
            root = Path(directory)
            originals = {}
            for item in API.PHASE_CONSUMER_SOURCE_FILES:
                data = (ROOT / item["path"]).read_bytes()
                target = root / item["path"]; target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data); originals[item["path"]] = data
            self.assertEqual(API.project_phase_consumer_role(root, API.PHASE_CONSUMER_ROLE),
                             API.PHASE_ROLE)
            for item in API.PHASE_CONSUMER_SOURCE_FILES:
                target = root / item["path"]; original = originals[item["path"]]
                for changed in (original + b"\n", original[:-1],
                                bytes([original[0] ^ 1]) + original[1:]):
                    with self.subTest(path=item["path"], size=len(changed)):
                        target.write_bytes(changed)
                        with self.assertRaises(AssertionError):
                            API.project_phase_consumer_role(root, API.PHASE_CONSUMER_ROLE)
                target.write_bytes(original)

    def test_phase_owner_complete_input_domain_and_original_contract_inverse(self):
        raw = (ROOT / "hia/memory_projection_digest.buffer_contract.json").read_bytes()
        value = json.loads(raw); rows = value["qualification_inputs"]
        names = [item["path"] for item in rows]
        self.assertEqual(len(names), len(set(names)))
        added = {json.loads(line.strip().removesuffix(",")) for line in PHASE_OWNER_ADDED_INPUT_LINES}
        self.assertEqual(len(added), 14)
        self.assertTrue({item["path"] for item in API.PHASE_CONSUMER_SOURCE_FILES} <= set(names))
        for item in rows:
            API.exact(item, API.project_reviewed_cfg_source(
                item["path"], (ROOT / item["path"]).read_bytes()))
        remaining = [item for item in rows if item["path"] not in added]
        self.assertEqual([item["path"] for item in remaining],
                         [item["path"] for item in PHASE_OWNER_PREVIOUS_CURRENT_ROWS])
        for current, previous in zip(remaining, PHASE_OWNER_PREVIOUS_CURRENT_ROWS):
            self.assertEqual(set(current), set(previous))
            for field in ("bytes", "sha256", "git_blob"):
                current[field] = previous[field]
        value["qualification_inputs"] = remaining
        self.assertEqual(pin(API.encoded(value)), PHASE_OWNER_PREVIOUS_CONTRACT)
        for relative, expected in (
                ("hia/tests/test_memory_projection_digest_source.py",
                 (17732, "b54a0a5b1f16369113d315440773c5ce2bc6133dcaf9d5cc5b63f5c8520450f7")),
                ("hia/tests/test_memory_projection_digest_abi.py",
                 (14262, "8ac2ba5416cd5a71964e829747fe572e94f6ffe065f26b2d4a55d686a6649754"))):
            self.assertEqual(pin(inverse_phase_owner_input_lines(
                (ROOT / relative).read_text(), relative).encode()), expected)

    def test_phase_owner_original_seventeen_controls_and_helper_have_full_inverses(self):
        self.assertEqual(pin(inverse_phase_owner_test(Path(__file__).read_text()).encode()),
                         (26542, "d829bb387c0a4716f55e941f766e8fdcb78978156c72fbe0fb719a05d203a391"))
        self.assertEqual(pin(inverse_phase_owner_helper(SOURCE.read_text()).encode()),
                         PHASE_OWNER_ORIGINAL_HELPER)

    def test_phase_owner_cargo_route_is_explicit_opt_in_and_optional(self):
        import tomllib
        neuron = tomllib.loads((ROOT / "codex-rs/hepta-neuron/Cargo.toml").read_text())
        bridge = tomllib.loads((ROOT / "codex-rs/utils/hia-native/Cargo.toml").read_text())
        self.assertEqual(neuron["features"]["default"], [])
        self.assertIs(neuron["dependencies"]["codex-utils-hia-native"]["optional"], True)
        self.assertIn("dep:codex-utils-hia-native", neuron["features"]["hia-native"])
        self.assertIn("codex-utils-hia-native/neuron-phase-belief", neuron["features"]["hia-native"])
        self.assertEqual(bridge["features"]["neuron-phase-belief"], ["hia-native"])
        self.assertEqual(API.PHASE_CONSUMER_ROLE["production_link_sites"],
                         ["codex-rs/utils/hia-native/build.rs"])
        self.assertEqual(API.PHASE_CONSUMER_ROLE["consumer_packages"],
                         [{"package": "codex-hepta-neuron", "path": "codex-rs/hepta-neuron",
                           "link_feature": "neuron-phase-belief"}])
    # END EXACT PHASE OWNER CONTROLS

    # BEGIN EXACT MAIN3D7 TEST METHODS
    def test_main3d7_four_complete_sources_have_exact_previous_images(self):
        layer = API.validated_main3d7_source_layer(API.MAIN3D7_SOURCE_LAYER)
        self.assertEqual(layer["previous_source"], "400e3f64bdad23a41aa46977b2e5ee27d9747602")
        self.assertEqual(layer["incoming_source"], "3d7ef8c15f402afd165e5e231f5fb716ffed4c89")
        self.assertEqual([row["path"] for row in layer["sources"]], [
            "codex-rs/hepta-neuron/Cargo.toml",
            "codex-rs/hepta-memory/src/cognitive_store.rs",
            "codex-rs/hepta-memory/src/lib.rs",
            "codex-rs/hepta-memory/src/cognitive_store_tests.rs",
        ])
        self.assertEqual(sum(len(row["operations"]) for row in layer["sources"]), 9)
        for row in layer["sources"]:
            current = API.project_gaussian_source(
                row["path"], (ROOT / row["path"]).read_bytes())
            API.exact(row["current_identity"], current)
            restored = API.project_main3d7_source(row["path"], current)
            API.exact(row["previous_identity"], restored)
            self.assertNotEqual(current, restored)
            for operation in reversed(row["operations"]):
                # Insertion inverses carry empty previous text, so the exact
                # current/previous complete hashes, not an empty-string replace,
                # establish those images.
                self.assertEqual(operation["occurrences"], 1)
            self.assertEqual(API.project_main3d7_source(row["path"], current), restored)
        frozen = layer["sources"][-1]
        self.assertIn(b'"1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17"',
                      (ROOT / frozen["path"]).read_bytes())
        self.assertIn(b'"1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16"',
                      API.project_main3d7_source(frozen["path"], (ROOT / frozen["path"]).read_bytes()))

    def test_main3d7_rejects_changed_bytes_before_any_previous_identity(self):
        for row in API.MAIN3D7_SOURCE_LAYER["sources"]:
            current = API.project_gaussian_source(
                row["path"], (ROOT / row["path"]).read_bytes())
            for changed in (current + b"\n", current[:-1],
                            bytes([current[0] ^ 1]) + current[1:],
                            bytearray(current), current.decode()):
                with self.subTest(path=row["path"], kind=type(changed).__name__):
                    with self.assertRaises((AssertionError, TypeError, ValueError)):
                        API.project_main3d7_source(row["path"], changed)
            previous = API.project_main3d7_source(row["path"], current)
            with self.assertRaises(AssertionError):
                API.project_main3d7_source(row["path"], previous)
        untouched = b"unregistered exact bytes"
        self.assertIs(API.project_main3d7_source("unregistered-path", untouched), untouched)
        with self.assertRaises(AssertionError):
            API.project_main3d7_source(Path("unregistered-path"), untouched)

    def test_main3d7_metadata_is_exact_and_transfers_no_qualification(self):
        original = copy.deepcopy(API.MAIN3D7_SOURCE_LAYER)
        variants = []
        for field in original:
            value = copy.deepcopy(original); del value[field]; variants.append(value)
        for field in ("historical_qualification_transferred",
                      "native_qualification_transferred",
                      "performance_qualification_transferred"):
            self.assertIs(original[field], False)
            for changed in (True, 0, 0.0, None):
                value = copy.deepcopy(original); value[field] = changed; variants.append(value)
        for field in ("bytes", "sha256", "git_blob"):
            value = copy.deepcopy(original)
            value["sources"][0]["current_identity"][field] = 0
            variants.append(value)
        for mode in ("missing", "duplicate", "reordered", "bool-count", "wrong-path", "extra"):
            value = copy.deepcopy(original)
            if mode == "missing": value["sources"].pop()
            elif mode == "duplicate": value["sources"].append(copy.deepcopy(value["sources"][0]))
            elif mode == "reordered": value["sources"].reverse()
            elif mode == "bool-count": value["sources"][0]["operations"][0]["occurrences"] = True
            elif mode == "wrong-path": value["sources"][0]["path"] += ".unknown"
            else: value["extra"] = False
            variants.append(value)
        for value in variants:
            with self.subTest(value=value):
                with self.assertRaises((AssertionError, TypeError, ValueError)):
                    API.validated_main3d7_source_layer(value)
        self.assertEqual(API.MAIN3D7_SOURCE_LAYER, original)

    def test_main3d7_all_original_source_controls_have_complete_inverses(self):
        self.assertEqual(pin(inverse_main3d7_helper(SOURCE.read_text()).encode()),
                         MAIN3D7_HELPER_BEFORE)
        self.assertEqual(pin(inverse_main3d7_digest_control(
            (ROOT / "hia/tests/test_memory_projection_digest_source.py").read_text()).encode()),
            MAIN3D7_DIGEST_BEFORE)
        self.assertEqual(pin(inverse_main3d7_registration_test(
            Path(__file__).read_text()).encode()), MAIN3D7_REGISTRATION_BEFORE)
        for current, inverse in (
                (SOURCE.read_text(), inverse_main3d7_helper),
                ((ROOT / "hia/tests/test_memory_projection_digest_source.py").read_text(),
                 inverse_main3d7_digest_control),
                (Path(__file__).read_text(), inverse_main3d7_registration_test)):
            for changed in (current + "\n", current[:-1], current.replace("import hashlib", "import hashlib\n# unreviewed", 1)):
                with self.assertRaises(AssertionError):
                    inverse(changed)

    def test_main3d7_retained_189_preimages_still_use_the_original_exact_admission(self):
        lock, roles, _ = self.composition.project_registrations(self.lock, self.roles)
        with tempfile.TemporaryDirectory(prefix="main3d7-original189-") as directory:
            root = Path(directory)
            (root / "hia").mkdir()
            (root / "hia/toolchain.json").write_bytes(API.encoded(lock))
            (root / "hia/joint_module_roles.json").write_bytes(API.encoded(roles))
            (root / API.MANIFEST).write_bytes((ROOT / API.MANIFEST).read_bytes())
            (root / "hia/memory_projection_digest.hepta").write_bytes(
                (ROOT / "hia/memory_projection_digest.hepta").read_bytes())
            retained = API.Composition(root)
            self.assertIs(retained.composed, False)
            for path in self.composition.production:
                current = (ROOT / path).read_bytes()
                previous = self.composition.project_production(path, current)
                self.assertEqual(retained.project_production(path, previous), previous)
                with self.assertRaises(AssertionError):
                    retained.project_production(path, previous + b"\n")
            for row in API.MAIN3D7_SOURCE_LAYER["sources"]:
                current = API.project_gaussian_source(
                row["path"], (ROOT / row["path"]).read_bytes())
                previous = API.project_main3d7_source(row["path"], current)
                self.assertIs(retained.project_current_main_source(row["path"], previous), previous)

    # END EXACT MAIN3D7 TEST METHODS


    # BEGIN EXACT MAINFF52 BUILD TEST METHODS
    def test_mainff52_complete_build_and_original_controls_have_exact_inverses(self):
        layer = API.validated_mainff52_build_layer(API.MAINFF52_BUILD_LAYER)
        self.assertEqual(layer["previous_source"], "825dfc915cebc46cb3ea0f133d5946f8278481ff")
        self.assertEqual(layer["incoming_source"], "ff52f085d221f648186fbedeae70999da33e1626")
        row, = layer["sources"]
        self.assertEqual(row["path"], "codex-rs/utils/hia-native/build.rs")
        self.assertEqual(len(row["operations"]), 3)
        current = API.project_gaussian_source(
            row["path"], (ROOT / row["path"]).read_bytes())
        API.exact(row["current_identity"], current)
        previous = API.project_mainff52_build(row["path"], current)
        API.exact(row["previous_identity"], previous)
        self.assertEqual(API.project_main3d7_source(row["path"], current), previous)
        replay = previous.decode()
        for operation in reversed(row["operations"]):
            self.assertEqual(replay.count(operation["previous_text"]), 1)
            replay = replay.replace(operation["previous_text"], operation["current_text"], 1)
        self.assertEqual(replay.encode(), current)
        self.assertEqual(pin(inverse_mainff52_helper(SOURCE.read_text()).encode()),
                         MAINFF52_HELPER_BEFORE)
        self.assertEqual(pin(inverse_mainff52_registration_test(
            Path(__file__).read_text()).encode()), MAINFF52_REGISTRATION_BEFORE)
        for text, inverse in (
                (SOURCE.read_text(), inverse_mainff52_helper),
                (Path(__file__).read_text(), inverse_mainff52_registration_test)):
            for changed in (text + "\n", text[:-1],
                            text.replace("import hashlib", "import hashlib\n# unreviewed", 1)):
                with self.assertRaises(AssertionError):
                    inverse(changed)

    def test_mainff52_rejects_changed_build_and_typed_metadata(self):
        original = copy.deepcopy(API.MAINFF52_BUILD_LAYER)
        row, = original["sources"]
        current = API.project_gaussian_source(
            row["path"], (ROOT / row["path"]).read_bytes())
        for changed in (current + b"\n", current[:-1],
                        bytes([current[0] ^ 1]) + current[1:],
                        bytearray(current), current.decode(),
                        API.project_mainff52_build(row["path"], current)):
            with self.subTest(kind=type(changed).__name__):
                with self.assertRaises((AssertionError, TypeError, ValueError)):
                    API.project_mainff52_build(row["path"], changed)
        variants = []
        for field in original:
            value = copy.deepcopy(original); del value[field]; variants.append(value)
        for field in ("historical_qualification_transferred",
                      "native_qualification_transferred",
                      "performance_qualification_transferred"):
            self.assertIs(original[field], False)
            for changed in (True, 0, 0.0, None):
                value = copy.deepcopy(original); value[field] = changed; variants.append(value)
        for field in ("bytes", "sha256", "git_blob"):
            value = copy.deepcopy(original)
            value["sources"][0]["current_identity"][field] = 0
            variants.append(value)
        for mode in ("missing", "duplicate", "reordered", "bool-count", "wrong-path", "extra"):
            value = copy.deepcopy(original)
            if mode == "missing": value["sources"].clear()
            elif mode == "duplicate": value["sources"].append(copy.deepcopy(value["sources"][0]))
            elif mode == "reordered": value["sources"][0]["operations"].reverse()
            elif mode == "bool-count": value["sources"][0]["operations"][0]["occurrences"] = True
            elif mode == "wrong-path": value["sources"][0]["path"] += ".unknown"
            else: value["extra"] = False
            variants.append(value)
        for value in variants:
            with self.assertRaises((AssertionError, TypeError, ValueError)):
                API.validated_mainff52_build_layer(value)
        untouched = b"unregistered exact bytes"
        self.assertIs(API.project_mainff52_build("unregistered-path", untouched), untouched)
        with self.assertRaises(AssertionError):
            API.project_mainff52_build(Path("unregistered-path"), untouched)
        self.assertEqual(API.MAINFF52_BUILD_LAYER, original)

    # END EXACT MAINFF52 BUILD TEST METHODS



if __name__ == "__main__":
    unittest.main()
