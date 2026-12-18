"""CPU-only tests, with generated records and no network or corpus writes."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import tarfile
import unittest

import numpy as np
from PIL import Image
import corpus
import metrics
import pack


def record_set(group_size=5):
    data = BytesIO()
    photo = BytesIO()
    Image.fromarray(np.full((20, 29, 3), 17, np.uint8)).save(photo, format="JPEG")
    with tarfile.open(fileobj=data, mode="w") as archive:
        for name, buf in [("s0000001.txt", b"train word\n" * group_size), ("s0000001.jpg", photo.getvalue())]:
            item = tarfile.TarInfo(name)
            item.size = len(buf)
            archive.addfile(item, BytesIO(buf))
    return data.getvalue()


class DataTests(unittest.TestCase):
    def test_grouping(self):
        rows = corpus.decode(record_set(), "synthetic")
        self.assertEqual(rows[0][0], "s0000001")
        self.assertEqual(rows[0][1].shape, (64, 64, 3))
        self.assertEqual(len(rows[0][2]), 5)
        with self.assertRaises(ValueError):
            corpus.decode(record_set(4), "synthetic")

    def test_duplicate_and_near(self):
        rng = np.random.default_rng(941)
        a, b = rng.integers(0, 256, size=(2, 64, 64, 3), dtype=np.uint8)
        similar = a.copy()
        similar[0, 0, 0] ^= 1
        train, test, meta = corpus.split([("0", a, []), ("1", b, []), ("2", b, []), ("3", similar, [])],
                                         [("1", a, []), ("5", a, [])])
        self.assertEqual((len(train), len(test)), (1, 1))
        self.assertEqual(meta["removed_train_phash"], 2)
        np.testing.assert_array_equal(train[0][1], b)
        np.testing.assert_array_equal(test[0][1], a)

    def test_vocabulary(self):
        ids, info = corpus.words([("0", None, ["train cat"] * 5), ("1", None, ["unknown cat"] * 5)], 1)
        self.assertEqual(info["vocab"], 4)
        self.assertEqual(info["heldout_unk"], .5)
        self.assertEqual(ids[1, 0, 0], 1)
        self.assertEqual(ids[0, 0, 1], ids[1, 0, 1])


class RecallTests(unittest.TestCase):
    def test_all_equal(self):
        x = np.zeros((50, 250))
        np.testing.assert_allclose(metrics.by_image(x).mean(0), metrics.chance(50))

    def test_multi_positive_tie(self):
        # One strictly better negative. Of four tied candidates, two are good.
        score = np.array([[2, 1, 1, 1, 1, 0]])
        positive = np.array([[2, 4]])
        values = metrics.hit(score, positive, (1, 2, 3, 4))
        np.testing.assert_allclose(values[0], [0., .5, 5/6, 1.])

    def test_perfect_and_wrong(self):
        scores = np.repeat(np.eye(18), 5, axis=1)
        perfect = metrics.by_image(scores)
        np.testing.assert_array_equal(perfect, np.ones_like(perfect))
        np.testing.assert_array_equal(metrics.by_image(-scores), np.zeros_like(perfect))
        self.assertEqual(metrics.paired_ci([perfect], [perfect]), [0.] * 3)

    def test_bundle(self):
        script = StringIO()
        with redirect_stdout(script):
            pack.emit()
        payload = script.getvalue()
        compile(payload, "flickr_bundle", "exec")
        self.assertIn("cuda_tangent", payload)
        self.assertIn("table[4] * (x - R(.32))", payload)


if __name__ == "__main__":
    unittest.main()
