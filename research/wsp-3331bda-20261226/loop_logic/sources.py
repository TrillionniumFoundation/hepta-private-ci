"""Read pinned local upstream files or consume a private in-memory transfer."""
from pathlib import Path
import ast
import json
import hashlib
import sys

HERE = Path(__file__).resolve().parent
TASKS = ('boolean_expressions','dyck_languages','web_of_lies','shuffled_objects')
EVAL = 'evaluate'
ORDER = (EVAL,*TASKS)
DATA_FILE = HERE/'sources.json'


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def blob_id(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\x00'+raw).hexdigest()


def collect(root=None):
    if root is not None:
        metadata = json.loads(DATA_FILE.read_text())
    else:
        print('READY',file=sys.stderr,flush=True)
    out = {}
    for task in ORDER:
        if root is None:
            doc = json.loads(sys.stdin.buffer.readline())
            assert doc.pop('task') == task
            raw = doc.pop('content').encode('utf-8')
        else:
            doc = metadata[task].copy()
            raw = (Path(root)/doc['repo'].split('/')[-1]/doc['path']).read_bytes()
        assert blob_id(raw)==doc['sha'], (task,blob_id(raw),len(raw))
        doc.update(sha256=sha256(raw),bytes=len(raw))
        if task != EVAL:
            cases = json.loads(raw)['examples']
            assert all(isinstance(row['input'],str) and isinstance(row['target'],str) for row in cases)
            doc['count'] = len(cases)
        out[task] = (doc,raw)
    return out


def checked(root=None):
    pairs = collect(root)
    assert {k:d for k,(d,raw) in pairs.items()} == json.loads(DATA_FILE.read_text())
    # The verified upstream file contains function definitions and top-level
    # printing examples. Select the functions only, without running the examples.
    module = ast.parse(pairs[EVAL][1])
    defs = [n for n in module.body if isinstance(n,ast.FunctionDef)]
    assert set(n.name for n in defs) == {'strip_latex','extract_answer','fuzzy_match',
        'preprocess_sample','preprocess_reference','evaluate_correctness'}
    scope = {'__builtins__':dict(str=str,bool=bool,len=len,float=float,ValueError=ValueError)}
    exec(compile(ast.Module(body=defs,type_ignores=[]),'bbeh/evaluate.py','exec'),scope)
    return {k:json.loads(pairs[k][1])['examples'] for k in TASKS}, scope['evaluate_correctness']


if __name__ == '__main__':
    print(json.dumps({k:d for k,(d,data) in collect().items()},indent=1))
