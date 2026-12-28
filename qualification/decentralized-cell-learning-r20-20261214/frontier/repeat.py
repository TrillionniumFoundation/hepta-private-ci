"""Second solve on the committed prefix masks, comparing decisions, supports and every patch word."""
from separate import *

def compare(a):
    H,d=cached(a.work)
    parent,teacher,*_=inputs(a.archive,a.index)
    results={}
    for mode in ('check','select','protected'):
        row=attempt(H,d,teacher,parent,mode)
        row.pop('cpu_seconds')
        results[mode]=row
    return results

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=parser().parse_args()
    second=compare(a)
    if a.verify:
        first=json.loads((HERE/'separation.json').read_text())
        for key,row in second.items():
            first[key].pop('cpu_seconds')
            assert first[key]==row
        print('verified repeat calculation of both development controls and protected solution')
    else:print(json.dumps(second,sort_keys=True,separators=(',',':')))
