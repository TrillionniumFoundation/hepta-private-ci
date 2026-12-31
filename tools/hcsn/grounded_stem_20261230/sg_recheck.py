"""Test the already installed weights against both the frozen and corrective interpreters."""
from pathlib import Path
import sys,json,subprocess
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from blend_physical import r,frozen,read,m,need,SOURCE
import ss_hia

def run(base,final,q,p):
    model,act=r.bind(base)
    pin=m.saved('sg_capsule.json')['child']
    motor=frozen(final,model,pin)
    tables,err=read(motor,np.array(m.saved('organ_mixed_cpu.json')['rows'][:32],dtype='i8'))
    v=ss_hia.verify(motor=tables[1],selector=tables[0])
    proc=subprocess.run(['node',HERE/'sg_recheck.cjs',q,p],input=json.dumps(tables).encode(),
                        capture_output=True,timeout=500)
    if proc.returncode:raise RuntimeError(proc.stderr.decode()[-580:])
    results=json.loads(proc.stdout)
    need(results['n']==3050 and results['changes']==1304 and results['steps']==14635,'paths')
    SOURCE.check()
    return dict(digest=pin,verify=v,replay=results,error=err,edits=0)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
