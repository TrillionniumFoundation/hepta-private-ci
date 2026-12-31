"""Derive an order-preserving, answer-free numeric event stream from verified author files."""
from pathlib import Path
import json,sys,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import scan_machine as m
import scan_fetch as src


def prompts(rel):
    for line in src.get(rel).splitlines():
        if not line.startswith(b'IN: ')or line.count(b' OUT: ')!=1:raise ValueError('unexpected format')
        command=line.split(b' OUT: ',1)[0][4:].decode('ascii')
        yield m.encode(command)


def project():
    b=b''.join((json.dumps(x,separators=(',',':'))+'\n').encode()for x in prompts('tasks.txt'))
    q=ROOT/'scan_events.jsonl'
    if not q.exists():
        with q.open('xb')as f:f.write(b)
    if q.read_bytes()!=b:raise ValueError('drift')
    rows=[json.loads(x)for x in b.splitlines()]
    print(len(rows),len({tuple(x)for x in rows}),max(map(len,rows)),sum(map(len,rows)),len(b),src.sha(b),flush=True)
    if any(m.UNKNOWN in x for x in rows):raise ValueError('unknown')


if __name__=='__main__':project()
