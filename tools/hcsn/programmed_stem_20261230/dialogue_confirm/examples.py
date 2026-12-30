"""A hand-written example of indirect dependence on a forged suggestion."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dialogue_confirm.model import inspect
from context_transfer.model import need


def example():
    prompt='Try "{}" in Riverton at 6 pm. Shall I book a table?'
    answer='Yes, Cedar Hall at 6 pm.'
    ready=[]
    for name in ('Cedar Hall','Blue Fern'):
        h=(('USER','I want a restaurant in Riverton.'),('SYSTEM',prompt.format(name)))
        out=inspect(h,answer)
        ready.append(out['complete'])
        need(not out['confirmed'] and not out['executed'] and out['authority']=='DENY_ALL')
        need(all(not p or p[0]!=1 for p in out['rows']))
    need(ready==[True,False])
    return ready


if __name__=='__main__':
    print('same user text, different completeness',example())
