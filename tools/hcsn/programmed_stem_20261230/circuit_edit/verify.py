"""Rebuild every locked aggregate without modifying the released results."""
import json,sys,subprocess
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
def verify(folder):
    for script,output,flags in [
            ('train','LOCK',['--freeze']),('train','TRAIN',[]),
            ('extended','EXTEND_LOCK',['--freeze']),('extended','EXTEND_TRAIN',[]),
            ('score','SCORE',[]),('compare','COMPARE',[]),('audit','AUDIT',[])]:
        expected=(HERE/(output+'.json')).read_bytes()
        current=subprocess.check_output([sys.executable,'-B',str(HERE/(script+'.py')),str(folder),*flags])
        assert current==expected,output
        print(output,sha256(current).hexdigest(),flush=True)
if __name__=='__main__':verify(Path(sys.argv[1]))
