import unittest

import numpy as np
from delivery import Broker, Request, Static, decode, serve
from media import observe, subset, train_expert
from test_speech import sample


class DeliveryTests(unittest.TestCase):
    def test_all_five(self):
        data = sample()
        experts = [train_expert(data, m) for m in range(4)]
        item = subset(data, slice(1, 2))
        wav, frames = item["wav"][0], item["frames"][0]
        req = Request(wav[:12].copy(), frames[:12].copy(), 0)
        for i, m in enumerate([0, 1, 2, 3, 3]):
            broker = Broker(req, wav[12:16], frames[12:16])
            route, payload, _ = serve(req, broker.read, Static(i), experts)
            broker.verify(route)
            self.assertEqual(route, i)
            expected = experts[m].predict(observe(item, m, False))
            for actual, name in zip(
                decode(payload), ("script", "image", "audio", "video"), strict=True
            ):
                np.testing.assert_array_equal(actual, getattr(expected, name))
            if i:
                with self.assertRaises(ValueError):
                    broker.read(broker.path[0])
        with self.assertRaises(ValueError):
            Broker(req, wav[12:16], frames[12:16]).read(3)


if __name__ == "__main__":
    unittest.main()
