"""Reproducible synthetic workload. CPU times are host-specific."""
from pathlib import Path
import sys,time,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_dual import *
def benchmark():
    rng=np.random.default_rng(691003)
    work=[(int(v[0]),None if v[1]==2 else int(v[1]),int(v[2]),bool(v[3]==0))
          for v in rng.integers((0,0,0,0),(13,3,17,4),size=(4096,4))]
    def reference():
        out=[]
        state=ZERO
        for gap,side,value,denied in work:
            state=advance(state,gap)
            if side is not None and not denied:state=edit(state,side,value)
            out.append(state)
        return out
    expected=reference()
    full=Store(maps(1024))
    small=Store(maps(1024),True)
    def trial(cell):
        cell.reset()
        return [cell.operate(*e)for e in work]
    stats={}
    for name,method in [('explicit_age',reference),('interval',lambda:trial(full)),('compact',lambda:trial(small))]:
        timing=[]
        for _ in range(3):
            start=time.process_time_ns()
            w=time.perf_counter_ns()
            actual=method()
            timing.append(((time.process_time_ns()-start)/len(work),(time.perf_counter_ns()-w)/len(work)))
            assert actual==expected
        stats[name]=dict(cpu_ns=statistics.median(v[0]for v in timing),
                         wall_ns=statistics.median(v[1]for v in timing))
    return dict(samples=len(work),stats=stats,table=full.report['table_bytes'],
       coefficient_bytes=sum(v.nbytes for v in full.maps),
       compact_bytes=small.origin.nbytes+small.bounds.nbytes,
       bytes_exclude='host bookkeeping, integer rank arrays, test data')
if __name__=='__main__':print(json.dumps(benchmark(),sort_keys=True,separators=(',',':')))
