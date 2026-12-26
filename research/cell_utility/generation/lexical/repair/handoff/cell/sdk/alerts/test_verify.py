"""All comparisons, costs and audit fields on generated toy training and evaluation episodes."""
import unittest

from .audit import validate
from .data import prepare, totals
from .ipc import receiver
from .policy import TRAINED
from .study import panel
from .summary import PRIMARY, panel as aggregate
from .verify import verify


class EndToEnd(unittest.TestCase):
    def test_local_program(self):
        bundle = ((((13, 0),), ((2, 0), (2, 1)), ((2, 0),)), (), (((1, 1),),), (((13, 1),),))
        demo = {key: (bundle,)*74 for key in PRIMARY}
        codes = {key: 0 for key in PRIMARY}
        held = {key: (bundle,)*2 for key in PRIMARY}
        menus = tuple(str(i) for i in range(13))
        with receiver() as worker:
            worker.setup(menus)
            table = {key: panel(key, held[key], demo, codes, worker) for key in PRIMARY}
        cert = validate(held, demo, codes, table)
        self.assertEqual(cert["checks"], 220)
        study = dict(targets=table, schema=worker.schema)
        frozen = {}
        for key in PRIMARY:
            methods = {}
            for name in TRAINED:
                size = sum(totals(prepare(key, demo, codes, name, 4))[::2])
                methods[name] = dict(matched4=size, training=size)
            frozen[key] = dict(historical_menu=False, methods=methods)
        coverage = dict(events=12, errors=6, nonempty_trials=6, trials_with_error=2)
        rules = dict(none=dict(alerts=0, hits=0), first=dict(alerts=6, hits=2),
                     unknown=dict(alerts=4, hits=2), earlier_failure=dict(alerts=2, hits=2),
                     either=dict(alerts=4, hits=2))
        previous = {key: dict(coverage=coverage, rules=rules) for key in PRIMARY}
        self.assertEqual(verify(frozen, study, cert, previous), 220)
        grouped = aggregate(table, cert["main"], frozen, PRIMARY)
        self.assertEqual(grouped["coverage"]["calls"], 48)
        self.assertEqual(grouped["main"]["role"]["metadata"], 4)
        self.assertEqual(grouped["main"]["LP"]["metadata"], 8)
        self.assertEqual(grouped["main"]["feedback"]["external"], 0)
