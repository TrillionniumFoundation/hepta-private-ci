"""Preflight only visible text and local IDs. Any access to train frames waits for the model lock."""
from collections import Counter
from hashlib import sha1,sha256
from pathlib import Path
from urllib.request import Request,build_opener
from http.client import IncompleteRead
import json,gzip,time,sys,zlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from context_transfer.source import Static
from context_transfer.model import need,key
from context_transfer.run import encoded
from dialogue_ground import old as O,check as C,transfer as U,source as A

PRIOR='289da8ccd861c8bc5a7143f34e054fdbd6cd0544515ce123e51872902abe97ca'
FILES=('overlap.py','TRAIN.json','PRELOCK_ZH.md')


def save(name,collect,**data):
    p=ROOT/(name+'.json')
    raw=encoded(dict(data,authority='DENY_ALL',executed=False))
    if collect and not p.exists():
        with p.open('xb') as file:
            file.write(raw)
    need(p.read_bytes()==raw)
    h=sha256(raw).hexdigest()
    print(name,len(raw),h,flush=True)
    return h


def digest(name):
    return sha256((ROOT/name).read_bytes()).hexdigest()


def manifest():
    data=json.loads((ROOT/'TRAIN.json').read_bytes())
    need(data['origin']==A.ORIGIN and data['ref']==A.REV)
    names=[A.FOLDER+'train/dialogues_%03d.json'%i for i in range(1,18)]
    need([row[0] for row in data['files']]==names)
    return data['files']


def verify(pin):
    C.verify()
    need(C.HOLD==PRIOR)
    d=save('PRELOCK',pin is None,base=PRIOR,
           sha256={k:digest(k) for k in FILES})
    need(pin is None or pin==d)
    return d


def read(item):
    need(item in manifest())
    name,n,blob=item
    need(0<n<=12000000)
    for retry in range(4):
        try:
            req=Request(A.BASE+name,headers={'Accept-Encoding':'gzip'})
            with build_opener(Static).open(req,timeout=75) as resp:
                need(resp.status==200 and resp.geturl()==A.BASE+name)
                enc=resp.headers.get('Content-Encoding','identity')
                if enc=='gzip':
                    with gzip.GzipFile(fileobj=resp) as plain:
                        raw=plain.read(n+1)
                else:
                    need(enc=='identity')
                    raw=resp.read(n+1)
                if len(raw)!=n:
                    raise OSError('incomplete public shard')
            need(sha1(b'blob %d\0'%n+raw).hexdigest()==blob)
            return raw
        except (OSError,IncompleteRead,EOFError):
            if retry==3:
                raise
            time.sleep(1+retry)


def previous(bank):
    sgd,old=U.inventory(bank)
    multi=set()
    words=set()
    ids=set()
    controls={'test':[],'dev':[]}
    archive=json.loads((A.HERE/'HOLDOUT_SPLIT.json').read_bytes())['files']
    for part,path,h,items in A.public():
        need(archive[path]==h)
        if part=='schema':
            continue
        for d in items:
            records=U.annotate(d)
            marker=O.S.signature(records)
            words.update(O.S.digest(key(x)) for r,x,_ in records)
            ident=d['dialogue_id']
            if ident not in ids and marker not in sgd and marker not in multi:
                controls[part].append(records)
            ids.add(ident)
            multi.add(marker)
    return (sgd,old,multi,words,ids,controls)


def overlap(bank,pin,collect=False):
    verify(pin)
    sgd,swords,multi,mwords,known,controls=previous(bank)
    previous_words=swords|mwords
    all_ids=set()
    signatures=set()
    checkpoints=[]
    accepted=set()
    inventory=Counter()
    terms=Counter()
    files={}
    mask=sha256()
    for item in manifest():
        raw=read(item)
        files[item[0]]=sha256(raw).hexdigest()
        checkpoints.append(zlib.compress(raw,1))
        for row in json.loads(raw):
            inventory['input']+=1
            ident=row['dialogue_id']
            phrase=[(r['speaker'],r['utterance'],None) for r in row['turns']]
            fingerprint=O.S.signature(phrase)
            found=False
            for label,match in [('previous_id',ident in known),('train_id',ident in all_ids),
                                ('sgd_text',fingerprint in sgd),('multi_text',fingerprint in multi),
                                ('train_text',fingerprint in signatures)]:
                inventory[label]+=int(match)
                found=found or match
            all_ids.add(ident)
            signatures.add(fingerprint)
            mask.update(encoded((fingerprint,not found)))
            if found:
                inventory['removed']+=1
                continue
            inventory['kept']+=1
            accepted.add(inventory['input']-1)
            overlap_roles=set()
            for role,text,_ in phrase:
                need(role in ('USER','SYSTEM'))
                k=O.S.digest(key(text))
                terms[role]+=1
                terms[role+'_sgd']+=int(k in swords)
                terms[role+'_multi']+=int(k in mwords)
                terms[role+'_any']+=int(k in previous_words)
                if k in previous_words:
                    overlap_roles.add(role)
            inventory['user_overlap']+=int('USER' in overlap_roles)
            inventory['system_overlap']+=int('SYSTEM' in overlap_roles)
            inventory['all_fresh']+=int(not overlap_roles)
        print('checked',len(checkpoints),flush=True)
    need(len(accepted)==inventory['kept'] and len(accepted)+inventory['removed']==inventory['input'])
    verify(pin)
    h=save('OVERLAP',collect,pre=pin,counts=inventory,terms=terms,
           earlier=dict(sgd=len(bank),sgd_unique=len(sgd),multi_unique=len(multi),multi_ids=len(known),
                        sgd_terms=len(swords),multi_terms=len(mwords),union_terms=len(previous_words)),
           files=files,mask=mask.hexdigest())
    return dict(receipt=h,controls=controls,sgd_terms=swords,prior=previous_words,
                checkpoints=checkpoints,accepted=accepted)
