"""Read-only SQLite verification on the one pre-existing SDK 37 test target."""
from pathlib import Path
import sys,subprocess,json,re
from hashlib import sha256
HERE=Path(__file__).resolve().parent

def need(x,name):
    if not x: raise ValueError(name)

def main(line,anchor):
    need(sha256(line).hexdigest()==anchor and line.endswith(b'\n'),'input')
    def host(mode,tail=b''):
        return subprocess.run([sys.executable,'-IB',HERE/'joinrun_sql.py',mode,anchor],
                 input=line+tail,capture_output=True,timeout=90,check=True).stdout
    local=json.loads(host('--local'))
    sql=host('--emit')
    need(sha256(sql).hexdigest()==local['query'] and len(sql)==local['query_bytes'],'SQL')
    p=subprocess.run(['adb','devices'],stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
    need(p.returncode==0 and not p.stderr,'existing server')
    devices=[s.split() for s in p.stdout.decode('ascii').splitlines()[1:] if s.strip()]
    need(len(devices)==1 and len(devices[0])==2 and devices[0][1]=='device','one active test target')
    def shell(cmd,body=b''):
        p=subprocess.run(['adb','-s',devices[0][0],'shell','-T',cmd],
                         input=body,capture_output=True,timeout=120)
        need(p.returncode==0 and not p.stderr,'test endpoint')
        return p.stdout
    need(shell('getprop ro.build.version.sdk').strip()==b'37' and
         shell('getprop ro.product.cpu.abi').strip()==b'x86_64','platform')
    wd=shell('umask 077; mktemp -d /data/local/tmp/hepta-join-XXXXXXXX').decode('ascii').strip()
    need(re.fullmatch('/data/local/tmp/hepta-join-[A-Za-z0-9]{8}',wd),'private workspace')
    try:
        cli='cd '+wd+' && umask 077 && HOME=$PWD TMPDIR=$PWD SQLITE_TMPDIR=$PWD sqlite3 -batch -bail -noheader :memory:'
        need(shell(cli,b'SELECT sqlite_version();\n').strip()==b'3.50.6','sqlite')
        response=shell(cli,b'PRAGMA temp_store=MEMORY;\nPRAGMA query_only=ON;\n'+sql+b'\n')
        need(sha256(response).hexdigest()==local['stdout'],'wire')
        result=json.loads(host('--verify',response))
        need(result==dict(local,local=None),'verification')
    finally:
        need(shell('rmdir '+wd)==b'','cleanup')
    return dict(response=result,sdk=37,abi='x86_64',sqlite='3.50.6',removed=True,
                host_sqlite=local['local']['sqlite'],apps=0,model_writes=0)

if __name__=='__main__':
    need(len(sys.argv)==3 and sys.argv[1]=='--sdk37-test' and
         sys.flags.isolated and sys.dont_write_bytecode,'explicit destination')
    print(json.dumps(main(sys.stdin.buffer.read(150001),sys.argv[2]),sort_keys=True,separators=(',',':')))
