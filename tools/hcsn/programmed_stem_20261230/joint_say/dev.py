"""Run explicitly listed exploratory edits, separate from the locked deck."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from judge import judge
from edits import variant
from measure import phrase,DEV,ISOLATED,cut,signal


def explore(path,bundle,indices):
    with judge(bundle) as j:
        for i in indices:
            voice=variant(path,i)
            for line in ISOLATED+phrase(DEV):
                x=voice(line)
                if line in ISOLATED:x=cut(x)
                h=j.transcript(x)[0]
                print(json.dumps([i,line,h,signal(x)[-1]]),flush=True)


if __name__=='__main__':
    explore(*sys.argv[1:3],map(int,sys.argv[3:]))
