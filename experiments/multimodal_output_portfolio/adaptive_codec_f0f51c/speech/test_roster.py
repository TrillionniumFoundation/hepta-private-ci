import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from media import roster


class RosterTests(unittest.TestCase):
    def test_duplicates_cannot_cross_groups(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for actor in (1, 2):
                directory = root / f"actor{actor:02d}"
                directory.mkdir()
                with zipfile.ZipFile(root / f"index{actor:02d}.bin", "w") as z:
                    for j in range(60):
                        z.writestr(
                            f"Actor_{actor:02d}/01-01-01-01-02-{j:02d}-{actor:02d}.mp4",
                            b"x",
                        )
                    crc = z.infolist()[0].CRC
                np.savez(
                    directory / "part00.npz",
                    crc=np.full(4, crc),
                    sha=np.full(4, "same"),
                    script=np.ones(4, dtype=np.uint8),
                )
            self.assertEqual(
                roster(root, [1], partial=True),
                {"entries": 4, "unique": 1, "within_speaker_repeats": 3},
            )
            with self.assertRaises(ValueError):
                roster(root, [1, 2], partial=True)


if __name__ == "__main__":
    unittest.main()
