"""Execute real runner admission through module checks, stop before any IO/fit."""
from pathlib import Path
import unittest
from unittest.mock import patch
import run


class StopBeforeIO(Exception):
    pass


class StartupRegression(unittest.TestCase):
    def test_actual_module_binding_before_science_marker(self):
        root = Path(run.__file__).resolve().parent
        self.assertFalse((root/'SCIENCE_STARTED.json').exists())
        self.assertFalse((root/'first_run').exists())
        with patch.object(run,'verify_frozen',side_effect=StopBeforeIO('intentional stop before source IO and science')) as stop:
            with self.assertRaises(StopBeforeIO):
                run.run(root)
        stop.assert_called_once_with(root)
        self.assertFalse((root/'SCIENCE_STARTED.json').exists())
        self.assertFalse((root/'first_run').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
