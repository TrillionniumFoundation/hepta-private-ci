from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .public_child_boundary import check_public_input, run, sources_from
from .test_public_belief import PUBLIC


class PublicChildBoundaryTests(unittest.TestCase):
    def test_changed_manifest_stops_before_creating_attempt_or_launching_child(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            public = root / "public"
            public.mkdir()
            (public / "MANIFEST.json").write_bytes(b"{}\n")
            output = root / "attempt"
            with patch("experiments.stateful_tool_dev1.public_child_boundary.subprocess.Popen", side_effect=AssertionError("no child allowed")):
                with self.assertRaisesRegex(ValueError, "manifest changed"):
                    run(output, public)
            self.assertFalse(output.exists())

    def test_existing_attempt_never_launches_again(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("experiments.stateful_tool_dev1.public_child_boundary.subprocess.Popen", side_effect=AssertionError("no repeat allowed")):
                with self.assertRaises(FileExistsError):
                    run(Path(directory), PUBLIC)

    def test_actual_sources_pass_but_private_digest_or_native_outer_is_rejected(self):
        bodies = sources_from(PUBLIC)
        self.assertEqual(len(bodies), 20)
        for body in bodies:
            check_public_input(body, ["f"*64])
        for raw in (("f"*64).encode(), b'{"reception_payload":"private"}'):
            with self.assertRaises(ValueError):
                check_public_input(raw, ["f"*64])


if __name__ == "__main__":
    unittest.main()
