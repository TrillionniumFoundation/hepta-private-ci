"""External profiler for unchanged upstream WeightCode launcher and program."""
import json
from pathlib import Path
import runpy
import sys
import time

clock=time.monotonic
began=clock()
calls=[]

def profile(frame,event,arg):
    code=frame.f_code
    if event=='call' and code.co_name in ('forward','_forward_chunk') and code.co_filename.endswith('/forward.py'):
        x=frame.f_locals.get('x')
        calls.append({'function':code.co_name,'shape':list(x.shape),'at_seconds':clock()-began})

argv=sys.argv[1:]
while argv and argv[0] in ('-I','-u'):
    argv.pop(0)
script=argv.pop(0)
sys.argv=[script,*argv]
sys.setprofile(profile)
try:
    runpy.run_path(script,run_name='__main__')
finally:
    sys.setprofile(None)
    record={'instrumentation':'sys.setprofile; original source and arrays unmodified','wall_seconds':clock()-began,'calls':calls}
    Path(__file__).with_name('program_forward_counts.json').write_text(json.dumps(record,indent=2)+'\n')
