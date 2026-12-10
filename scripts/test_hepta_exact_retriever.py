import hashlib
import json
import unittest
from unittest.mock import patch

from hepta_cells import deterministic
from hepta_cells.component_types import (
    Budget,
    ComponentIdentity,
    Partition,
    StepContext,
)
from hepta_cells.deterministic import ExactRetriever


BUNDLE = hashlib.sha256(b"test retrieval corpus").hexdigest()


class ExactRetrieverTests(unittest.TestCase):
    def context(self, model, keys):
        return StepContext(
            Partition("test", "agent", "memory", "run"),
            "read",
            model.identity,
            {"keys": keys},
            Budget(),
        )

    def test_compatible_identity_and_isolated_json_values(self):
        corpus = {"a": {"items": [1, "Ω"]}, "null": None, "zero": -0.0}
        canonical = json.dumps(corpus, separators=(",", ":"), sort_keys=True)
        expected = ComponentIdentity(
            "exact_retrieval",
            BUNDLE,
            configuration_digest=hashlib.sha256(
                ("exact_retrieval.v1\0" + canonical).encode()
            ).hexdigest(),
        )
        model = ExactRetriever(corpus, BUNDLE)
        self.assertEqual(model.identity.digest, expected.digest)
        keys = list(corpus)

        def read(key, view):
            result = model.step(
                {"key": key}, model.initial_state(), self.context(model, view)
            )
            self.assertEqual(result.work_units, len(view) + 1)
            return result.output

        corpus["a"]["items"].clear()
        hit = read("a", keys)
        self.assertEqual(hit, {"found": True, "value": {"items": [1, "Ω"]}})
        hit["value"]["items"].clear()
        self.assertEqual(read("a", keys)["value"], {"items": [1, "Ω"]})
        self.assertEqual(read("null", keys), {"found": True, "value": None})
        self.assertEqual(read("null", []), {"found": False, "value": None})
        self.assertEqual(read("absent", ["absent"]), {"found": False, "value": None})
        self.assertEqual(str(read("zero", keys)["value"]), "-0.0")

    def test_single_record_view_does_not_redecode_or_rehash_unrelated_records(self):
        # The work receipt for these one-key views is two units at either corpus size.
        corpus = {f"item-{i}": {"data": [i] * 16} for i in range(512)}
        model = ExactRetriever(corpus, BUNDLE)
        raw_loads = json.loads
        raw_configuration = deterministic._configuration
        decoded_bytes, hashed_bytes = [], []

        def measured_load(data, *args, **kwargs):
            decoded_bytes.append(len(data))
            return raw_loads(data, *args, **kwargs)

        def measured_configuration(kind, data):
            hashed_bytes.append(len(data))
            return raw_configuration(kind, data)

        with (
            patch.object(deterministic.json, "loads", measured_load),
            patch.object(deterministic, "_configuration", measured_configuration),
        ):
            for key, view, expected in (
                ("item-1", ["item-1"], True),
                ("absent", ["absent"], False),
                ("item-1", ["item-0"], False),
            ):
                state = model.initial_state()
                result = model.step({"key": key}, state, self.context(model, view))
                self.assertEqual(result.output["found"], expected)
                self.assertEqual(result.work_units, 2)
        self.assertLess(sum(decoded_bytes) + sum(hashed_bytes), 1024)


if __name__ == "__main__":
    unittest.main()
