"""Multi-process replica handoff. Inbound material is supplied by the controller, never synthesized."""
from pathlib import Path
import base64,datetime,hashlib,json,platform,subprocess,sys,zlib
S=Path(__file__).resolve().with_name('switch468.py')
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,k):
    if not ok:raise ValueError(k)
def frame(b):
    t=base64.b64decode(b,validate=True)
    return dict(content=sha(b.encode()),length=len(b),encoded_B=len(t),decoded_B=len(zlib.decompress(t)))
def main():
    phase,node=map(int,sys.argv[1:])
    need(phase in [1,2,3] and node in [1,2,3],'phase/node')
    v=sha(S.read_bytes())
    need(v=='d0a5f7f47295a292d6b4f3e13f29c535df5a89e6ac51ce53de509d42c27fe9f8','driver')
    packet=input() if phase<3 else None
    events=[]
    previous=None if phase==1 else sha(Path('receipt%d.b64'%(phase-1)).read_bytes())
    def run(cmd,*args,wire=None):
        p=subprocess.run([sys.executable,'-ISBO',str(S),cmd,'slot',*args],input=wire+'\n' if wire else '',
                         stdout=subprocess.PIPE,text=True,check=True,timeout=15)
        out=p.stdout.strip()
        entry=frame(out) if cmd=='export' else json.loads(out)
        events.append([cmd,list(args),entry])
        return out
    if phase==1:
        run('init')
        run('publish','0','first',wire=packet)
        run('read')
        run('hold','old')
        output=run('export')
    elif phase==2:
        run('read')
        run('publish','1','upgrade',wire=packet)
        run('hold','new')
        run('publish','1','upgrade',wire=packet)
        run('read')
        output=run('export','--delta')
    else:
        run('read')
        run('rollback','2','back')
        run('gc')
        run('finish','new')
        run('gc')
        run('finish','old')
        run('rollback','2','back')
        run('read')
        output=None
    record=dict(phase=phase,node=node,program=sha(Path(__file__).read_bytes()),driver=v,python=platform.python_version(),
          time=datetime.datetime.now(datetime.timezone.utc).isoformat(),previous=previous,events=events,
          received=frame(packet) if packet else None)
    b=base64.b64encode(zlib.compress(json.dumps(record,sort_keys=True,separators=(',',':')).encode(),9))
    with Path('receipt%d.b64'%phase).open('xb') as f:f.write(b)
    print(b.decode())
    if output: print(output)
if __name__=='__main__':main()
