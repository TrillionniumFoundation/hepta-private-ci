"""Independent disclosed artificial exercise only. Does not read any external corpus."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def build():
    stamp=['00:00','00:00','23:59','18:20','09:40','16:12','07:08','22:45','06:07','19:00','02:45','12:30']
    base=dict(intent='set',reply='accept',correct=False,commit=True)
    labels=[]
    policy=[]
    for i in range(72):
        t=stamp[i//6]
        row=dict(base,time=t)
        role=i%6
        if role==1:
            row.update(reply='reject',commit=False)
        elif role==2:
            row.update(intent='query',time=None,reply=None,commit=False)
        elif role==3:
            row.update(intent='other',time=None,reply=None,commit=False)
        elif role==4:
            row.update(intent=None,time=None,reply=None,commit=False)
        elif role==5:
            row.update(time='03:21',reply='reject',correct=True,commit=False)
        labels.append(dict(history=[],utterance='Synthetic control %02d'%i,expected=row))
        x=dict(row)
        if i in {30,36,42}:
            x.update(commit=False,reply=None)
        if i in {48,54}:
            x.update(time='00:00')
        if i==60:
            x.update(correct=True)
        if i==66:
            x.update(reply='reject')
        if i in {1,7,13}:
            x.update(reply='accept',commit=True)
        if i==19:
            x.update(commit='true')
        if i==25:
            x.update(time='24:00')
        policy.append(x)
    return labels,policy


def write(folder):
    folder.mkdir(mode=0o700)
    labels,policy=build()
    def line(x):
        return (json.dumps(x,separators=(',',':'),sort_keys=True)+'\n').encode()
    for name,raw in [('reference.jsonl',b''.join(map(line,labels))),('policy.json',line(policy)),
                     ('perfect.json',line([item['expected'] for item in labels]))]:
        with (folder/name).open('xb') as dest:
            dest.write(raw)
        print(sha256(raw).hexdigest(),name)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    write(p.parse_args().folder)
