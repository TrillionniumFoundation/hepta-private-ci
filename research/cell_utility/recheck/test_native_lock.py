from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase


class NativeLock(TestCase):
    def test_release(self):
        root = Path(__file__).parent
        lock = sha256((root/"native196.lock").read_bytes()).hexdigest()
        for name in ("pen196.json","portfolio196.json"):
            self.assertEqual(lock,json.loads((root/name).read_bytes())["lock"])
