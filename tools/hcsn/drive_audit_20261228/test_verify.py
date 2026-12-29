"""Small in-memory controls. No checkpoint or task data needed."""
from pathlib import Path
from unittest import TestCase, mock
import numpy as np
from scipy.fft import dct

from . import verify as v


class Tests(TestCase):
    def test_exact_minor(self):
        zero = np.zeros((16, 16), "<f4")
        x = np.eye(16, dtype="<f4")
        x[0, 0] = np.nextafter(np.float32(0), np.float32(1))
        self.assertTrue(v.nonsingular_minor(zero, x[::-1]))
        x[15] = x[1]
        self.assertFalse(v.nonsingular_minor(zero, x))

    def test_spectral_locality(self):
        target = np.eye(4, dtype=np.float32)*.2
        a, spectrum, rows, _, radius = v.reconstruct(1024, target)
        freq = a*dct(rows.astype(float), type=2, norm="ortho", workers=1)
        self.assertLess(np.linalg.norm(freq-spectrum), radius*a)
        self.assertLess(np.abs(freq[:, :40]).max(), 1e-7)
        self.assertGreater(np.abs(freq[:, 40:44]).max(), .19)
        # Replacing the phrase offset with the protected block should fail locality.
        self.assertGreater(np.abs(np.roll(freq, -40, axis=1)[:, :40]).max(), .19)

    def test_row_schedule(self):
        x = np.arange(4*9).reshape(4, 9)
        for i, row in enumerate(v.signs(x)):
            np.testing.assert_array_equal(row, (-1)**i*x[(i//2)%4])

    def test_changed_lexicon_rejected(self):
        source = mock.Mock()
        source.read_bytes.return_value = b"SEED=()"
        with self.assertRaisesRegex(ValueError, "lexicon"):
            v.table(source)

    def test_bad_chunk_rejected(self):
        bad = dict(shape=[1024, 1024], numel=1024**2, dtype="<f4",
                   chunks=[dict(file="chunk_00000002.npy", offset=1)])
        with self.assertRaisesRegex(ValueError, "chunk offset"):
            list(v.read_records(Path("."), bad))

    def test_forged_post_receipt(self):
        # Changing a value and its digest together must still fail reconstruction.
        target = np.zeros((4, 733), np.float32)
        target[:, :4] = np.eye(4, dtype=np.float32)*.2
        spec = v.reconstruct(1024, target)
        old = np.zeros((64, 1024), np.float32)
        new = np.zeros((1024, 1024), np.float32)
        new[:64] = v.signs(spec[2])
        new[:16, :16] += np.eye(16, dtype=np.float32)
        name = "blocks.0.drive.weight"
        original = dict(shape=[1024, 1024], name=name, payload_sha256="pre")
        receipt = dict(name="drive_00.npy", block=name, pre="pre", post=v.sha(new))
        with mock.patch.object(v, "read_records", return_value=[old]), mock.patch.object(v.np, "load", return_value=new):
            with self.assertRaisesRegex(ValueError, "mismatch in physical"):
                v.layer(Path("."), Path("."), original, receipt, spec, 0)
