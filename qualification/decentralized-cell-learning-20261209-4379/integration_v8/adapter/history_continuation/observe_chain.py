"""Normal sealed-history check; uses no model, network, user data or production DB."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--module-dir', type=Path, required=True)
    parser.add_argument('--count', type=int, default=600)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--expect-complete', action='store_true')
    args = parser.parse_args()
    source = args.module_dir.resolve() / 'local_owner.py'
    sys.path.insert(0, str(source.parent))
    from local_owner import Epoch, Store, Q, digest

    epoch = Epoch('chain-consumer', 'frozen-model', digest('frozen-encoder'), 1, 2,
                  ('read', 'stop'), digest('same-profile'), 'simulated_teacher')
    options = [('read', digest('read')), ('stop', digest('stop'))]
    finished = 0
    error = None
    t0 = perf_counter()
    with TemporaryDirectory(prefix='hepta-owner-chain-') as tmp:
        store = Store(Path(tmp) / 'owner.sqlite3', epoch)
        for i in range(args.count):
            request = f'ordinary-request-{i}'
            pid = f'ordinary-attempt-{i}'
            parents = () if i == 0 else (f'ordinary-request-{i - 1}',)
            try:
                with store.tx() as unit:
                    grant = f'ordinary-grant-{i}'
                    unit.allow(grant, 'scope', digest(['normal-permission', i]))
                    pre = unit.begin(request, grant, 'scope', f'turn-{i}',
                                     digest(['pre-state', i]), digest(['projection', i]),
                                     options, (Q, 0), parents)
                    unit.attempt(request, pid, pre, epoch.model, digest(['wire', i]))
                    item = unit.item(pid, 0, digest(['item', i]),
                                     proposal=(f'call-{i}', 'read', digest('read'),
                                               digest(['decision', i])))
                    unit.finish(pid, 'complete', digest([item]))
                    unit.terminal(request, [pid], pid)
                    unit.seal(request, [])
                finished += 1
            except Exception as exc:
                error = {'type': type(exc).__name__, 'message': str(exc),
                         'attempted_event_index': i}
                break
        final = store.current()
        # Failed transaction must not lose earlier, already committed events.
        assert len(final.rows) == finished
        raw = source.read_bytes()
        result = dict(schema='hepta.owner.normal-chain-observation.v1',
                      source_sha256=hashlib.sha256(raw).hexdigest(),
                      source_git_blob=hashlib.sha1(b'blob ' + str(len(raw)).encode()
                                                  + b'\0' + raw).hexdigest(),
                      python=platform.python_version(), recursion_limit=sys.getrecursionlimit(),
                      requested_events=args.count, committed_events=finished,
                      complete=finished == args.count, error=error,
                      previous_commits_preserved=True, final_rows=len(final.rows),
                      final_frontier=final.frontier,
                      elapsed_seconds=perf_counter() - t0,
                      model_calls=0, cloud_jobs=0, production_adoption=False)
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result, sort_keys=True, indent=2))
    if args.expect_complete and not result['complete']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
