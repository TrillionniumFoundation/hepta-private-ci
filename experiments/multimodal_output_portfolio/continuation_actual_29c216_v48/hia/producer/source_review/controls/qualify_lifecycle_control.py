"""Four fake-service control checks; never HIA/native/numeric qualification.

The author only compiles this source. Root may execute it independently.
All leases and service methods below are explicit fixture values and cannot
reach a retained HIA service, Core builder, model or scientific entry point.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import sys
import traceback


ROOT = Path(__file__).resolve().parents[1]
FUNCTIONS = ('fixture.forward', 'fixture.reverse')


def need(ok, text):
    if not ok:
        raise AssertionError(text)


class FakeBudget:
    def __init__(self):
        self.closing = False

    def check(self):
        pass

    def begin_closing(self):
        self.closing = True


class FakeStore:
    def __init__(self, fail_names=()):
        self.budget = FakeBudget()
        self.fail_names = set(fail_names)
        self.attempted = []
        self.saved = {}

    def check(self):
        self.budget.check()

    def obj(self, name, value):
        self.attempted.append(name)
        if name in self.fail_names:
            raise OSError('fixture persistent preservation failure: ' + name)
        need(name not in self.saved, 'Fixture Store remains create-only')
        self.saved[name] = deepcopy(value)


class FakeOwnedService:
    def __init__(self, release_error=False):
        self.acquired = []
        self.released = []
        self.release_error = release_error

    def acquire_slot(self, slot):
        actual = {'id': 'fixture-lease-%d' % len(self.acquired),
                  'slot': slot, 'generation': 'fixture-generation',
                  'artifact': {'fixture': 'not-a-native-artifact'}}
        self.acquired.append(actual)
        return actual

    def release_slot(self, lease):
        need(any(lease is original for original in self.acquired),
             'Release consumes the exact genuinely returned fixture object')
        self.released.append(lease)
        if self.release_error:
            raise RuntimeError('fixture ambiguous release return')
        return {'released': True, 'generation': lease['generation'],
                'artifact_retained': True}


def cases(PublicLifecycle):
    reports = []

    service = FakeOwnedService()
    store = FakeStore()
    public = PublicLifecycle(service, store)
    for index, function in enumerate(FUNCTIONS):
        public.acquire(function, 'fixture-slot-%d' % index)
    public.release_all()
    need(public.complete(FUNCTIONS), 'Healthy two-acquire/two-release controls complete')
    need(service.released == list(reversed(service.acquired)), 'Reverse ownership cleanup order')
    need(len(store.saved) == 8 and len(public.operations) == 4,
         'Healthy path preserves exactly four full control request/return pairs')
    reports.append({'case': 'healthy-control-order', 'passed': True,
                    'acquired': 2, 'release_attempts': 2})

    # HR-B01: acquisition succeeds but its complete return cannot be saved.
    service = FakeOwnedService()
    store = FakeStore({'PUBLIC_00_RETURN.json', 'PUBLIC_00_ERROR.json'})
    public = PublicLifecycle(service, store)
    caught = None
    try:
        public.acquire(FUNCTIONS[0], 'fixture-slot-0')
    except OSError as error:
        caught = error
    need(caught is not None and len(public.owned) == 1,
         'Original preservation exception is propagated after ownership registration')
    need(public.owned[0]['lease'] is service.acquired[0]
         and public.operations[0]['return'] is service.acquired[0]
         and public.operations[0]['return_observed'] is True,
         'Actual return, operation and cleanup ownership are the same object')
    public.release_all()
    need(len(service.released) == 1 and service.released[0] is service.acquired[0],
         'Acquisition-return preservation failure does not lose public release')
    need(public.errors and not public.complete(FUNCTIONS), 'Failed preservation never passes')
    reports.append({'case': 'acquire-return-preservation-failure', 'passed': True,
                    'acquired': 1, 'release_attempts': 1, 'outer_success_permitted': False})

    # HR-B02: persistent cleanup request AND return writes fail, but each
    # actual owned capability is still released once under closing control.
    service = FakeOwnedService()
    store = FakeStore({'PUBLIC_02_REQUEST.json', 'PUBLIC_02_RETURN.json',
                       'PUBLIC_03_REQUEST.json', 'PUBLIC_03_RETURN.json'})
    public = PublicLifecycle(service, store)
    for index, function in enumerate(FUNCTIONS):
        public.acquire(function, 'fixture-slot-%d' % index)
    public.release_all()
    need(store.budget.closing and service.released == list(reversed(service.acquired)),
         'Persistent Store failures cannot gate the actual cleanup calls')
    need(all(row['call_attempted'] is True and row['return_observed'] is True
             and len(row['retention_errors']) == 2 for row in public.operations[2:]),
         'Observed release returns remain recorded separately from both failed writes')
    need(not public.complete(FUNCTIONS), 'Cleanup logging failure forbids success')
    reports.append({'case': 'cleanup-request-and-return-preservation-failure', 'passed': True,
                    'acquired': 2, 'release_attempts': 2, 'outer_success_permitted': False})

    # No retry after a real attempted release whose return is unknown.
    service = FakeOwnedService(release_error=True)
    store = FakeStore()
    public = PublicLifecycle(service, store)
    public.acquire(FUNCTIONS[0], 'fixture-slot-0')
    public.release_all()
    need(public.operations[1]['call_attempted'] is True
         and public.operations[1]['return_observed'] is False
         and public.operations[1]['return'] is None
         and public.operations[1]['error']['stage'] == 'public_call',
         'Unknown release has no fabricated actual return')
    caught = None
    try:
        public.release_all()
    except RuntimeError as error:
        caught = error
    need(caught is not None and len(service.released) == 1
         and not public.complete(FUNCTIONS), 'An unknown release is never replayed')
    reports.append({'case': 'unknown-release-is-not-retried', 'passed': True,
                    'acquired': 1, 'release_attempts': 1, 'outer_success_permitted': False})
    return reports


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-sha', required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.setitimer(signal.ITIMER_REAL, 20)
    result = {'passed': False, 'qualification': 'fake-public-lifecycle-control-only',
              'actual_HIA_calls': 0, 'actual_native_calls': 0, 'scientific_calls': 0}
    try:
        raw = (ROOT / 'SOURCE_MANIFEST.json').read_bytes()
        need(sha256(raw).hexdigest() == args.source_sha, 'Expected frozen control source')
        manifest = json.loads(raw)
        rows = {r['path']: r for r in manifest['files']}
        for name in ('source/public_lifecycle.py', 'controls/qualify_lifecycle_control.py'):
            data = (ROOT / name).read_bytes()
            need(len(data) == rows[name]['bytes']
                 and sha256(data).hexdigest() == rows[name]['sha256'], 'Exact inspected control bytes')
        sys.path.insert(0, str(ROOT / 'source'))
        from public_lifecycle import PublicLifecycle
        result.update(passed=True, source_manifest_sha256=args.source_sha,
                      cases=cases(PublicLifecycle))
    except BaseException as error:
        result['passed'] = False
        result['error'] = {'type': type(error).__name__, 'message': str(error),
                           'traceback': traceback.format_exc()}
    sys.stdout.write(json.dumps(result, sort_keys=True, separators=(',', ':')) + '\n')
    sys.stdout.flush()
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
