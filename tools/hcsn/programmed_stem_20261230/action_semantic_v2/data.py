"""A thin adapter to the retained static UI representation; no outputs in inputs."""
import sys,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
HISTORY=HERE.parent/"action_history"
sys.path.insert(0,str(HISTORY))
from partition import episodes,pack,field,digest,check,SHA
from reader import observe,tokens,within,Input,Object

def dev(request):
    return int(digest(pack(tokens(request)))[:2],16)%5<3

def rows(path,dev_only=False):
    for g in episodes(path):
        masks=set()
        for t,row in g:
            request=field(row,'instruction')
            flag=dev(request)
            masks.add(flag)
            if dev_only and not flag:continue
            x=observe(row)
            yield x,flag,row,t
        check(len(masks)==1,'same task across domains')

def label(row):
    s=field(row,'assistant')
    record=json.loads(s[s.index('{'):])
    tag=re.split(r'[./:]',record['name'].casefold())[-1]
    params=record['parameters']
    if tag in ('click','tap','single_click'):
        pt=(params['x'],params['y'])
        check(all(type(v) is int for v in pt),'coordinate')
        return pt
    check(tag.startswith('long_') or not ({'x','y'}&set(params)),'unknown positioned action')
    return None
