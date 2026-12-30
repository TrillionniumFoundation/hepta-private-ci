"""Run blind inference and label scoring in distinct Python processes."""
from registry import *
def execute(data,deps,labels,tmp,source=None):
    locked()
    need(tmp.parent==HERE and tmp.is_dir())
    cmd=[sys.executable,'-B',str(HERE/'predict.py'),str(data),str(deps),str(tmp)]
    if source:cmd.append(str(source))
    subprocess.run(cmd,check=True)
    subprocess.run([sys.executable,'-B',str(HERE/'metrics.py'),str(labels),str(tmp)],check=True)
    locked()
    result=(tmp/'summary.json').read_bytes()
    path=HERE/'RESULTS.json'
    if path.exists():
        need(path.read_bytes()==result)
        print('replayed',sha(result))
    else:
        with path.open('xb') as f:f.write(result)
        print('saved',sha(result))
if __name__=='__main__':
    need(len(sys.argv) in (4,5))
    a=[Path(v).resolve() for v in sys.argv[1:]]
    with tempfile.TemporaryDirectory(dir=HERE) as scratch:
        execute(*a[:3],Path(scratch),a[3] if len(a)==4 else None)
