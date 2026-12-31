"""Retrospective agreement diagnostic. Never used as the authority to confirm a number."""
from collections import Counter
from pathlib import Path
import json

VOCAB=set('zero one two three four five six seven eight nine'.split())


def parse(text):
    parts=text.split()
    if not (2<=len(parts)<=5 and parts[0]=='wait' and set(parts[1:])<=VOCAB):return None
    return parts[1:]


def tabulate(rows,texts):
    report={}
    for task,voice in [('clean',a) for a in ['manual','page','flow_sum','stock','compact']]+[
            (t,'manual') for t in ['tight','slow','noise','status','cancel']]:
        picks=[i for i,x in enumerate(rows) if x[0]==task and x[1]==voice]
        if task=='status':picks=[i for i in picks if rows[i][2].startswith('wait ')]
        result={}
        for modes in [('vosk',),('wide',),('full',),('vosk','wide'),('vosk','full','wide')]:
            n=[0,0,0]
            for i in picks:
                decoded=[parse(texts[m][i]) for m in modes]
                if not decoded[0] or any(u!=decoded[0] for u in decoded):n[2]+=1
                elif rows[i][2].split()==['wait']+decoded[0]:n[0]+=1
                else:n[1]+=1
            result['+'.join(modes)]=n
        report[task+'/'+voice]=result
    return report


if __name__=='__main__':
    d=Path(__file__).resolve().parent
    print(json.dumps(tabulate(json.loads((d/'SIGNALS.json').read_bytes()),
            json.loads((d/'TEXTS.json').read_bytes())),sort_keys=True,indent=1))
