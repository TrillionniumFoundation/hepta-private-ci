import json
import os
from pathlib import Path
import shutil
import socket
import stat
import sys
import tempfile
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validation_paths import create_validation_temporary_directory


@unittest.skipUnless(sys.platform == "linux", "native qualification currently targets Linux")
class ValidationTemporaryDirectoryTests(unittest.TestCase):
    def test_deep_evidence_paths_keep_real_socket_fixtures_short_and_isolated(self):
        with tempfile.TemporaryDirectory(prefix="hia-paths-", dir="/tmp") as root:
            output = Path(root) / ("long-evidence-directory-" * 5)
            output.mkdir()
            records = []
            try:
                for _ in range(2):
                    record = create_validation_temporary_directory(output)
                    records.append(record)
                    directory = Path(record["path"])
                    self.assertFalse(directory.is_relative_to(output))
                    self.assertEqual(directory.stat().st_uid, os.geteuid())
                    self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
                    self.assertEqual(json.loads((directory / "validation-owner.json").read_text()), record)
                    with tempfile.TemporaryDirectory(prefix=".tmp", dir=directory) as child:
                        ancestor = Path(child) / "search-only"
                        ancestor.mkdir()
                        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
                            listener.bind(str(ancestor / "socket"))
                            listener.listen(1)
                            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                                client.connect(str(ancestor / "socket"))
                                peer, _ = listener.accept()
                                with peer:
                                    client.sendall(b"qualified")
                                    self.assertEqual(peer.recv(9), b"qualified")
                self.assertNotEqual(records[0]["path"], records[1]["path"])
            finally:
                for record in records:
                    shutil.rmtree(record["path"])


if __name__ == "__main__":
    unittest.main()
