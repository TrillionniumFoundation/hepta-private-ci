"""Replay the paired run in new local processes, with one database per participant."""
from pathlib import Path
import sys,subprocess,json,tempfile,hashlib,os
HERE=Path(__file__).resolve().parent
def need(ok,why):
    if not ok:
        raise ValueError(why)
def pack(o):
    return json.dumps(o,separators=(',',':'),sort_keys=True).encode()
def replay(tree,work):
    data=json.loads((HERE/'owner_peer_exchange.json').read_bytes())
    counter={'owner':0,'witness':0}
    exits=[]
    def launch(role,argv,message=None,code=0):
        # Use sys.path from the current isolated interpreter only.
        launcher="import runpy,sys,json;sys.path[:]=json.loads(sys.argv[1]);sys.argv=sys.argv[2:];runpy.run_path(sys.argv[0],run_name='__main__')"
        p=subprocess.run([sys.executable,'-IB','-c',launcher,json.dumps(sys.path),*argv],
            input=(pack(message)+b'\n') if message is not None else b'',capture_output=True,timeout=120)
        need(p.returncode==code and not p.stderr,'return '+role+' '+str(p.returncode)+' '+p.stderr.decode()[-300:])
        counter[role]+=1
        if code:
            exits.append(code)
            need(not p.stdout,'early output')
            return None
        return json.loads(p.stdout)
    def owner(cmd,msg=None,code=0):
        return launch('owner',[HERE/'owner_peer.py',tree,work/'local',cmd],msg,code)
    def witness(req,code):
        return launch('witness',[HERE/'owner_witness.py',work/'external.sqlite'],req,code)
    need(owner('init')==data['meta'],'owner')
    ack=None
    message=None
    replies=0
    for step in data['history']:
        if step['side']=='owner':
            need(step['ack']==ack,'frontier')
            got=owner(step['cmd'],ack,step['exit'])
            need(got==step['output'],'replay')
            if step['cmd']=='apply':
                message=got
        else:
            for req,(code,expected) in zip(step['list'],step['res'],strict=True):
                if req['op']=='commit' and expected and expected.get('ok'):
                    need(message and message['ack']==req,'reply')
                r=witness(req,code)
                need(r==expected,'witness changed')
                if req['op']=='status':
                    ack=r
            if step['name'].startswith('c'):
                need(ack['root']==message['expected'] and ack['n']==message['revision'],'commit boundary')
                replies+=1
    need(replies==ack['n']==5 and ack['root']==data['last'] and ack['pending'] is None,'done')
    need(sorted(exits)==[71,71,72,72,81,82],'process exits')
    return dict(calls=counter,exits=exits,root=data['last'],confirmed=replies,
        transcript=hashlib.sha256(pack(data)).hexdigest())
if __name__=='__main__':
    os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(prefix='owner-peer-replay-',dir=Path(sys.argv[2])) as tmp:
        r=replay(Path(sys.argv[1]).resolve(),Path(tmp).resolve())
    need(not Path(tmp).exists(),'cleanup')
    print(json.dumps(r,sort_keys=True))
