"""Run inside the isolated family. Consume plain question text, no IDs or precomputed answers."""
from pathlib import Path
from collections import Counter
import sys,base64,json
sys.path.insert(0,str(Path('engine/modal_family').resolve()))
from speak import Speaker,sha,pack,parse,open_image,First,Second
from modal_child.receiver import READERS
def verify(t,q,msg):
    name=t.get('answer')
    if t.get('media_status')!='checked':
        assert 'media' not in t and 'link' not in t
        return None
    m=t['media']
    assert m['external_actions']==0 and m['authority']=='DENY_ALL'
    raw={k:base64.b64decode(v['base64'],validate=True) for k,v in m['tracks'].items()}
    assert all(sha(v)==m['tracks'][k]['sha256'] and len(v)==m['tracks'][k]['bytes'] for k,v in raw.items())
    assert {reader(raw[k]) for k,reader in READERS.items()}=={name}
    assert Second.digest(raw)==m['digest']
    assert t['output']==msg and t['link']==sha(pack([t['state'],t['lane'],q,name,t['relations'],
             msg,m['head'],m['digest']]))
    return m['digest']
def sweep():
    q=parse(sys.stdin.buffer.read(1<<23))
    data=Path('model.json').read_bytes()
    assert sha(data)==sys.argv[1]
    log=[]
    count=Counter()
    names={}
    with open_image(Path('deps').resolve(),data) as c:
        family=Speaker(c)
        for idx,s in enumerate(q):
            result=[]
            for version in ('v1','v2'):
                t=family.dispatch(pack(dict(op='spell',lane='parent',text=s,output=version)))
                assert t['authority']=='DENY_ALL' and t['external_actions']==0 and t['status'] in ('declined','hypothesis')
                if version=='v1':a=t['answer']
                else:assert t['answer']==a
                digest=verify(t,s,version)
                result.append(digest)
                count[version+'_'+t.get('media_status',t['status'])]+=1
                if digest:
                    count[version+'_bytes']+=sum(v['bytes'] for v in t['media']['tracks'].values())
                    count[version+'_symbols']+=len(a)
            if result[0]:assert result[0]==result[1]
            if a:
                assert result[1] and names.setdefault(a,result)==result
            log.append([a,*result])
            if (idx+1)%250==0: print(idx+1,flush=True,file=sys.stderr)
    meta=dict(input=sha(pack(q)),image=sha(data),stream=sha(pack(log)),counts=count,
              unique=len(names),old_unique=sum(x[0]!=None for x in names.values()))
    sys.stdout.buffer.write(pack(dict(meta=meta,log=log)))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    sweep()
