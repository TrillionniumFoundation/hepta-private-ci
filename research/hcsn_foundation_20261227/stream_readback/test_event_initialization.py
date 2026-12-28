"""Subprocess recovery of an explicitly pending, private initial creation only."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from event_generations import Generations


def registry(file):
    return Generations(file, {'base': object(), 'head': object()}, 'base', 'head')


def child(file, mode):
    # Commit boundaries are instrumented only inside the child test process.
    connect = sqlite3.connect

    class StopAtCommit(sqlite3.Connection):
        def commit(self):
            if mode.endswith('before'):
                os._exit(73)
            super().commit()
            os._exit(74)

    def instrument(*args, **kwargs):
        return connect(*args, **kwargs, factory=StopAtCommit)

    with patch.object(sqlite3, 'connect', instrument):
        reg = registry(file)
        if mode.startswith('retry'):
            reg.resume_creation(('base', 'head'))
        else:
            reg.create()


class Creation(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.file = Path(work.name)/'local #1.sqlite'
        self.reg = registry(self.file)

    def stop(self, mode):
        result = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()),
                                 '--stop', str(self.file), mode], timeout=30)
        self.assertEqual(result.returncode, 73 if mode.endswith('before') else 74)

    def test_exit_twice_before_commit(self):
        self.stop('create-before')
        self.stop('retry-before')
        self.reg.resume_creation(('base', 'head'))
        self.assertEqual(registry(self.file).retain((0, 'base')).version, 'base')

    def test_exit_after_commit(self):
        self.stop('create-after')
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            self.reg.resume_creation(('base', 'head'))
        self.assertEqual(self.reg.retain((0, 'base')).number, 0)

    def test_recovered_commit_ack_missing(self):
        self.stop('create-before')
        self.stop('retry-after')
        self.assertEqual(self.reg.retain((0, 'base')).number, 0)
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            self.reg.resume_creation(('base', 'head'))

    def test_no_implicit_creation(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.reg.retain((0, 'base'))
        with self.assertRaises(sqlite3.OperationalError):
            self.reg.switch((0, 'base'), 'head')
        with self.assertRaises(sqlite3.OperationalError):
            self.reg.resume_creation(('base', 'head'))
        self.assertFalse(self.file.exists())

    def test_match_pending_pair(self):
        self.file.touch()
        with self.assertRaisesRegex(ValueError, 'pending'):
            self.reg.resume_creation(('base', 'other'))
        self.assertEqual(self.file.stat().st_size, 0)

    def test_rollback_cannot_be_reset(self):
        self.reg.create()
        self.reg.switch((0, 'base'), 'head')
        self.reg.switch((1, 'head'), 'base')
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            self.reg.resume_creation(('base', 'head'))
        self.assertEqual(registry(self.file).retain((2, 'base')).number, 2)

    def test_retired_schema_is_not_a_reservation(self):
        db = sqlite3.connect(self.file)
        try:
            db.execute('CREATE TABLE retired (v INTEGER)')
            db.execute('DROP TABLE retired')
            db.commit()
        finally:
            db.close()
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            self.reg.resume_creation(('base', 'head'))

    def test_concurrent_retry(self):
        self.stop('create-before')
        ready = Barrier(4)

        def finish(_):
            ready.wait(timeout=10)
            try:
                registry(self.file).resume_creation(('base', 'head'))
                return True
            except ValueError as e:
                if str(e) != 'nonempty register':
                    raise
                return False

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(finish, range(4))), 1)
        self.assertEqual(self.reg.retain((0, 'base')).number, 0)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--stop']:
        child(*sys.argv[2:])
    else:
        unittest.main()
