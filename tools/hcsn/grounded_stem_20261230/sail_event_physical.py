"""Consume the three development maps without labels. Temporary predictions are private."""
from pathlib import Path
from hashlib import sha256
import json,sys,subprocess,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from compose_physical import r,carve,read,install,domain,digest,need,SOURCE
import sail_event_hia as controller

def run(child,private):
    ref=json.loads((HERE/'sail_event_replay.json').read_bytes())
    base,act=r.bind(child)
    field,bounds=carve(base)
    need(bounds['old']< -25.9 and bounds['hot']>11.9 and bounds['cold']< -25.9 and
         bounds['low']> -87 and bounds['ratio']<.1 and bounds['minimum']>.00035,'layout')
    initial,err=install(field,controller.payload())
    words,again=read(initial)
    with tempfile.TemporaryDirectory(dir=private) as cache:
        root=Path(cache)
        payload=root/'physical.json'
        payload.write_bytes(json.dumps(words,separators=(',',':')).encode())
        summaries={}
        for name in ('jelly','l','grid'):
            proposal=root/(name+'.event')
            blind=private/(name+'.blind')
            trial=ref[name]
            result=subprocess.run(['node',HERE/'sail_event.cjs',blind,proposal,payload],
                                  capture_output=True,timeout=200,check=True)
            expected=result.stdout.decode().strip()
            need(expected==trial['prediction'],'blind generation')
            observed=controller.verify(blind,proposal,expected,words)
            for k,v in trial.items():
                if k!='subset':
                    need(observed[k]==v,k)
            need(observed['vm']['good']==trial['subset']['queries']+8 and
                 observed['vm']['program']==trial['subset']['program'],'HIA')
            summaries[name]=observed
        fingerprint=sha256(payload.read_bytes()).hexdigest()
    need(not root.exists(),'private cleanup')
    groups=domain(base)
    old=digest(base,groups)
    need(digest(initial,groups)==old and initial.actions()==act,'interference')
    need(base.digest()==r.PIN,'original')
    SOURCE.check()
    return dict(base=r.PIN,child=initial.digest(),protected=old,requests=sum(map(len,groups)),
                max_error=max(err,again),table=fingerprint,replay=summaries,
                removed=True,actual_operations=0)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
