"""Causal, typed fact parser and online binding updates. No task numbers or answers."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from time import monotonic

import numpy as np
from .circuit import Memory, N, SIZES, dictionary, table


class Story:
    def __init__(self,transition):
        self.m = Memory(transition)
        self.names = {k:[] for k in ('person','place','thing')}
        self.counter = Counter()

    def intern(self,kind,name):
        words = self.names[kind]
        if name not in words:
            if len(words)==N:
                raise OverflowError('out of address space')
            words.append(name)
        return words.index(name)

    def label(self,kind,index):
        if index is None or index>=len(self.names[kind]):
            return ''
        return self.names[kind][index]

    def visit(self,obj,place):
        if place is None:
            return
        previous = self.m.get('place_of',obj)
        if previous!=place:
            self.m.put('before',previous,obj,place)
            self.m.put('place_of',place,obj)

    def tell(self,line):
        m = self.m
        if a:=re.fullmatch(r'(\w+) (?:went|travelled|traveled|journeyed|moved|walked|ran|returned) (?:back )?to (?:the )?(\w+)',line):
            person,place = self.intern('person',a[1]),self.intern('place',a[2])
            m.put('at',place,person)
            for obj in range(len(self.names['thing'])):
                if m.get('owner',obj)==person:
                    self.visit(obj,m.get('at',person))
            return 'move'
        if a:=re.fullmatch(r'(\w+) (got|took|grabbed|picked up|dropped|left|discarded|put down) (?:the |a )?(\w+)(?: there)?',line):
            person,obj = self.intern('person',a[1]),self.intern('thing',a[3])
            taking = a[2] in ('got','took','grabbed','picked up')
            self.visit(obj,m.get('at',person))
            m.put('owner',person if taking else None,obj)
            return 'acquire' if taking else 'release'
        if a:=re.fullmatch(r'(\w+) (?:gave|handed|passed|transferred) (?:the |a )?(\w+) to (\w+)',line):
            p,q = self.intern('person',a[1]),self.intern('person',a[3])
            obj = self.intern('thing',a[2])
            m.put('owner',q,obj)
            m.put('receiver',q,obj)
            m.put('giver',p,obj)
            m.put('transferred',obj,p,q)
            m.put('to',q,p,obj)
            m.put('from',p,q,obj)
            self.visit(obj,m.get('at',q))
            return 'transfer'
        return 'unparsed_fact'

    def ask(self,line):
        m = self.m
        if a:=re.fullmatch(r'where (?:is|was) (the )?(\w+)(?: before (?:the )?(\w+))?',line):
            if a[3]:
                obj,loc = self.intern('thing',a[2]),self.intern('place',a[3])
                return 'before',self.label('place',m.get('before',obj,loc))
            if a[1] or a[2] in self.names['thing']:
                return 'object',self.label('place',m.get('place_of',self.intern('thing',a[2])))
            return 'person',self.label('place',m.get('at',self.intern('person',a[2])))
        if a:=re.fullmatch(r'what did (\w+) (?:last )?(?:give|pass|hand) to (\w+)',line):
            p,q = self.intern('person',a[1]),self.intern('person',a[2])
            return 'which',self.label('thing',m.get('transferred',p,q))
        if a:=re.fullmatch(r'who did (\w+) (?:last )?(?:give|pass|hand) (?:the )?(\w+) to',line):
            p,obj = self.intern('person',a[1]),self.intern('thing',a[2])
            return 'recipient',self.label('person',m.get('to',p,obj))
        if a:=re.fullmatch(r'who (?:last )?(?:gave|passed|handed) (?:the )?(\w+)(?: to (\w+))?',line):
            obj = self.intern('thing',a[1])
            p = m.get('from',self.intern('person',a[2]),obj) if a[2] else m.get('giver',obj)
            return 'giver',self.label('person',p)
        if a:=re.fullmatch(r'who (?:last )?(?:received|got) (?:the )?(\w+)(?: from (\w+))?',line):
            obj = self.intern('thing',a[1])
            q = m.get('to',self.intern('person',a[2]),obj) if a[2] else m.get('receiver',obj)
            return 'receiver',self.label('person',q)
        return 'unparsed_question',''


def stream(data,transition):
    start = monotonic()
    answers = []
    total = Counter()
    peak = 0
    for lines in data:
        agent = Story(transition)
        overflow = False
        for sentence in lines:
            if not isinstance(sentence,str) or sentence[-1] not in '.?':
                raise ValueError('input format')
            text = ' '.join(sentence[:-1].casefold().split())
            try:
                if overflow:
                    raise OverflowError
                if sentence.endswith('?'):
                    kind,answer = agent.ask(text)
                    answers.append(answer)
                    total['abstentions'] += int(not answer)
                else:
                    kind = agent.tell(text)
                total[kind] += 1
            except OverflowError:
                overflow = True
                if sentence.endswith('?'):
                    answers.append('')
                    total['abstentions'] += 1
                total['over_capacity'] += 1
        total.update(dict(writes=agent.m.count,refused=agent.m.refused,changed=agent.m.changed))
        peak = max(peak,sum(f.size for f in agent.m.fields.values()))
    return answers,dict(seconds=monotonic()-start,peak_active_parameters=peak,**total)


def run(weights,file,dest):
    data = json.loads(file.read_bytes())
    dest.mkdir(exist_ok=False,parents=True)
    tables = {'direct':dictionary()}
    for size in SIZES:
        with np.load(weights/(size+'.npz'),allow_pickle=False) as arr:
            for key in ('main','slow','compact_equal','reset'):
                tables[size+'_'+key] = table(arr[key])
    meta = {}
    for name,t in tables.items():
        answers,meta[name] = stream(data,t)
        (dest/(name+'.json')).write_text(json.dumps(answers)+'\n')
    (dest/'summary.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(json.dumps(meta['1B_main']),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for param in ('weights','stories','out'):
        parser.add_argument(param,type=Path)
    args = parser.parse_args()
    run(args.weights,args.stories,args.out)
