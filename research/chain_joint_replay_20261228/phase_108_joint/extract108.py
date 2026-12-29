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
    rf'file codex-rs/hepta-agentd/tests/support/b04_(?:local_task|pon_stage)_tests.rs [0-9a-f]{{40}} {DIGEST}',
    r'tree [0-9a-f]{40}',
    r'metadata 3', r'start (?:bins|fixture)', rf'finish (?:bins|fixture) 0 {DIGEST}',
    rf'ready (?:deps/b04_ordinary-[0-9a-f]{{16}}|codex|codex-hepta-agentd|hepta-cell-population|hepta-infer-worker(?:-b04-retained)?) [1-9][0-9]* {DIGEST}',
    r'complete',
]
CALL = [
    rf'verified native108(?:fresh|revoke) ordinary_turn_[a-z_]+ {DIGEST} {DIGEST}',
    r'prefix ready', rf'exit 0 [0-9.]+ [1-9][0-9]* {DIGEST}',
    r"progress \['packet-status', 'submit'(?:, 'packet-status'){5}\] 7 True",
    r'after \[1, 0\]', r'complete native108(?:fresh|revoke)',
    rf'checked native108(?:fresh|revoke) {DIGEST} [1-9][0-9]*',
    r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 25 filtered out; finished in [0-9.]+s',
    r'B04_WINDOW [a-z0-9_= ]+', r'B04_FIFTH(?:_REVOKED)? [a-z0-9_= ]+',
]


def select(name, lines):
    if name=='initial':
        if len(lines)!=1 or not re.fullmatch('space [0-9]+',lines[0]):
            raise ValueError('initial stage did not stop as recorded')
        return [lines[0]]
    if name=='diagnostic':
        from pathlib import Path
        patch=json.loads(Path(__file__).with_name('references108.json').read_bytes())['binding']
        names=[r['path'] for r in patch['files']]
        actual=lines[3:5]
        if actual!=["('diff', '--name-only') "+names[0],names[1]] or lines[1]!=patch['before']:
            raise ValueError('exact candidate set')
        observed=[]
        for item in patch['files']:
            path=item['path']
            row=path+' '+item['after']+' 100644 '+item['before']+' 0\t'+path
            if lines.count(row)!=1:
                raise ValueError('working and index blob')
            observed.append(row)
        return [lines[1]]+actual+observed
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
    out=dict(status=status, records=select(name, text.splitlines()))
    if name=='initial':
        err=item['stderr']
        if len(err.encode())!=status['log_bytes']['stderr']['stored'] or not err.rstrip().endswith('AssertionError'):
            raise ValueError('initial assertion error')
        failure=re.findall(r'line ([0-9]+), in (\w+)',err)
        if not failure or failure[-1]!=('31','copy'):
            raise ValueError('assertion site')
        out['failure']=dict(type='AssertionError',stage='copy',line=31)
    return out


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--part',choices=['initial','build','launch'],required=True)
    section=parser.parse_args().part
    data = json.load(sys.stdin)
    if set(data) != {'initial','diagnostic','build','native108fresh','native108revoke'}:
        raise ValueError('five original jobs required')
    rows={k:extract(k,v) for k,v in data.items()}
    if section=='build':
        out=rows['build']
    else:
        out={k:v for k,v in rows.items() if (k in ('initial','diagnostic'))==(section=='initial')}
    print(json.dumps(out,sort_keys=True,indent=2))
