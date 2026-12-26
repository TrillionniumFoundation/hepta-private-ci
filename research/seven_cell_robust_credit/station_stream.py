"""Give an online child its prefix and wait for each full decision before disclosing a row."""
import json
from pathlib import Path
import subprocess
import sys
from sense_prepare import HERE,check,digest,pin,put
from station_data import COLS,CUT,OBJECTS,POINT,START,public
from station_online import ACTION,B


def run(mode,repo,stack,credit,compiled,train,dest):
    check(mode in ("B","perturb","C"),"split")
    start = START if mode=="C" else CUT
    index = int(mode=="C")
    values = public(repo,index)
    n = len(values)
    if mode=="perturb":
        values[-2:] = [tuple(v//2 for v in r) for r in values[-2:]]
    source = b"".join(POINT.pack(*r) for r in values)
    expected = len(COLS)*ACTION.size
    dest.mkdir(mode=0o700)
    cmd = [sys.executable,"-B","-E","-s",HERE/"station_online.py",stack,credit,compiled,train,str(start),str(n)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as job:
        try:
            job.stdin.write(source[:start*POINT.size])
            job.stdin.flush()
            with (dest/"issued").open("xb") as transcript:
                for t in range(start,n-1):
                    batch = job.stdout.read(expected)
                    check(len(batch)==expected,"batch length")
                    transcript.write(batch)
                    transcript.flush()
                    job.stdin.write(POINT.pack(*values[t]))
                    job.stdin.flush()
            job.stdin.write(POINT.pack(*values[-1]))
            job.stdin.close()
            report = json.loads(job.stdout.read())
            check(job.wait()==0,"child")
        except BaseException:
            job.kill()
            raise
    check(report["actions"]==digest(dest/"issued") and report["source"]==pin(source),"record")
    check(report["B"]==B and report["code"]==digest(HERE/"station_online.py"),"frozen")
    return dict(mode=mode,code=digest(Path(__file__)),object=OBJECTS[index],trial=report)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],*map(Path,sys.argv[2:])),indent=2,sort_keys=True))
