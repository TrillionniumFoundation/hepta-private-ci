"""Consume one fixed HCSN physical partition on an already connected Android test target."""
import subprocess,re,sys,io
from pathlib import Path
if 'parse' not in globals():
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from kroute_sqlite import (parse,setup,connect,require,closing,sqlite3,sha,json,H,COLS,LIST,
       compact,struct,OLD,NEW,digits)
PACKET='947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f'
def scripts(raw):
    require(sha(raw)==PACKET,'pinned packet')
    obj,old,patch,key=parse(raw)
    # Generate checked SQL using only the pinned values. No shell interpolation of row text.
    with closing(sqlite3.connect(':memory:',isolation_level=None)) as tmp:
        lines=[]
        tmp.set_trace_callback(lines.append)
        setup(tmp,obj,old)
        tmp.set_trace_callback(None)
    schema=';\n'.join(lines)+';\n'
    require(all(not s.startswith('.') for s in schema.splitlines()),'statement')
    schema+='CREATE TABLE guard(v INTEGER CHECK(v=1));\n'
    schema+='CREATE TABLE patch AS SELECT * FROM w WHERE 0;\n'
    for i,b in patch:
        schema+='INSERT INTO patch VALUES ('+','.join(map(str,[i]+digits(b)))+');\n'
    schema+='CREATE TABLE saved AS SELECT * FROM w WHERE 0;\n'
    def update(phase):
        check='INSERT INTO guard SELECT n='+str(phase)+' FROM generation;'
        log='INSERT INTO saved SELECT * FROM w WHERE id IN (SELECT id FROM patch);' if not phase else ''
        table='patch' if not phase else 'saved'
        return ('BEGIN IMMEDIATE;'+check+log+'DELETE FROM w WHERE id IN (SELECT id FROM '+table+
          ');INSERT INTO w SELECT * FROM '+table+';INSERT INTO guard VALUES (changes()=3);'
          +('DELETE FROM saved;' if phase else '')+'UPDATE generation SET n=n+1;COMMIT;')
    query=("PRAGMA integrity_check;SELECT n FROM generation;SELECT count(*) FROM saved;"
         +"SELECT printf('"+'%x'*27+"',"+LIST+") FROM w ORDER BY id;"
         +"SELECT city,nation,region,money FROM hits WHERE owner<>0 ORDER BY pos;"
         +"SELECT region,count(*),100,100+10*count(*) FROM hits WHERE owner<>0 GROUP BY region ORDER BY region;")
    return schema,[update(0),update(1)],query

def play(run,raw):
    schema,ops,query=scripts(raw)
    run(schema)
    def snapshot(n):
        lines=run(query).splitlines()
        require(lines[:3]==['ok',str(n),str(3 if n==1 else 0)],'metadata')
        weights=lines[3:3+H]
        require(len(weights)==H and all(re.fullmatch('[0-9a]{27}',w) for w in weights),'rows')
        digest=sha(b''.join(struct.pack('<27f',*[int(c,16) for c in w]) for w in weights))
        require(digest==(NEW if n==1 else OLD),'physical partition')
        body=lines[3+H:-6]
        bins=[v.split('|') for v in lines[-6:]]
        require(all(len(r)==4 for r in bins) and sum(int(r[1]) for r in bins)==len(body),'grouping')
        stock=[[k,int(x),int(y)] for k,c,x,y in bins]
        return dict(weight=digest,rows=len(body),body=sha(''.join(s.replace('|',',')+'\n' for s in body).encode('ascii')),
            counts=[int(v[1]) for v in bins],plan=sha(compact(stock)),total=sum(x[2] for x in stock))
    history=[snapshot(0)]
    # Each run opens a new CLI process. A failing write must leave data intact on reopen.
    run('BEGIN IMMEDIATE;UPDATE w SET d4=(d4+1)%11 WHERE id=2;COMMIT;',True)
    require(history[0]==snapshot(0),'corrupt')
    for i,op in enumerate(ops):
        run(op)
        history.append(snapshot(i+1))
        run(op,True)
        require(history[-1]==snapshot(i+1),'stale')
    require(history[0]==history[2],'undo')
    return dict(packet=PACKET,history=history,reopens=6,refusals=3,setup_bytes=len(schema),setup_sha=sha(schema.encode('ascii')))

def android(raw):
    require(sha(raw)==PACKET,'input')
    def adb(args,data=b''):
        return subprocess.run(['adb',*args],input=data,capture_output=True,timeout=25)
    targets=adb(['devices'])
    require(targets.returncode==0,'adb')
    connected=[s.split() for s in targets.stdout.decode('ascii').splitlines()[1:] if s.strip()]
    require(len(connected)==1 and len(connected[0])==2 and connected[0][1]=='device','target count')
    def shell(command,data=b'',bad=False):
        p=adb(['-s',connected[0][0],'shell','-T',command],data)
        if bad:
            require(p.returncode!=0 and b'CHECK constraint failed' in p.stdout+p.stderr,'rejection')
            return ''
        require(p.returncode==0,'execution')
        return p.stdout.decode('utf8').strip()
    sdk=shell('getprop ro.build.version.sdk')
    abi=shell('getprop ro.product.cpu.abi')
    require(sdk=='37' and abi=='x86_64','test host only')
    version=shell('sqlite3 :memory: "select sqlite_version();"')
    require(version=='3.50.6','sqlite')
    base=shell('umask 077; mktemp -d /data/local/tmp/hepta-K-XXXXXXXX')
    require(re.fullmatch('/data/local/tmp/hepta-K-[a-zA-Z0-9]{8}',base),'private folder')
    try:
        def run(sql,bad=False):
            return shell('cd '+base+' && umask 077 && sqlite3 -batch -bail model.db',('.bail on\n.headers off\n.mode list\n'+sql+'\n').encode('ascii'),bad)
        result=play(run,raw)
    finally:
        shell('cd '+base+' && rm -f model.db model.db-journal model.db-shm model.db-wal && cd /data/local/tmp && rmdir '+base)
        shell('test ! -e '+base)
    return dict(result,sdk=int(sdk),abi=abi,sqlite=version,removed=True,app_launches=0)

if __name__=='__main__':
    print(json.dumps(android(sys.stdin.buffer.read(32769)),sort_keys=True))
