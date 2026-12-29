"""Read closed local trial copies without updating or exporting their contents."""
import sqlite3, json, sys
from hashlib import sha256
from pathlib import Path

def must(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(b):
    return sha256(b).hexdigest()


def regular(p):
    must(p.resolve()==p and p.is_file() and p.stat().st_size<4_000_000,'input')
    return p.read_bytes()


def disk_review(trials,private):
    trial_bytes=regular(trials/'TRIAL.json')

    trial=json.loads(trial_bytes)
    must(set(trial['models'])=={'0.1B','0.5B','1B'},'closed model set')
    sizes={}
    def read_state(which):
        must(which.resolve()==which and which.is_file() and not (Path(str(which)+'-journal')).exists(),'settled database')
        db=sqlite3.connect(which.as_uri()+'?mode=ro&immutable=1',uri=True)
        try:
            must(db.execute('pragma integrity_check').fetchone()==('ok',),'sqlite integrity')
            current=db.execute("SELECT epoch FROM selected WHERE singleton=1").fetchone()[0]
            ledger=db.execute("SELECT epoch,generation,owner,purpose,prior,receipt FROM decisions ORDER BY epoch").fetchall()
            return current,ledger
        finally:db.close()
    for tag,model in trial['models'].items():
        case=trials/tag
        db=case/'owner.sqlite3'
        pointer,rows=read_state(db)
        must(pointer==3 and len(rows)==3,'final pointer')
        broken,ledger=read_state(case/'invalid-copy/owner.sqlite3')
        must(broken==1 and ledger==rows,'corruption control')
        before='0'*64
        for i,record in enumerate(rows):
            ep,g,receipt=model['decisions'][i]
            must(record==(ep,g,'observer',['baseline','trial','revoke'][i],before,receipt),'durable chain')
            before=receipt
        versions=json.loads(regular(case/'versions.json'))
        must(versions==model['versions'] and set(versions)=={'1','2'},'catalogue')
        sizes[tag]={}
        for g in ('1','2'):
            local=case/('g'+g)
            name=versions[g]['head']
            head=regular(local/'head.bin')
            must(len(head)==81920 and sha(head)==name and sha(regular(private/tag/'head.bin'))==versions['1']['head'],'physical head')
            must(regular(case/'stream.bin').hex()==versions[g]['physical'],'parent stream')
            jb=regular(local/'journal')
            wb=regular(local/'witness')
            must(jb.startswith(b'HPTACJ03') and len(wb)>0,'journal evidence')
            sizes[tag][g]={'journal_bytes':len(jb),'witness_bytes':len(wb)}
        must(regular(case/'g1/head.bin')[2048:]==regular(case/'g2/head.bin')[2048:],'other rows')
    return dict(mode='read-only-after-close',integrity_check_count=6,trial_ledger_pointers=[3,3,3],negative_control_pointers=[1,1,1],generation_one_selected=True,
        versions_and_hashes_verified=True,byte_counts=sizes)


if __name__=='__main__':
    result=disk_review(*[Path(x).absolute() for x in sys.argv[1:]])
    print(json.dumps(result,sort_keys=True,indent=2))
