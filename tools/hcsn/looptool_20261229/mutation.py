"""Private temporary six-graph edit checks. Emits only aggregate counts and hashes."""
import argparse
import gc
import json
from pathlib import Path
import resource
from tempfile import TemporaryDirectory

from ..sixgraphs_20261229.panel import NAMES,panel,direct,bind
from ..sixgraphs_20261229.recurrent import rollout
from .bank import tag,check,MASK
from .session import Session,initialize


def test(directory,kit,mq,pq):
    db,keys,queries,order=panel(mq,pq)
    path=directory/'user.db'
    def fact(k):
        s,r=k
        return [NAMES[(s>>29)-1],'Q'+str(s&MASK),'P'+str(r),'Q'+str(db[k]&MASK)]
    start=initialize(path,dict(namespaces=list(NAMES),facts=[fact(k) for k in keys]))
    with Session(path) as s:
        fresh=direct(db,queries)
        y,_=s.bank.rollout(queries,seed=290732)
        check(y==fresh,'initial reload')
        checkpoints=[start['active_sha256']]
        changed={}
        selected=[]
        target=MASK
        for i,name in enumerate(NAMES,1):
            root,rels=next(q for q in order[name] if (q[0],q[1][0]) in db)
            key=(root,rels[0])
            new=tag(i,target)
            check(db[key]!=new,'test target present')
            edited=s.apply([['replace',name,'Q'+str(root&MASK),'P'+str(rels[0]),'Q'+str(target)]],i-1)
            check(edited['writes']['output_fields']==64 and edited['writes']['drive_fields']==0,
                  'local replacement')
            db[key]=new
            actual,_=s.bank.rollout(queries,seed=290732)
            check(actual==direct(db,queries),'updated paths')
            affected=[u for u,(old,obs) in enumerate(zip(y,actual)) if old!=obs]
            check(affected and all(queries[j][0]>>29==i for j in affected),'cross-namespace effect')
            changed[name]=dict(affected=len(affected),outside=0,digest=bind(actual))
            checkpoints.append(edited['active_sha256'])
            selected.append((root,rels))
            y=actual
        now=s.apply([['add',NAMES[0],'Q'+str(MASK),'P65535','Q11']],6)
        check(now['writes']['drive_fields']==49,'insert')
        db[tag(1,MASK),65535]=tag(1,11)
        selected.append((tag(1,MASK),(65535,)))
        mdl=s.bank.physical(kit,seed=290732)
        updated=mdl.digest()
        dense,report=rollout(mdl,selected,False,batch=32)
        check(dense==direct(db,selected)==s.bank.rollout(selected,seed=290732)[0],'edited dense')
        del mdl
        gc.collect()
        restored=s.apply([['delete',NAMES[0],'Q'+str(MASK),'P65535']],7)
        check(restored['active_sha256']==checkpoints[-1],'deleted slot')
        check(s.undo(8)['active_sha256']==now['active_sha256'],'deletion rollback')
        for revision,expected in enumerate(reversed(checkpoints),9):
            check(s.undo(revision)['active_sha256']==expected,'prior snapshot')
        check(s.bank.rollout(queries,seed=290732)[0]==fresh,'overall restoration')
    with Session(path) as s:
        check(s.status()['active_sha256']==start['active_sha256'],'reopened')
        return dict(keys=len(keys),queries=len(queries),initial=start['active_sha256'],
                    namespaces=changed,updated_dense=updated,dense_tests=len(selected),
                    dense_attempts=report['attempts'],insert_delete_exact=True,rollback=True,
                    restored_revision=s.status()['revision'],restored_paths=bind(fresh),
                    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for field in ('kit','mq','pq'):
        cli.add_argument(field,type=Path)
    with TemporaryDirectory() as temp:
        print(json.dumps(test(Path(temp),**vars(cli.parse_args())),sort_keys=True,indent=2))
