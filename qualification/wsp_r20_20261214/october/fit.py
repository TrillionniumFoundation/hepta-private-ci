"""Emit only the fit evidence before processing the selection days."""
from pathlib import Path
import hashlib,json,sys
import match

def fit(root):
    d=match.DATES[:8]
    rows=[match.read(root,i,'Y') for i in d]
    w={k:match.fit(rows,k) for k in match.ARMS}
    return dict(fit=d,n=sum(len(p['ix']) for p in rows),
        data=[match.digest(root/f'{i:02}.npz') for i in d],
        weights={k:hashlib.sha256(v.astype('<f8').tobytes()).hexdigest()
                  for k,v in w.items() if v is not None})
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(fit(Path(sys.argv[1])),indent=1))
