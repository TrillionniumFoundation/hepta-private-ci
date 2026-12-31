"""Development data previously observed during the first image experiment."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fixtures import render,LANGS,content
from enhance import Reader


def run():
    head=Reader()
    result={}
    for variant in ('novel','reduced'):
        bylang={}
        for j,lang in enumerate(LANGS):
            sums={name:Counter() for name in ('small','large','edited')}
            for i in range(24):
                t=content(3250+i)
                for m,mode in enumerate(('across','below')):
                    x=render(t,lang,60700+100*i+10*j+m,mode,fresh=True,reduced=variant=='reduced')
                    for name,shrink in [('small',True),('large',False),('edited',None)]:
                        v,_=head.one(x,shrink=shrink,edited=shrink is None)
                        sums[name]['correct' if v==t else 'wrong' if v else 'refused']+=1
            bylang[lang]=sums
        result[variant]=bylang
    return result


if __name__=='__main__':
    import json
    print(json.dumps(run(),sort_keys=True,indent=1))
