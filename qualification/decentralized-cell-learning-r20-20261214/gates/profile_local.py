"""Additional single-fold memory profile. Linux fork children isolate allocator peaks."""
import os,sys,time,json,platform,resource
start=time.perf_counter_ns()
from support import *
import scipy,sklearn
from cubes import Cover,neural_match,literal,gated
imports=time.perf_counter_ns()-start

def probe(panel,op,u,y,parts,t,base):
    old=parts[0]
    new=np.concatenate(parts[1:5])
    val=parts[5]
    allnew=np.concatenate(parts[1:])
    T=np.eye(y.max()+1)[y]
    baseq=q24(base)
    rss=lambda:resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak=rss()
    start=time.process_time_ns()
    if op in ('direct96','bp96','multi','point'):
        z=fit(op,base,old,allnew,u,T,16 if panel=='agent' else 64)
        score(u[t],z)
    elif op=='exact':
        c=Cover(u[old])
        z=q24(fit('direct96',base,old,allnew,u,T,16 if panel=='agent' else 64))
        leaves,nodes=c.expand('exact')
        mask=neural_match(u,literal(leaves))
        assert np.array_equal(mask,Cover.route(u,nodes))
        guarded=gated(u,z,mask)+gated(u,baseq,~mask)
    else:measure(panel,op,base,baseq,u[old],u[new],T[new],u[val],y[val],u[t])
    cost=time.process_time_ns()-start
    end=rss()
    return dict(before_kib=peak,peak_kib=end,delta_kib=end-peak,extra_cpu_ns=cost)

def run(panel):
    loads=[]
    for _ in range(3):
        start=time.process_time_ns()
        x,y,folds,g=cases(panel)
        u=inputs(x)
        loads.append(time.process_time_ns()-start)
    f,parts,t=folds[0]
    old=parts[0]
    base=direct(u[old],np.eye(y.max()+1)[y[old]])
    measurements={}
    for op in ('point','multi','direct96','bp96','hull','cold16','exact'):
        r,w=os.pipe()
        pid=os.fork()
        if pid==0:
            try:
                os.close(r)
                row=probe(panel,op,u,y,parts,t,base)
                os.write(w,json.dumps(row).encode())
                os.close(w)
            except BaseException:
                import traceback
                traceback.print_exc()
                os._exit(1)
            os._exit(0)
        os.close(w)
        raw=os.read(r,4096)
        os.close(r)
        _,status=os.waitpid(pid,0)
        assert status==0 and raw
        measurements[op]=json.loads(raw)
        print(panel,op,file=sys.stderr,flush=True)
    return dict(load_cpu_ns=loads,fold=f,measurements=measurements)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    if sys.platform!='linux':raise RuntimeError('requires Linux ru_maxrss semantics')
    data=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
              sklearn=sklearn.__version__,import_wall_ns=imports,
              panels={name:run(name) for name in ('digits','agent')})
    print(json.dumps(data,indent=2,sort_keys=True))
