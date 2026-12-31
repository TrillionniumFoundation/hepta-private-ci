"""The scoring program is the only stage that interprets any answer field."""
from pathlib import Path
import hashlib, json, os

D = Path(__file__).resolve().parent
E = D.parent
N = 1319
PATH = 'grade_school_math/data/test.jsonl'
REPO = 'openai/grade-school-math'
VERSIONS = ('parent', 'child')
ARMS = ('main', 'single', 'revised')
PROTOCOL = 'confluence-transfer.gsm8k.test.v1'
PARENT = 'd9b63714e4ea083b0638e5ed3245ed94ce811b06365f3bfbd462361aec75cfb5'
CHILD = 'ddf21b373863cae1dde0688dd273f052e8d5e1f7373b415020ce466589af0484'
EDITS = {(5,62): (0,2), (3,5): (2,1), (5,54): (0,2), (5,56): (0,2),
         (5,5): (2,1), (0,51): (0,2)}

def need(check, reason='protocol mismatch'):
    if not check:
        raise ValueError(reason)

def pack(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, ensure_ascii=False,
                      separators=(',', ':')).encode('utf8')

def h(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), 'duplicate JSON member')
    return obj

def parse(raw):
    def invalid(_):
        raise ValueError('non-finite JSON')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)

def save(path, obj):
    data = pack(obj)
    with path.open('xb') as stream:
        stream.write(data)
    return h(data)

def show(obj):
    print(json.dumps(obj, sort_keys=True, indent=1, allow_nan=False))

def lock():
    need(__debug__, 'optimized execution disabled')
    manifest = (D/'LOCK.sha256').read_bytes()
    names = set()
    for line in manifest.decode('ascii').splitlines():
        digest, name = line.split('  ')
        path = (D/name).resolve()
        need(path.is_relative_to(E) and name not in names and h(path.read_bytes()) == digest, name)
        names.add(name)
    need({'PLAN_ZH.md', 'protocol.py', 'infer.py', 'score.py', 'gateway.py',
          '../confluence/panels.py', '../confluence/reader.py',
          '../confluence/CHILD.json', '../confluence/DENSE.json',
          '../confluence/DESCENDANTS.json'} <= names)
    return h(manifest)

def threads():
    for name in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
        os.environ[name] = '1'

def view(texts):
    need(type(texts) is list and len(texts) == N, 'wrong count')
    need(all(type(t) is str and 0 < len(t) <= 20000 and t.strip() for t in texts),
         'invalid or empty input')
    return texts

def open_view(folder):
    receipt = (folder/'INPUT.json').read_bytes()
    ticket = parse(receipt)
    need(receipt == pack(ticket) and set(ticket) == {'protocol','questions','lock','source','n'})
    need(ticket['protocol'] == PROTOCOL and ticket['lock'] == lock())
    need(ticket['n'] == N and ticket['source']['repo'] == REPO and ticket['source']['path'] == PATH)
    data = (folder/'questions.json').read_bytes()
    need(h(data) == ticket['questions'])
    texts = view(parse(data))
    need(pack(texts) == data)
    return ticket, texts
