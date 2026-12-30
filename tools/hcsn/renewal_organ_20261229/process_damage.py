"""Partition disagreements on the training grid. Retain only aggregate identities."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_diagnose import *
from collections import Counter
def run(path):
    b=path.read_bytes()
    require(digest(b)==TRAIN)
    parent,p,engine=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    cells=[Tracker(p,engine,variant(parent,m))for m in (0,24,63)]
    result={}
    for z in map(json.loads,b.splitlines()):
        para=tuple(z['sentence_texts'])
        for name,labels in zip(z['participants'],z['states']):
            evidence=p.extract(para,name)
            seed,simple,chosen=[a.track(para,name)for a in cells]
            hit=[j for j,e in enumerate(evidence)if e and not e[0]]
            for t,(item,y)in enumerate(zip(evidence,labels[1:])):
                x=norm(y)
                left=[j for j in hit if j<t]
                right=[j for j in hit if j>t]
                prev=evidence[left[-1]]if left else None
                new=chosen[t+1]
                if new==simple[t+1]:continue
                stage=('old' if left else 'start')+('_later'if right else '_end')
                if item:
                    kind='pron' if item[0] else 'alt' if item[2]else'mention'
                elif prev:
                    kind='explicit' if prev[1]else'previous'
                else:kind='pre'
                age=0 if not left else min(3,t-left[-1])
                key=(kind,stage,typ(new),age)
                for group in ('all',kind,'.'.join(map(str,key))):
                    a=result.setdefault(group,Counter())
                    a['n']+=1;a['simple']+=x==simple[t+1];a['chosen']+=x==new
                    a[typ(x)]+=1
    return dict(source=digest(Path(__file__).read_bytes()),training=TRAIN,groups=result)
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
