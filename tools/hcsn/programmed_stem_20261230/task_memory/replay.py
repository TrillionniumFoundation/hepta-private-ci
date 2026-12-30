"""Replay JSONL in process, with an ordered content digest. No external action."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from task_memory.memory import Memory, reply


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)


def unique(pairs):
    row = dict(pairs)
    if len(row)!=len(pairs):
        raise ValueError('duplicate key')
    return row


def reject(_):
    raise ValueError('nonfinite value')


def replay(lines,mode='weights'):
    memory = Memory(mode)
    prev = '0'*64
    for i,line in enumerate(lines,1):
        try:
            obj = json.loads(line.decode('utf-8'),object_pairs_hook=unique,parse_constant=reject)
            if type(obj) is not dict or set(obj)!={'now','event'}:
                raise ValueError('bad envelope')
        except (ValueError,RecursionError):
            result = reply('bad_json')
        else:
            result = memory.apply(obj['event'],now=obj['now'])
        row = dict(line=i,input_sha256=sha256(line).hexdigest(),previous=prev,**result)
        prev = sha256(canonical(row).encode('ascii')).hexdigest()
        yield canonical(dict(row,chain=prev))+'\n'


if __name__=='__main__':
    with Path(sys.argv[1]).open('rb') as f:
        for record in replay(f):
            sys.stdout.write(record)
