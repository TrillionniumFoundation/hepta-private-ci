"""Compile a clean Java 8 reader. Compare every ordered decision digest against the sealed run."""
import json,sys,hashlib,subprocess,time,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def check(ok,why):
    if not ok:raise ValueError(why)
def run(packet,seal,out):
    check(sha(packet)=='2cc233a744d6beefce77e162a9efe1121eb73be20fd8a06fe2e7c752d47a7c2c' and sha(seal)=='01b52b4d0889ebae415f09b8cb5f22c87bae5f54c3fcef3e1014ee03246c6692','input commitments')
    expected=json.loads(seal.read_bytes())['outputs']
    out.mkdir(mode=0o700)
    cls=out/'classes'
    cls.mkdir()
    path=out/'predictions.tsv'
    subprocess.run(['javac','-encoding','UTF-8','--release','8','-d',cls,HERE/'Story.java'],check=True,timeout=90)
    t=time.monotonic()
    z=subprocess.run(['java','-Xmx256m','-cp',cls,'org.hepta.story.Story',packet,path],stdout=subprocess.PIPE,check=True,timeout=240)
    elapsed=time.monotonic()-t
    h,trace,report,err=z.stdout.decode().splitlines()
    data=[s.split('\t')for s in path.read_text().splitlines()]
    check(len(data)==20000 and all(len(r)==6 and all(re.fullmatch('[A-Za-z, ]*',x)for x in r)for r in data),'rows')
    arms=['seed','visit','main','greedy','early','seed']
    heads=[hashlib.sha256(b''.join((json.dumps(row[j])+'\n').encode()for row in data)).hexdigest() for j in range(6)]
    check(heads==h.split('-'),'JVM rows')
    check(heads==[expected[a]for a in arms],'arm digests '+repr([i for i,a in enumerate(arms)if heads[i]!=expected[a]]))
    fields=list(map(int,report.split(',')))
    check(fields[:6]==[7,4,504,481,3,48] and fields[6]==1000 and fields[8]==446,'counts')
    return dict(input=sha(packet),source=sha(HERE/'Story.java'),driver=sha(Path(__file__)),table=sha(path),
            heads=heads,trace=trace,report=report,rows=len(data),arms=arms,max_error=float(err),seconds=elapsed,
            fields=dict(zip('winner greedy seed_cost greedy_cost child_cost early_lost routes steps changed events'.split(),fields,strict=True)))
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
