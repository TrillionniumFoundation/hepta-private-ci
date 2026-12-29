"""Only approved public object inventories are eligible; the reserve is never fetched."""
from pathlib import Path
from collections import defaultdict, Counter
import hashlib
import json
import sys

HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/'causal_operand_final_20261229'
sys.path.insert(0,str(PREVIOUS))
from history import load,save,check,cached,pack,unpack,prior_contexts,masked,register,references
from corpus import similarity

OWNER='TrillionniumFoundation'
ARMS=('HeptaKernel','Trillionnium-Chain')
HOLD='HeptaBao'


def select():
    earlier=[r for v in load(HERE/'older.json').values() for r in v]
    previous_sha={r[1] for r in earlier}
    previous_name={r[0] for r in earlier}
    check(len(previous_sha)==928 and len(previous_name)==870,'historical inventory')
    trees=load(HERE/'trees.json')
    check(set(trees)==set(ARMS)|{HOLD},'program set')
    owners=defaultdict(set)
    for repo,d in trees.items():
        check(d['visibility']=='public','visibility')
        for path,blob,n in d['files']:
            check(path.startswith(d['prefix']+'/') and path.endswith('.hepta') and '..' not in path,'source')
            owners[blob].add(repo)
    groups={}
    for repo,d in trees.items():
        unique={}
        status={}
        for path,blob,size in d['files']:
            if size<=65536:
                reason='small'
            elif path in previous_name or blob in previous_sha:
                reason='previous'
            elif len(owners[blob])>1:
                reason='shared'
            elif blob in unique:
                reason='duplicate'
            else:
                reason='eligible'
                unique[blob]=[path,blob,size]
            status[path]=reason
        order=sorted(unique)
        if repo==HOLD:
            check(len(order)==14,'reserve')
            chosen=[]
        else:
            check(len(order)>=64,'insufficient inventory')
            chosen=sorted(unique[b] for b in order[:64])
        groups[repo]=dict(commit=d['commit'],branch=d['branch'],visibility=d['visibility'],
                          status=dict(Counter(status.values())),files=chosen,
                          untouched=len(order)-len(chosen))
    return groups


def prior_records():
    records=references()
    panel=load(PREVIOUS/'data/events.json')
    check(list(panel)==[r[0] for r in register()['files']],'previous final')
    records.update({'final/'+k:masked(v) for k,v in panel.items() if v and len(v)>=8})
    return records


def process(raw,out):
    groups=select()
    check(load(HERE/'selection.json')==groups,'inventory')
    out.mkdir(exist_ok=False)
    for name in ARMS:
        rows={}
        side=[]
        for path,b,n in groups[name]['files']:
            stream,x=cached(raw,path,b,n)
            rows[path]=stream
            side.extend(x)
        save(out/(name+'.json'),rows)
        pack(out/(name+'.npz'),side)


def sources(path,repo):
    panel=load(path/(repo+'.json'))
    check(repo in ARMS and list(panel)==[r[0] for r in select()[repo]['files']],'target order')
    valid={k:r for k,r in panel.items() if r}
    yield from zip(valid,unpack(path/(repo+'.npz'),valid),strict=True)


if __name__=='__main__':
    save(HERE/'selection.json',select())
