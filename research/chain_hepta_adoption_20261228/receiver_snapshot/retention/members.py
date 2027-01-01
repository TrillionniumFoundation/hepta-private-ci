"""Six-member catalog on successive full-precision containers with different readouts."""
from pathlib import Path
from contextlib import closing
import sys, json, subprocess, sqlite3
sys.path.insert(0,str(Path(__file__).resolve().parent))
from catalog import connect,publish,read,stats,reclaim,identity,sha,check

PINS=['28568556944426acc384e493bc1a4d3f183523f2aacf5ce03ab6eafee2dbe807',
      'b5ef9bffe86b2807268c58a0fed97b3057c41ff7c8865a2dd43a9603cc6ca16f',
      'b9c4345f2e725345cc86a91bc0e2df8ad78967497a26c58be4adf24698b06073']
SIZE=926984
HEAD=(456+1)*19*8
BLOCK=16384
legacy=[BLOCK*n for n in (10,9,10,9,10)]
layouts={'original':legacy,'shifted':legacy[:4]+[legacy[4]+5552],
    'separate':[11*BLOCK]*4+[SIZE-HEAD-44*BLOCK]}

def plan(raw,lengths):
    parts=[];offset=0
    for i,n in enumerate(lengths+[SIZE-sum(lengths)]):
        check(3<=(n+BLOCK-1)//BLOCK<=11,'piece count per member')
        parts.append(dict(index=i,length=n,offset=offset,sha256=sha(raw[offset:offset+n])))
        offset+=n
    check(offset==SIZE,'full')
    return dict(size=offset,frame=sha(raw),parts=parts)

def exact(db,g,payload):
    got=read(db)
    check(got[0]==g and got[2]==payload,'active bytes')

def run(folder,name,ls,raw):
    dbpath=folder/(name+'.sqlite')
    plans=[plan(z,ls)for z in raw]
    check(len({p['sha256']for t in plans for p in t['parts']})==8,'five shared, three unique')
    snapshots=[]
    with closing(connect(dbpath,True))as db,closing(connect(dbpath))as held:
        for i,index in enumerate([0,1,2,1,2,0,2]):
            p=plans[index]
            supplied=(i in (0,1,2,5))
            rows=publish(db,i,p,'activate-'+str(i),raw[index] if supplied else None)
            check(rows==(i+1,True),'receipt')
            exact(db,i+1,raw[index])
            if i==0:
                held.execute('BEGIN')
                groups=[read(held,0)]
            if i==2:
                groups.append(read(held,1))
                check(db.execute('SELECT count(*) FROM frames WHERE plan=?',(identity(plans[0]),)).fetchone()[0]==0,'expired')
                check(publish(db,0,plans[0],'activate-0')==(1,False),'replay recalled')
                exact(db,3,raw[2])
            if i==4:
                groups.append(read(held,2))
                check({(g,r)for g,r,b in groups}=={(1,identity(plans[0]))},'reader pinned')
                check(b''.join(b for g,r,b in groups)==raw[0],'old frame bytes')
                held.commit()
                exact(held,5,raw[2])
            if i:
                prev=[0,1,2,1,2,0][i-1]
                got=read(db,rollback=True)
                check(got==(i,identity(plans[prev]),raw[prev]),'rollback frame')
            s=stats(db)
            check(s['payload_bytes']==SIZE+(SIZE-sum(ls) if i else 0),'unique bytes')
            snapshots.append(s)
        check(len(snapshots)==7,'sequence')
    with closing(connect(dbpath)) as db:
        exact(db,7,raw[2])
        clean=reclaim(db)
        exact(db,7,raw[2])
    exported=subprocess.check_output([sys.executable,'-ISBO',__file__,'--reopen',str(dbpath)])
    check(exported==raw[2],'read only process')
    with (folder/(name+'.bin')).open('xb') as f:f.write(exported)
    return dict(name=name,active=[0,1,2,1,2,0,2],readback=sha(exported),pinned=sha(b''.join(b for g,r,b in groups)),
                counts=[(p['length']+BLOCK-1)//BLOCK for p in plans[0]['parts']],lengths=[p['length']for p in plans[0]['parts']],
                history=snapshots,after_release=clean)

def main(src,dest):
    raw=[(src/(n+'.bin')).read_bytes()for n in ['fp16','fp32','fp64']]
    check([sha(z)for z in raw]==PINS and {len(z)for z in raw}=={SIZE},'sources')
    check(len({z[:-HEAD]for z in raw})==1,'fixed prefix')
    return dict(version=sqlite3.sqlite_version,frames=PINS,items=[run(dest,k,l,raw)for k,l in layouts.items()])

if __name__=='__main__':
    if sys.argv[1]=='--reopen':
        uri=Path(sys.argv[2]).resolve().as_uri()+'?mode=ro'
        with closing(sqlite3.connect(uri,uri=True,isolation_level=None)) as db:
            sys.stdout.buffer.write(read(db)[2])
    else:
        print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),separators=(',',':')))
