"""Whitelisted lines from a completed runner. All input is provided on stdin."""
import json
import re
from pathlib import Path
import hashlib
import sys

STATUS = (
    'state','exit_code','output_complete','output_durable','timed_out','automatic_retry',
    'cancelled','log_bytes','log_errors','log_synced','log_truncated','terminal_publication_confirmed',
)
STAMP = re.compile(r' \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
DIGEST = '[0-9a-f]{64}'
BUILD = [
    rf'file codex-rs/hepta-agentd/tests/(?:b04_ordinary|support/b04_probe).rs [0-9a-f]{{40}} {DIGEST}',
    r'tree [0-9a-f]{40}',
    r'metadata 3', r'start (?:bins|fixture)', rf'finish (?:bins|fixture) 0 {DIGEST}',
    rf'ready (?:deps/b04_ordinary-[0-9a-f]{{16}}|codex|codex-hepta-agentd|hepta-cell-population|hepta-infer-worker(?:-b04-retained)?) [1-9][0-9]* {DIGEST}',
    rf'roster {DIGEST} [0-9]+', r'complete',
]
CALL = [
    rf'verified native115stock ordinary_turn_[a-z_]+ {DIGEST} {DIGEST}',
    r'prefix ready', rf'exit 0 [0-9.]+ [1-9][0-9]* {DIGEST}',
    r"progress \['packet-status', 'submit'(?:, 'packet-status'){5}\] 7 True",
    r'after \[1, 0\]', r'complete native115stock',
    rf'checked native115stock {DIGEST} [1-9][0-9]*',
    r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 26 filtered out; finished in [0-9.]+s',
    r'B04_WINDOW [a-z0-9_= ]+', r'B04_FIFTH(?:_REVOKED)? [a-z0-9_= ]+', r'B04_STOCK [a-z0-9_= ]+',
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

def compare(item,part,summary):
    tag = 's115stockbuild' if part=='build' else 's115stock'
    if (summary['host'],summary['tag'],summary['state'],summary['exit'])!=('rog',tag,'succeeded',0):
        raise ValueError('run identity')
    masked,n=re.subn(r'/home/[^/\s]+/', '<HOME>/', item['stdout'])
    if summary['output'] != masked+'\n' or n!=(2 if part=='build' else 0):
        raise ValueError('runner transcript')
    if select(part,summary['output'].splitlines())!=select(part,item['stdout'].splitlines()):
        raise ValueError('selected output rows')
    return dict(home_substitutions=n,extra_newlines=1,runner_output_sha256=hashlib.sha256(
                summary['output'].encode()).hexdigest(),same_selected_rows=True)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--part',choices=['build','caller'],required=True)
    parser.add_argument('--counterpart',type=Path,required=True)
    args=parser.parse_args()
    item=json.load(sys.stdin)
    result=extract(args.part,item)
    result['counterpart']=compare(item,args.part,json.loads(args.counterpart.read_bytes()))
    print(json.dumps(result,sort_keys=True,indent=2))
