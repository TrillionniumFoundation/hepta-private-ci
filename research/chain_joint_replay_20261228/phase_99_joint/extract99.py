"""Whitelisted lines from a completed runner. All input is provided on stdin."""
import json
import re
import sys

STATUS = (
    'state','exit_code','output_complete','output_durable','timed_out','automatic_retry',
    'cancelled','log_bytes','log_errors','log_synced','log_truncated','terminal_publication_confirmed',
)
STAMP = re.compile(r' \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
DIGEST = '[0-9a-f]{64}'
BUILD = [
    r'metadata 3', r'start (?:bins|fixture)', rf'finish (?:bins|fixture) 0 {DIGEST}',
    rf'ready (?:deps/b04_ordinary-[0-9a-f]{{16}}|codex|codex-hepta-agentd|hepta-cell-population|hepta-infer-worker(?:-b04-retained)?) [1-9][0-9]* {DIGEST}',
    r'complete',
]
CALL = [
    rf'verified native99(?:fresh|revoke) ordinary_turn_[a-z_]+ {DIGEST} {DIGEST}',
    r'prefix ready', rf'exit 0 [0-9.]+ [1-9][0-9]* {DIGEST}',
    r"progress \['packet-status', 'submit'(?:, 'packet-status'){5}\] 7 True",
    r'after \[1, 0\]', r'complete native99(?:fresh|revoke)',
    rf'checked native99(?:fresh|revoke) {DIGEST} [1-9][0-9]*',
    r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 25 filtered out; finished in [0-9.]+s',
    r'B04_WINDOW [a-z0-9_= ]+', r'B04_FIFTH(?:_REVOKED)? [a-z0-9_= ]+',
]


def select(name, lines):
    result = []
    for raw in lines:
        row = STAMP.sub('', raw)
        if name == 'build' and row.startswith('finish '):
            row = ' '.join(row.split()[:4])
        patterns = BUILD if name == 'build' else CALL
        if any(re.fullmatch(expr,row) for expr in patterns):
            result.append(row)
    return result


def extract(name, item):
    status = {k:item['status'][k] for k in STATUS}
    text = item['stdout']
    if status['log_bytes']['stdout']['stored'] != len(text.encode()) or status['output_complete'] is not True:
        raise ValueError('full terminal transcript required')
    return dict(status=status, records=select(name, text.splitlines()))


if __name__ == '__main__':
    data = json.load(sys.stdin)
    if set(data) != {'build','native99fresh','native99revoke'}:
        raise ValueError('three independent jobs required')
    print(json.dumps({k:extract(k,v) for k,v in data.items()},sort_keys=True,indent=2))
