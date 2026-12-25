"""Import and finite-JSON boundaries for the retained tensor contract."""

import os
from pathlib import Path
import subprocess
import sys
import unittest

from tensor_contract import strict_json


class TensorIntakeTests(unittest.TestCase):
    def test_decimal_overflow_is_rejected_before_tensor_loading(self):
        for raw in (b'{"value":1e9999}', b'{"value":-1e9999}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict_json(raw)
        self.assertEqual(strict_json(b'{"value":1.25}'), {"value": 1.25})

    def test_metadata_only_import_does_not_require_tensor_packages(self):
        code = (
            "import sys; import tensor_contract; "
            "assert 'torch' not in sys.modules; "
            "assert 'safetensors' not in sys.modules; "
            "assert tensor_contract.strict_json(b'{\"value\":3}') == {'value':3}"
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).parent)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run(
            [sys.executable, "-S", "-c", code],
            cwd=Path(__file__).parent,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
