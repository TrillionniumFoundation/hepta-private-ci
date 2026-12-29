"""Process-level checks for a separate disposable store."""
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic,sleep

from .field import query,require,EMPTY
from .store import Store


def faults(work,engine,model,models,edits,kind):
    path = work/(kind+'-faults')
    def reopened():
        return Store(path,engine,model)
    reopened().initialize()

    def start(w,phase,i,who,rev,k,v):
        args = list(map(str,[models,edits,path,w,kind,phase,i,who,rev,k,v]))
        return subprocess.Popen([sys.executable,'-B','-m',__package__+'.worker',*args],
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)

    def contend(pair):
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            folder = Path(tmp)
            ps = [start(folder,'race',i,*event) for i,event in enumerate(pair)]
            try:
                limit = monotonic()+60
                while not all((folder/('ready'+str(i))).exists() for i in range(2)):
                    if monotonic()>limit or any(p.poll() is not None for p in ps):
                        raise RuntimeError('barrier failure')
                    sleep(.01)
            finally:
                (folder/'begin').touch()
            result = []
            for p in ps:
                out,err = p.communicate(timeout=60)
                require(p.returncode==0,'writer '+err)
                result.append(out.split()[0])
            return result

    raced = contend([(0,0,0,7),(0,0,0,14)])
    code = query(0,model.lexicon)
    first = (7,14)[raced.index('committed')]
    require(sorted(raced)==['committed','stale'] and
            reopened().lookup(code,0)==(1,1,first),'writer CAS')
    independent = contend([(0,1,0,9),(1,0,0,3)])
    require(independent==['committed','committed'] and
            reopened().lookup(code)==(3,('conflict',None)) and
            reopened().lookup(code,0)==(3,2,9) and reopened().lookup(code,1)==(3,1,3),
            'source isolation')
    sequence = []
    rev,old = 0,EMPTY
    addr = query(1,model.lexicon)
    for i,stage in enumerate(['partial','staged','replaced','durable']):
        new = 7+i
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            p = start(Path(tmp),stage,0,2,rev,1,new)
            out,err = p.communicate(timeout=60)
            require(p.returncode==81,'interruption '+out+err)
        saved = stage in ('replaced','durable')
        recover = reopened()
        observed = recover.lookup(addr,2)
        count = int(saved)
        require(observed==(3+rev+count,rev+count,new if saved else old) and
                recover.recoveries==1-count and not recover.stage.exists(),'recovery')
        try:
            recover.apply(2,2,rev,addr,'put',new)
        except ValueError as exc:
            require(saved and str(exc)=='stale revision or generation overflow','unexpected refusal')
        else:
            require(not saved,'duplicate commit')
        rev,old = rev+1,new
        require(reopened().lookup(addr,2)==(3+rev,rev,old) and
                reopened().lookup(code)==(3+rev,('conflict',None)),'retry')
        sequence.append(dict(crash=stage,observed=observed,committed_before_retry=saved,
                             orphan_removed=recover.recoveries))
    x = reopened()
    body = x.current.read_bytes()
    damaged = bytearray(body)
    damaged[-34] ^= 1
    x.current.write_bytes(damaged)
    try:
        reopened().lookup(addr)
    except ValueError as exc:
        require(str(exc)=='snapshot checksum','corruption')
    else:
        raise AssertionError('bad snapshot accepted')
    finally:
        x.current.write_bytes(body)
    require(reopened().lookup(addr,2)==(7,4,10),'restore known copy')
    return dict(children=8,same_owner=sorted(raced),independent=sorted(independent),
                stages=sequence,corrupt_refused=True,known_copy_restored=True)
