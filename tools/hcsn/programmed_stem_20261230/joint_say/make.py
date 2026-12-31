"""Build the complete, pinned PCM challenge in a private empty directory."""
from pathlib import Path
from hashlib import sha256
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import ISOLATED,TEST,phrase,cut,signal,channel
from protocol import exhaust,sessions,cross,reject
from projection import require
from chosen import voice
from compat import Earlier,Stock
import numpy as np
HERE=Path(__file__).resolve().parent


def emit(data):
    return (json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode()


def checked():
    for row in (HERE/'FREEZE.sha256').read_text().splitlines():
        digest,name=row.split('  ')
        require(sha256((HERE/name).read_bytes()).hexdigest()==digest)


def run(page,out):
    checked()
    out.mkdir()
    seq=[]
    def record(task,arm,line,payload,cutpoint=None):
        require(payload.ndim==1 and 0<len(payload)<160000 and payload.dtype==np.dtype('<i2'))
        path=out/('%04d.raw'%len(seq))
        path.write_bytes(payload.tobytes())
        seq.append([task,arm,line,signal(payload),cutpoint])
    q=voice(page)
    require(q.bank.words[:10]+[q.bank.words[i] for i in [10,13,12]]==ISOLATED)
    require(q.bank.text(q.bank.indices('withdrawn'))=='void' and
            q.bank.text(q.bank.indices('unknown'))=='denied')
    samples=phrase(TEST)
    engines={'manual':q,'page':Earlier(page,'page'),'flow_sum':Earlier(page,'flow_sum'),
             'stock':Stock(),'compact':Earlier(page,'compact')}
    for name,engine in engines.items():
        for i,line in enumerate(samples):
            x=engine(line)
            record('clean',name,line,x)
            if name=='manual':
                require(np.array_equal(x,q.render(q.bank.indices('hypothesis',TEST[i]))))
                record('noise',name,line,channel(x,i))
                record('clean','silence',line,np.zeros_like(x))
                record('clean','reverse',line,x[::-1])
        if name!='compact':
            for line in phrase('0123456789')+['denied','void']:
                record('status',name,line,engine(line))
            for line in ISOLATED:
                record('isolated',name,line,cut(engine(line)))
    engines['stock'].close()
    for condition in ['tight','slow','no_air']:
        e=voice(page,condition)
        for line in samples:
            record(condition,'manual',line,e(line))
    for digits,stop,x in cross(q):
        record('cancel','manual','void',x,[digits,stop])
    (out/'signals.json').write_bytes(emit(seq))
    print('rendered',len(seq),sha256(emit(seq)).hexdigest(),flush=True)
    ledger=dict(fail_closed=reject(page,q,out),exhaustive=exhaust(q),integration=sessions(q,out))
    (out/'protocol.json').write_bytes(emit(ledger))
    print('tested',ledger['exhaustive']['cuts'],ledger['integration'],flush=True)


if __name__=='__main__':run(*map(Path,sys.argv[1:]))
