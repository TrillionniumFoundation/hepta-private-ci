from pathlib import Path
import sys,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_runner as r
def examine(source,path,seal):
    meta=path/'seal.json'
    assert r.file(meta)==seal
    m=json.loads(meta.read_bytes())
    assert m['split']=='dev' and m['scripts']==r.sources() and m['predictions']==r.file(path/'predictions.jsonl')
    all_items=r.facts.load(source)
    attempts=Counter()
    swaps=Counter()
    missing=Counter()
    extra=Counter()
    with (path/'predictions.jsonl').open() as f:
        for c,d in zip(all_items[:600],map(json.loads,f),strict=True):
            head,path0=r.baseline(c)
            for row in d['english']:
                v=row['parse']
                if not v:attempts['reject']+=1;continue
                if v[0]!=head:attempts['start_error']+=1;continue
                guess=tuple(v[1])
                if path0==guess:attempts['right_path']+=1;continue
                a=0
                while a<min(len(path0),len(guess)) and path0[a]==guess[a]:a+=1
                key=(path0[a] if a<len(path0) else '-')+' -> '+(guess[a] if a<len(guess) else '-')
                if guess==path0[:len(guess)]:attempts['prefix']+=1;missing[path0[-1]]+=1
                elif path0==guess[:len(path0)]:attempts['overrun']+=1;extra[guess[-1]]+=1
                else:attempts['branch']+=1
                swaps[key]+=1
    return dict(cases=attempts,transitions=swaps.most_common(16),short=missing,long=extra)
if __name__=='__main__':print(json.dumps(examine(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),indent=1))
