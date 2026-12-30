"""Extract only question fields. No DSL or hop metadata."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from scene import raw,pack,seal,h
TESTS=['1_test.txt','2_test.txt','3_test.txt','swapped_eval.json','renamed_eval.txt','deleted_eval.json']
def fetch(folder):
    for k in TESTS:
        b=raw(folder,k)
        if k.endswith('.txt'):yield [s.split('\t',1)[0] for s in b.decode().splitlines()]
        else:yield [x['question'] for x in json.loads(b)]
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    v=list(fetch(Path(sys.argv[1])))
    q=pack(sum(v,[]))
    seal(Path(sys.argv[2]),q)
    print(list(map(len,v)),h(q))
