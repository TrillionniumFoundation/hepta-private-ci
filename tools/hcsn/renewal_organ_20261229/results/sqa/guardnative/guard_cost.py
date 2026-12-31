"""Optional timing. Same JS path for decisions and digest checks, no blocked labels."""
from pathlib import Path
from time import perf_counter
from resource import getrusage,RUSAGE_SELF,RUSAGE_CHILDREN
import json,tempfile,sys,subprocess
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from guard_replay import read,need,prepare,INPUT,G6
from guard_cert import Gate,FULL
def cpu():
    a,b=(getrusage(t)for t in (RUSAGE_SELF,RUSAGE_CHILDREN))
    return a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime
def run(deps,src,train,prior,full):
    refs=json.loads(read(full,FULL))
    read(train,INPUT);read(prior,G6)
    out=[]
    for code in ['old','native','native','old']:
        with tempfile.TemporaryDirectory(dir=HERE)as d:
            td=Path(d);prepare(td,src)
            text=(td/'guard_walk.cjs').read_text()
            need(text.count('let run=true')==1,'entry')
            (td/'guard_walk.cjs').write_text(text.replace('let run=true','let run=old||history'))
            (td/'guard_features.cjs').write_bytes((HERE/'guard_features.cjs').read_bytes())
            a=perf_counter();b=cpu()
            if code=='native':api=Gate(deps,td,False)
            c=perf_counter();f=cpu()
            p=subprocess.Popen(['node',td/'guard_walk.cjs',train,prior,code],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            result=None
            try:
                for line in p.stdout:
                    q=json.loads(line)
                    if isinstance(q,dict):result=q['result']if code=='native'else q;break
                    z=api.decide(q);p.stdin.write(json.dumps(z)+'\n');p.stdin.flush()
                need(p.wait()==0 and result,'process')
            finally:
                if p.poll()is None:p.kill();p.wait()
            end=perf_counter();user=cpu()
            for x,y in zip(result['details'],refs['details'],strict=True):
                need(x[0]==y[0]and x[2]==y[2],'digest')
            out.append(dict(path=code,wall_s=round(end-c,6),total_cpu_s=round(user-f,6),
                            compile_wall_s=round(c-a,6),compile_cpu_s=round(f-b,6),checked=len(result['details'])))
    return out
if __name__=='__main__':
    print(json.dumps(run(*map(lambda x:Path(x).resolve(),sys.argv[1:])),sort_keys=True,separators=(',',':')))
