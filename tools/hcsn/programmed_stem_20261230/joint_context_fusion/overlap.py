"""Post hoc overlap with the immediately preceding three streams, at literal byte granularity."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
PREV=D.parent/'joint_context_copy'
sys.path[:0]=[str(D),str(PREV)]
import corpus,windows
def main(work):
    _,fresh=corpus.prepare(work/D.name/'sources',json.loads((D/'REGISTER.json').read_bytes()))
    oldreg,prior=windows.lock(work/PREV.name)
    assert oldreg==json.loads((PREV/'REGISTER.json').read_bytes())
    old=(PREV.parent/'joint_context_domain'/'VALUES.txt').read_bytes().splitlines()
    prior['legacy']=(b''.join(b'token = '+v+b'        token = '+v+b'       \n'for v in old),None)
    table={}
    for tag,(seq,_)in prior.items():
        assert corpus.sha(seq)==json.loads((PREV/(tag+'.json')).read_bytes())['sequence_sha256']
        def kgrams(data,n):
            return (data[t:t+n] for t in range(len(data)+1-n))
        table[tag]={}
        for n in [16,64]:
            seen=set(kgrams(seq,n))
            table[tag][str(n)]={k:sum(g in seen for g in kgrams(data,n))for k,(data,_)in fresh.items()}
    print(json.dumps(table,indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    main(Path(sys.argv[1]))
