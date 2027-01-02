"""Real owned-reader boundary tests; these ELF fixtures are never executed."""

import ast
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
import owned_allocator_backend as owned


def source_functions(path, names, globals_):
    tree = ast.parse(path.read_text())
    nodes = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name in names
        or isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id in names
            for target in node.targets
        )
    ]
    found = set()
    for node in nodes:
        if isinstance(node, ast.FunctionDef):
            found.add(node.name)
        else:
            found.update(
                target.id for target in node.targets if isinstance(target, ast.Name)
            )
    if found != names:
        raise AssertionError("exact original reader function set differs")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), globals_)
    return globals_


class GaussianForecastReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = source_functions(
            HIA / "tests/test_network_host_abi.py",
            {
                "gaussian_owned_inputs",
                "gaussian_owned_link",
                "GAUSSIAN_OWNED_MODULES",
                "GAUSSIAN_ALLOCATION_DOMAINS",
            },
            {"json": json},
        )
        cls.fixture = source_functions(
            HIA / "tests/test_gaussian_pairwise_registration.py",
            {"named_object"},
            {"struct": struct, "MODULE": owned.MODULE},
        )

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="gaussian-owned-reader-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.lock = json.loads((HIA / "toolchain.json").read_bytes())
        self.build = {
            "schema": "codex.hia.native-build.v1",
            "build_mode": "native-selfhost",
            "gaussian_pairwise_allocator_profile": owned.PROFILE,
        }
        self.pairs = (
            ("owned_allocator_backend.py", "owned_build_helper_sha256"),
            ("cargo_owned_build.rs", "owned_cargo_helper_sha256"),
            ("cargo_owned_object.rs", "owned_object_helper_sha256"),
        )
        for name, key in self.pairs:
            self.build[key] = hashlib.sha256((HIA / name).read_bytes()).hexdigest()

    def bind(self, path, expected):
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)

    def record(self, name):
        self.fixture["MODULE"] = name
        raw, _ = self.fixture["named_object"]()
        inventory = owned.inspect_named_object(raw, "codex_hia_" + name)
        fields = dict.fromkeys(
            (
                "module",
                "target",
                "mode",
                "revision",
                "symbol",
                "object",
                "archive",
                "archive_member",
                "source_sha256",
                "toolchain_lock_sha256",
                "build_driver_sha256",
                "cargo_helper_sha256",
                "object_sha256",
                "text_sha256",
                "archive_sha256",
                "compiler_sha256",
                "build_report_sha256",
            ),
            "fixed",
        )
        fields.update(module=name, symbol="codex_hia_" + name)
        row = {
            "allocator_profile": owned.PROFILE,
            "allocation_domain": copy.deepcopy(
                self.reader["GAUSSIAN_ALLOCATION_DOMAINS"][name]
            ),
            "codex_link_abi": {
                "object": name + ".namespaced.o",
                "object_sha256": inventory["object_sha256"],
                "text_sha256": inventory["text_sha256"],
            },
            "named_owned_inventory": inventory,
            "object_inventory": {
                "external_relocations": inventory["relocations"],
                "text_sha256": inventory["text_sha256"],
            },
        }
        (self.root / row["codex_link_abi"]["object"]).write_bytes(raw)
        return row, fields

    def admit(self, name, row, fields):
        return self.reader["gaussian_owned_link"](
            owned,
            self.root,
            name,
            row,
            self.build,
            fields,
            self.bind,
        )

    def test_both_actual_routes_bind_all_three_original_helpers(self):
        seen = []

        def bind(path, expected):
            self.bind(path, expected)
            seen.append(path.name)

        api = self.reader["gaussian_owned_inputs"](
            HIA / "network_host.hepta", self.lock, self.build, bind
        )
        self.assertEqual(api.MODULES, owned.MODULES)
        self.assertEqual(seen, [name for name, _ in self.pairs])
        for _, key in self.pairs:
            changed = {**self.build, key: "0" * 64}
            with self.subTest(key=key), self.assertRaises(AssertionError):
                self.reader["gaussian_owned_inputs"](
                    HIA / "network_host.hepta", self.lock, changed, self.bind
                )
        for key, value in (
            ("schema", "codex.hia.native-build.v2"),
            ("build_mode", "seed-only"),
            ("gaussian_pairwise_allocator_profile", "unknown"),
        ):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                self.reader["gaussian_owned_inputs"](
                    HIA / "network_host.hepta",
                    self.lock,
                    {**self.build, key: value},
                    self.bind,
                )

    def test_each_single_route_remains_explicit_and_orphan_profile_rejects(self):
        for remaining in owned.MODULES:
            lock = copy.deepcopy(self.lock)
            for name in owned.MODULES:
                if name != remaining:
                    lock["modules"].remove(name)
                    del lock["entry_profiles"][name]
            api = self.reader["gaussian_owned_inputs"](
                HIA / "network_host.hepta", lock, self.build, self.bind
            )
            self.assertEqual(api.admitted_profile(lock, seed_only=False), owned.PROFILE)
        lock = copy.deepcopy(self.lock)
        for name in owned.MODULES:
            lock["modules"].remove(name)
            del lock["entry_profiles"][name]
        with self.assertRaises(RuntimeError):
            self.reader["gaussian_owned_inputs"](
                HIA / "network_host.hepta", lock, self.build, self.bind
            )
        del lock["gaussian_pairwise_allocator_profile"]
        with self.assertRaises(RuntimeError):
            self.reader["gaussian_owned_inputs"](
                HIA / "network_host.hepta", lock, self.build, self.bind
            )
        self.assertIsNone(
            self.reader["gaussian_owned_inputs"](
                HIA / "network_host.hepta", lock, {}, self.bind
            )
        )

    def test_complete_receipts_keep_distinct_names_fields_and_domains(self):
        self.assertEqual(
            self.reader["GAUSSIAN_ALLOCATION_DOMAINS"][owned.MODULE],
            {
                "maximum_live_payload_bytes": 62984,
                "maximum_seed_allocations": 3,
                "maximum_step_allocations": 4,
                "scope": "source bound; allocator bookkeeping and call time measured separately",
            },
        )
        self.assertEqual(
            self.reader["GAUSSIAN_ALLOCATION_DOMAINS"][owned.MODULES[1]],
            {
                "maximum_live_payload_bytes": 36720,
                "maximum_forecast_allocations": 3,
                "scope": "source bound; allocator bookkeeping and call time measured separately",
            },
        )
        for name in owned.MODULES:
            row, fields = self.record(name)
            text, path = self.admit(name, row, fields)
            self.assertEqual(path.name, name + ".owned.link")
            self.assertEqual(text.splitlines()[0], "codex.hia.owned-static-link.v1")
            self.assertEqual(
                [line.split("=", 1)[0] for line in text.splitlines()[1:]],
                list(fields) + list(owned.PROFILE_FIELDS),
            )
            self.assertIn("module=" + name + "\n", text)
            self.assertIn("symbol=codex_hia_" + name + "\n", text)

    def test_each_domain_rejects_missing_extra_untyped_or_crossed_values(self):
        for name in owned.MODULES:
            row, fields = self.record(name)
            domain = row["allocation_domain"]
            variants = []
            for key, expected in domain.items():
                changed = copy.deepcopy(domain)
                del changed[key]
                variants.append(changed)
                if type(expected) is int:
                    for value in (
                        True,
                        float(expected),
                        expected - 1,
                        expected + 1,
                        None,
                    ):
                        changed = copy.deepcopy(domain)
                        changed[key] = value
                        variants.append(changed)
            variants.extend(
                [
                    {**domain, "unknown": 0},
                    copy.deepcopy(
                        self.reader["GAUSSIAN_ALLOCATION_DOMAINS"][
                            next(x for x in owned.MODULES if x != name)
                        ]
                    ),
                ]
            )
            for domain in variants:
                changed = {**row, "allocation_domain": domain}
                with (
                    self.subTest(module=name, domain=domain),
                    self.assertRaises(RuntimeError),
                ):
                    self.admit(name, changed, fields)

    def test_crossed_symbols_objects_inventory_and_field_order_refuse(self):
        for name in owned.MODULES:
            row, fields = self.record(name)
            other = next(x for x in owned.MODULES if x != name)
            with self.assertRaises((ValueError, RuntimeError)):
                self.admit(name, row, {**fields, "symbol": "codex_hia_" + other})
            with self.assertRaises(RuntimeError):
                self.admit("unknown", row, fields)
            with self.assertRaises(RuntimeError):
                self.admit(name, row, dict(reversed(list(fields.items()))))
            for key, value in (
                ("named_owned_inventory", {}),
                ("allocator_profile", "unknown"),
            ):
                with self.assertRaises(RuntimeError):
                    self.admit(name, {**row, key: value}, fields)
            path = self.root / row["codex_link_abi"]["object"]
            path.write_bytes(path.read_bytes() + b"\0")
            with self.assertRaises(AssertionError):
                self.admit(name, row, fields)


if __name__ == "__main__":
    unittest.main()
