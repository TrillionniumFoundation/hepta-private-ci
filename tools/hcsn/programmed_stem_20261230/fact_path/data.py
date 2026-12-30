"""Get pinned bytes. Separate query strings from a global unordered edit set."""
from pathlib import Path
import sys,json,hashlib,urllib.request
D=Path(__file__).resolve().parent
COMMIT='fb43dadc2d8cd19d08ce81c63d957b59deb3f3cd'
BL='6cf0904341e9910ce702641c5a24547ce23ff1e2'
N=15383628
NAME='MQuAKE-CF-3k-v2.json'
URL=f'https://raw.githubusercontent.com/princeton-nlp/MQuAKE/{COMMIT}/datasets/{NAME}'
def checked(b):
    assert len(b)==N
    assert hashlib.sha1(b'blob '+str(N).encode()+b'\0'+b).hexdigest()==BL
    rows=json.loads(b)
    assert len(rows)==3000
    return rows
def put(path,b):
    if path.exists():assert path.read_bytes()==b
    else:
        with path.open('xb') as f:f.write(b)
def inputs(rows):
    # No grouping information accompanies an update, even if several belong to one item.
    edits=sorted({(w['subject'],w['relation_id'],w['target_new']['str'])
                  for row in rows for w in row['requested_rewrite']})
    prompts=[q for row in rows for q in row['questions']]
    assert all(isinstance(q,str) for q in prompts)
    assert all(len(x)==3 and all(isinstance(t,str) for t in x) for x in edits)
    return edits,prompts
def run(root):
    root.mkdir(exist_ok=True)
    path=root/NAME
    if path.exists():b=path.read_bytes()
    else:
        with urllib.request.urlopen(URL,timeout=120) as f:b=f.read(N+1)
    rows=checked(b)
    put(path,b)
    edits,questions=inputs(rows)
    for k,x in [('requests',edits),('questions',questions)]:
        put(root/(k+'.json'),json.dumps(x,ensure_ascii=False).encode())
    print(hashlib.sha256(b).hexdigest(),len(edits),len(questions))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    run(Path(sys.argv[1]))
