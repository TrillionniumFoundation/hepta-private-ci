"""Run the archived provider source on a new typed request. No old answers or requests are read."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import provider
from service import load,check

CASES=[('tick-9801',7),('tick-9802',7),('tick-9804',7),('tick-9806',7),('tick-9876',7),
       ('tick-9802',0),('tick-9804',4),('heap',7),('depth',7),('alloc1',7),('alloc2',7),
       ('status',7),('abort-stage',7),('abort-wire',7),('abort-exit',7)]


def child(mode,lane):
    # Substitute the archive-dependent loader only. Keep staging, diagnostics and exit behavior.
    interpreter,config,_,_=load(ROOT)
    interpreter.pins=config['modules']
    provider.vm=lambda repo,hepta:interpreter
    return provider.run(ROOT,ROOT,mode,lane)


def suite(scale,part,step,request):
    check(scale in [0,1,2] and part in [1,2] and step in [2,3] and len(request)==320,'request')
    trials=CASES if (scale,part,step)==(0,1,3) else []
    wire=bytearray()
    events=[]
    for mode,lane in trials+[('ok',7)]:
        data=request[:-8]+bytes(8) if mode=='status' else request
        command=[sys.executable,'-I','-B',str(ROOT/'issue.py'),'run',mode,str(lane)]
        result=subprocess.run(command,input=data,capture_output=True,timeout=30)
        expected=0 if mode=='ok' else {'abort-stage':20,'abort-wire':21,'abort-exit':22}.get(mode,10)
        check(result.returncode==expected and len(result.stdout)<=192,'provider exit')
        events.append(json.loads(result.stderr))
        wire.extend(struct.pack('>BBBBH',scale,part,step,result.returncode,len(result.stdout)))
        wire.extend(data+result.stdout)
    digest=sha256(json.dumps(events,sort_keys=True,separators=(',',':')).encode()).digest()
    return digest+wire


if __name__=='__main__':
    if sys.argv[1]=='run':
        sys.exit(child(sys.argv[2],int(sys.argv[3])))
    data=sys.stdin.buffer.read(321)
    sys.stdout.buffer.write(suite(int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),data))
