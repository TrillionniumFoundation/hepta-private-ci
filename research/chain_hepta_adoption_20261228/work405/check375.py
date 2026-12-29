"""Run the original offline suite, counting calls to its exhaustive compare method."""
from collections import Counter
from hashlib import sha256
from math import prod
from pathlib import Path
import json
import runpy
import unittest

base = Path(__file__).resolve().parents[1] / 'work375'
pins = {'share_schedule.py': '8d9db21fe3ec2964489c84fd0799a601dd816215e38ce4cde64ef046db430beb',
        'test_share_schedule.py': 'e5e6c59a975236832e26caf95723c64f9503106bd8ffb89a0f00c92d4d924208'}
for name, pin in pins.items():
    if sha256((base/name).read_bytes()).hexdigest() != pin:
        raise ValueError(name)
original = runpy.run_path(str(base/'test_share_schedule.py'))['ScheduleTests']
counts = {}


class Counted(original):
    def compare(self, data):
        super().compare(data)
        stat = counts[self.id().split('.')[-1]]
        choices = []
        for s in data['stripes']:
            need = max(0, 2-s['cached'].bit_count())
            possible = s['placed'] & data['live'] & ~s['cached']
            choices.append(sum(m & possible == m and m.bit_count() == need for m in range(8)))
        number = prod(choices)
        stat['compared'] += 1
        stat['assignments'] += number
        stat['missing' if not number else 'no_request' if all(
            s['cached'].bit_count() >= 2 for s in data['stripes']) else 'served'] += 1


if __name__ == '__main__':
    tests = unittest.defaultTestLoader.loadTestsFromTestCase(Counted)
    for test in tests:
        counts[test.id().split('.')[-1]] = Counter()
    result = unittest.TextTestRunner().run(tests)
    if not result.wasSuccessful():
        raise SystemExit(1)
    print(json.dumps(dict(sources=pins, unit_tests=result.testsRun, compare_by_test=counts,
                          total=sum(counts.values(), Counter())), indent=2, sort_keys=True))
