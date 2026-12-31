"""Construct a transparent, one-shot stdin program for the designated isolated measurement."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
P=D.parent/'joint_portable'
L=D.parent/'quantity_language'
R=D.parent/'joint_distribution'
U=D.parent/'joint_desktop'
def source(key,office):
    files={P:['kernels.py','SEEDS.json',key+'.b64'],L:['lex.py','correct.py','vocab.py','GRAFT.json','REVISION.json'],
           R:['run.py'],D:['tasks.py']}
    if office:files[U]=['desktop.py']
    else:files[D].append('android.py')
    payload={name:(folder/name).read_text() for folder,names in files.items() for name in names}
    payload['tasks.py']=payload['tasks.py'].split('def reference(')[0]
    reference=json.loads((D/'CASES.json').read_bytes())['cases']
    code="""import tempfile,sys,json,platform,numpy
from pathlib import Path
with tempfile.TemporaryDirectory(prefix='hcsn-pair-') as td:
    root=Path(td)
    files="""+repr(payload)+"""
    for name,data in files.items():
        assert '/' not in name and name not in ('.','..')
        (root/name).write_text(data,encoding='utf-8')
    sys.path.insert(0,td)
    import tasks
    key="""+repr(key)+"""
    before=tasks.plan(key,1)
    after=tasks.plan(key,2)
    reference="""+repr(reference)+"""
    def quality(s):
        return sum(a==b[:3] for a,b in zip(s['steps'],reference,strict=True))
    if quality(after)!=len(reference):raise ValueError('independent reference mismatch')
    todo=[a+[b[3]] for a,b in zip(after['steps'],reference,strict=True)]
    from """+('desktop' if office else 'android')+""" import run
    report=dict(tier=key,python=platform.python_version(),numpy=numpy.__version__,
          first=quality(before),repaired=quality(after),scores=after['model'],
          trace=after['controller'],action=run(todo))
report['clean']=not root.exists()
print(json.dumps(report,sort_keys=True))
"""
    if len(code.encode())>=1048576:raise ValueError('too large')
    return code
if __name__=='__main__':
    location=Path(sys.argv[1])
    for name,key in (('office','05'),('android','10')):
        code=source(key,name=='office')
        compile(code,'<synthetic>','exec')
        (location/(name+'.py')).write_text(code)
