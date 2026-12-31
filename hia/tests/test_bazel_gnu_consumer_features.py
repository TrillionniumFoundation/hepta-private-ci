"""Keep explicit Bazel cfg flags closed over each owner's Cargo features."""

import ast
from pathlib import Path
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[2]


def literal_value(node, assignments):
    """Read the role table without executing Starlark or loading Bazel rules."""
    if isinstance(node, ast.Name):
        return literal_value(assignments[node.id], assignments)
    if isinstance(node, (ast.List, ast.Tuple)):
        return [literal_value(value, assignments) for value in node.elts]
    if isinstance(node, ast.Dict):
        return {
            literal_value(key, assignments): literal_value(value, assignments)
            for key, value in zip(node.keys, node.values)
        }
    return ast.literal_eval(node)


class GnuConsumerFeatureTests(unittest.TestCase):
    def test_every_role_includes_its_local_cargo_feature_closure(self):
        source = ROOT / "bazel/rules/hia_gnu_consumers.bzl"
        tree = ast.parse(source.read_text(), filename=str(source))
        assignments = {
            node.targets[0].id: node.value
            for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
        }
        roles = literal_value(assignments["_ROLES"], assignments)
        self.assertTrue(roles, "the GNU consumer table must not be empty")
        for role, (package, _, _, selected, _) in roles.items():
            with self.subTest(role=role):
                with (ROOT / package / "Cargo.toml").open("rb") as manifest:
                    definitions = tomllib.load(manifest).get("features", {})
                pending = list(selected)
                if "hia-native" in definitions:
                    pending.append("hia-native")
                required = set()
                while pending:
                    feature = pending.pop()
                    if feature in required:
                        continue
                    self.assertIn(feature, definitions, f"{role}: unknown local Cargo feature {feature!r}")
                    required.add(feature)
                    # These activate dependencies, not cfg flags in this crate.
                    pending.extend(
                        entry for entry in definitions[feature]
                        if not entry.startswith("dep:") and "/" not in entry
                    )
                self.assertEqual(
                    set(selected), required,
                    f"{role}: GNU crate_features omits local Cargo prerequisites: "
                    f"{sorted(required - set(selected))}",
                )


if __name__ == "__main__":
    unittest.main()
