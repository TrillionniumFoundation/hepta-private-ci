"""For each format and sign split immediately before the first projected change."""
from pathlib import Path
import hashlib
import json
import runpy
import subprocess
import sys
import tempfile

here=Path(__file__).resolve().parent
oracle=runpy.run_path(str(here/'oracle.py'))


def check(ok,k):
    if not ok:raise ValueError(k)


def record(binary=None):
    results=[]
    with tempfile.TemporaryDirectory()as folder:
        for kind,split in ((37,5149),(48,2574)):
            for sign in (-1,1):
                values=[(0,0)]
                x=0
                for _ in range(11000):
                    x,q=oracle['step'](kind,oracle['DAY'],1,x,sign*(1<<24))
                    values.append((x,q))
                outputs={}
                for key,lo,hi in [('prefix',0,split),('resume',split,11000),('all',0,11000)]:
                    file=Path(folder)/f'{kind}-{sign}-{key}'
                    source=str(outputs['prefix'])if lo else '-'
                    first=next((t for t in range(lo+1,hi+1)if values[t][1]!=0),0)
                    raw=b'STRC'+bytes([1,kind])+oracle['DAY'].to_bytes(8,'little')
                    raw+=(hi+1).to_bytes(8,'little')*2+values[hi][0].to_bytes(16,'little',signed=True)
                    if binary:
                        out=subprocess.run([binary,str(kind),source,str(file),str(lo),str(hi),str(sign)],
                                            capture_output=True,check=True,timeout=9)
                        check(not out.stderr and tuple(map(int,out.stdout.split()))==(*values[hi],first),'values')
                        check(file.read_bytes()==raw,'stored')
                    outputs[key]=file
                    results.append(dict(kind=kind,sign=sign,run=key,lo=lo,hi=hi,first=first,
                                        sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw)))
                check(results[-2]['sha256']==results[-1]['sha256'] and results[-2]['first']==split+1,'same')
    return results


if __name__=='__main__':
    print(json.dumps(record(str(Path(sys.argv[1]).resolve()) if len(sys.argv)>1 else None),sort_keys=True))
