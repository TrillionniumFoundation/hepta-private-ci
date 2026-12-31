"""Re-evaluate one isolated artifact. No device or business I/O in this driver."""
from pathlib import Path
import sys,json,subprocess,sqlite3,hashlib
from contextlib import closing
HERE=Path(__file__).resolve().parent
def need(b,k):
    if not b:raise ValueError(k)
def digest(b):
    return hashlib.sha256(b).hexdigest()

def review(raw,anchor):
    def host(name,mode,buf):
        return subprocess.run([sys.executable,'-IB',HERE/('joinrun_'+name+'.py'),'--'+mode,anchor],
                             input=buf,capture_output=True,check=True,timeout=90).stdout
    need(digest(raw)==anchor,'anchor')
    control=json.loads((HERE/'joinrun_android.json').read_bytes())['response']
    code=host('sql','emit',raw)
    need(control['anchor']==anchor and control['query']==digest(code),'inconsistent')
    with closing(sqlite3.connect(':memory:')) as con:
        con.execute('PRAGMA temp_store=MEMORY')
        con.execute('PRAGMA query_only=ON')
        response=''.join(row+'\n' for row, in con.execute(code.decode('ascii'))).encode('ascii')
        need(con.total_changes==0,'change')
    need(digest(response)==control['stdout'],'reply')
    joined=raw+response
    need(json.loads(host('sql','verify',joined))==control,'content')
    labels=host('reward','labels',joined)
    report=host('reward','review',joined+labels)
    candidate=host('reward','candidate',joined+labels)
    need(report==host('reward','demo',joined),'comparison')
    need(len(candidate)==8184 and digest(candidate)=='a0d74857128b8f97fb34d537f5b8dfb5d31841678bea7e7eaa0e8bf0591edea6','candidate')
    changes=[i for i,x in enumerate(candidate) if x]
    need(len(changes)==19 and all(i%4==0 and candidate[i]==1 for i in changes),'write set')
    return dict(review=json.loads(report),weights_sha256=digest(candidate),weights_length=len(candidate),
                offsets_u32=[i//4 for i in changes],labels=digest(labels),response=digest(response),devices=0)

if __name__=='__main__':
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==2,'isolated')
    print(json.dumps(review(sys.stdin.buffer.read(150001),sys.argv[1]),sort_keys=True,separators=(',',':')))
