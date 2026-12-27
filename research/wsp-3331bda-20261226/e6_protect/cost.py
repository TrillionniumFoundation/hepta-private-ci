"""Post-hoc solver CPU timing on the same paired calibration data only."""
import statistics
import time
import fit
import pairs as e

def main():
    data=e.collect()
    rows={}
    for tag in e.SLICES:
        c,x,w,_=fit.selected(data,tag)
        solvers={
            'paper':lambda:fit.protected_delta(w,x,c),
            'soft':lambda:fit.protected_delta(w,x,c,precision='reference'),
            'gradient':lambda:fit.gradient(c,x,w),
            'distill':lambda:fit.nonlinear(data,tag),
        }
        durations={s:[] for s in solvers}
        for step in range(4):
            order=list(solvers)
            for name in order[step:]+order[:step]:
                start=time.process_time_ns()
                solvers[name]()
                ms=(time.process_time_ns()-start)/1.e6
                if step:
                    durations[name].append(ms)
        rows[tag]=durations
    print(e.pack(dict(unit='cpu_ms',samples=rows,median={
        t:{s:statistics.median(times) for s,times in methods.items()}
        for t,methods in rows.items()},seal=e.sha((e.HERE/'seal.json').read_bytes()))).decode())
if __name__=='__main__':
    main()
