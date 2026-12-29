"""Two preregistered GRU settings in the exact isolated CPU environment of P442."""
from pathlib import Path
import runpy,sys,zlib,base64,hashlib,json,platform,os
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def emit(obj):
    raw=json.dumps(obj,allow_nan=False,separators=(',',':'),sort_keys=True).encode()
    line=base64.b64encode(zlib.compress(raw,9))
    need(len(line)<15990,'size')
    print(line.decode())
if __name__=='__main__':
    state=dict(python=platform.python_version(),script=sha(Path(__file__).read_bytes()))
    try:
        program=Path(__file__).resolve().with_name('control447.py')
        state.update(program=sha(program.read_bytes()),stage='identity')
        need(state['program']=='37a5bf511785b1140156e46fe7ee0ed22daee31bd383364bba10e2941047bda5','source')
        need(Path('pg11.txt').is_file() and sys.flags.isolated and sys.dont_write_bytecode,'isolation')
        f=runpy.run_path(str(program),run_name='reference')
        run=f['run']
        need(run.__globals__['SCHEDULE'][:2]==[(2931,32,400,100,3),(2931,32,400,100,10)],'schedule')
        run.__globals__['SCHEDULE']=run.__globals__['SCHEDULE'][:2]
        run(state)
        need(state['phase']=='complete' and state['retrieval']=='provided','source')
        state['stage']='complete'
    except Exception as exc:
        emit({k:v for k,v in state.items() if k!='runs'}|dict(error=type(exc).__name__))
        sys.exit(1)
    emit(state)
