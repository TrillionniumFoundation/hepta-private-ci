"""CPU snapshot selection, retained readers and a private rollback."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest

import numpy as np

from event_generations import Generations, variants, digest, source_pins, execute
from event_replay import compare
from event_rows import require
from tools.hcsn.direct_stem_20261227 import program
from tools.hcsn.direct_stem_20261227.consumer import load_direct_stem
from tools.hcsn.direct_stem_20261227.head_patch import save_candidate
from tools.hcsn.direct_stem_20261227.qualification_reference import (
    frozen_inputs_v1, protected_head_candidate,
)


def build_patch(path, model, base, outputs):
    head = model.heads['ACT']
    x = outputs['hidden']
    trial = protected_head_candidate(head.weight.detach().numpy(), head.bias.detach().numpy(),
                                     np.stack((x[0, 0], x[1, 2])), x[3, 5])
    require(trial['accepted'], 'finite-anchor candidate')
    path.mkdir(mode=0o700)
    save_candidate(path, 'ACT', trial, base, source_pins())
    return digest(path/'head_edit.json')


def crossing(reg, expected, target, inputs, old, new):
    """One request retains a half-finished stream until a newer request returns."""
    started, release = Event(), Event()

    def retained():
        reader = reg.retain(expected)
        a, state = reader.step(inputs[:, :3])
        started.set()
        require(release.wait(timeout=60), 'new request timeout')
        b, _ = reader.step(inputs[:, 3:], state)
        return {k: b[k] if k == 'state' else np.concatenate((v, b[k]), axis=1)
                for k, v in a.items()}

    with ThreadPoolExecutor(max_workers=1) as pool:
        request = pool.submit(retained)
        try:
            require(started.wait(timeout=60), 'retained request timeout')
            new_id = reg.switch(expected, target)
            after, _ = reg.retain(new_id).step(inputs)
            compare(after, new, exact=True)
        finally:
            release.set()
        return new_id, compare(request.result(), old)


class Versions(unittest.TestCase):
    def test_overlapping_requests(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            program.build('smoke', root/'m')
            model, info = load_direct_stem(root/'m')
            x = frozen_inputs_v1(32)
            base = info['manifest_sha256']
            before, _, _ = execute(model, x)
            edit = build_patch(root/'edit', model, base, before)
            pair = variants(model, base, root/'edit', edit)
            after, _, _ = execute(pair[edit], x)
            self.assertAlmostEqual(float((after['head.ACT']-before['head.ACT'])[3, 5, 0]),
                                   .03125, delta=2e-4)
            db = Generations(root/'db', pair, base, edit)
            db.create()
            one, _ = crossing(db, (0, base), edit, x, before, after)
            self.assertEqual(one, (1, edit))
            reopened = Generations(root/'db', pair, base, edit)
            with self.assertRaises(ValueError):
                reopened.switch((0, base), edit)
            two, _ = crossing(reopened, one, base, x, after, before)
            self.assertEqual(two, (2, base))
            compare(db.retain(two).step(x)[0], before, exact=True)
            with self.assertRaises(ValueError):
                db.retain((0, base))

    def test_contending_writers(self):
        with TemporaryDirectory() as d:
            path = Path(d)/'db'
            db = Generations(path, {'A': object(), 'B': object()}, 'A', 'B')
            db.create()

            def attempt(_):
                try:
                    return db.switch((0, 'A'), 'B')
                except ValueError:
                    return None

            with ThreadPoolExecutor(max_workers=4) as pool:
                outcomes = list(pool.map(attempt, range(8)))
            self.assertEqual(outcomes.count((1, 'B')), 1)
            self.assertEqual(outcomes.count(None), 7)
            self.assertEqual(db.retain((1, 'B')).version, 'B')


if __name__ == '__main__':
    unittest.main()
