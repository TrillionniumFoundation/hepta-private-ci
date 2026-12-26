import unittest

from ........telemetry.model import Predict
from ....wire import Worker
from .....stream import forecast
from ...durable import WIDTH
from .state import blocks, restore, rebuilt, columns


class Sufficient(unittest.TestCase):
    def test_roundtrip(self):
        worker = Worker(WIDTH)
        for i in range(190):
            worker.kt.update(((1, 2), (1, 3), (4, 5), (13, 4)))
            worker.stats["events"] += 4
        worker.propose((1, 2, 3), False, (0,)*3, "preflush")
        worker.propose((4,), False, (0,), "preflush")
        again = restore(blocks(worker))
        self.assertEqual(worker.open, again.open)
        self.assertEqual(worker.kt.all, again.kt.all)
        self.assertEqual(worker.kt.last, again.kt.last)
        self.assertEqual(forecast(worker.kt, range(14)), forecast(again.kt, range(14)))
        self.assertEqual(columns(worker.kt), columns(rebuilt(columns(worker.kt))))

    def test_totals_not_sufficient(self):
        observed = []
        for histories in (((1, 1), (2, 2)), ((1, 2), (2, 1))):
            model = Predict("history", None)
            for trial in histories:
                model.last.clear()
                for y in trial:
                    model.update(((1, y),))
            model.last.clear()
            model.update(((1, 1),))
            observed.append((model.all, forecast(model, [1])[1]))
        self.assertEqual(observed[0][0], observed[1][0])
        self.assertNotEqual(observed[0][1], observed[1][1])

    def test_last_matters(self):
        models = []
        for order in ((1, 2), (2, 1)):
            model = Predict("history", None)
            for value in order:
                model.last.clear()
                for _ in range(5):
                    model.update(((1, value),))
            models.append((columns(model), forecast(model, [1])[1]))
        self.assertEqual(models[0][0], models[1][0])
        self.assertNotEqual(models[0][1], models[1][1])
