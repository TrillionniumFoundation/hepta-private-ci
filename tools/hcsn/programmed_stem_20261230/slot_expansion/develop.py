"""Aggregate scores on the seven explicitly labeled development files only."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from slot_expansion import LABELS,consume,parse


def data(folder):
    pins = json.loads((HERE/'DEVELOPMENT_PINS.json').read_bytes())
    for task in LABELS:
        b = (Path(folder)/f'validate_{task}.json').read_bytes()
        if sha256(b).hexdigest()!=pins[task]:
            raise ValueError('not pinned development data')
        raw = b.decode('utf-8-sig','surrogatepass').encode('utf-16-le','surrogatepass').decode('utf-16-le')
        block = json.loads(raw)
        if list(block)!=[task] or len(block[task])!=100:
            raise ValueError('unexpected task')
        for row in block[task]:
            t = ''
            gold = set()
            for part in row['data']:
                v = part['text']
                if 'entity' in part:
                    a,b = len(t)+len(v)-len(v.lstrip()),len(t)+len(v.rstrip())
                    gold.add((part['entity'],a,b))
                t+=v
            yield task,t,gold


def spans(out):
    return {(v['slot'],v['start'],v['end']) for v in out['spans']}


def score(folder):
    table = {k:{t:Counter() for t in (*LABELS,'total')} for k in ('original','lowercase')}
    stored = sha256()
    for task,text,gold in data(folder):
        for mode,cmd in [('original',text),('lowercase',text.lower())]:
            if len(text)!=len(cmd):
                raise ValueError('non-length-preserving lowercasing')
            out = parse(task,cmd)
            if mode=='original':
                if out!=consume(task,text) or out!=consume(task,text,'dict'):
                    raise ValueError('addressed value mismatch')
                stored.update((json.dumps(out,sort_keys=True)+'\n').encode('utf8'))
            pred = spans(out)
            c = Counter(n=1,exact=int(pred==gold and not out['review']),correct=len(pred & gold),
                        gold=len(gold),predicted=len(pred),review=int(bool(out['review'])))
            table[mode][task].update(c)
            table[mode]['total'].update(c)
    for group in table.values():
        for c in group.values():
            c['f1'] = 2*c['correct']/(c['gold']+c['predicted'])
    return dict(authority='DENY_ALL',executed=False,table=table,supplied_intent=True,
                development_only=True,output_sha256=stored.hexdigest())


if __name__=='__main__':
    print(json.dumps(score(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
