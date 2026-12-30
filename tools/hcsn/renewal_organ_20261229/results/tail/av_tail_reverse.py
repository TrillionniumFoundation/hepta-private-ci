"""Post-observation check. Reverse the complete block and launch orders."""
from pathlib import Path
import json,threading,concurrent.futures,runpy,hashlib
api=runpy.run_path(str(Path(__file__).with_name('av_tail_trials.py')))
unit,check,summarize,BINARY=[api[k] for k in ('unit','check','summarize','BINARY')]

def trials():
    tasks=[];windows=[]
    arms=('cell','neuron')
    for k in reversed(range(7)):
        layouts=('append','slots') if k%2==0 else ('slots','append')
        blocks=['single_cold','same_layout','single_warm','same_arm']
        blocks=blocks[k%4:]+blocks[:k%4]
        for block in reversed(blocks):
            if block.startswith('single'):
                for i,arm in reversed(list(enumerate(arms))):
                    for layout in (reversed(layouts) if i==0 else layouts):
                        tasks.append(unit(k,'single',arm,block.split('_')[1],layout)[0])
            else:
                if block=='same_layout':
                    pairs=[[(arm,l) for arm in arms] for l in layouts]
                else:
                    pairs=[[(arm,l) for l in layouts] for arm in arms]
                for original in reversed(pairs):
                    pair=list(reversed(original))
                    barrier=threading.Barrier(2)
                    with concurrent.futures.ThreadPoolExecutor(2) as workers:
                        futures=[workers.submit(unit,k,block,arm,'warm',l,barrier) for arm,l in pair]
                        both=[f.result() for f in futures]
                    tasks.extend(r for r,_,_ in both)
                    windows.append(dict(kind=block,index=k,roles=pair,
                       start_skew_us=max(a for _,a,_ in both)-min(a for _,a,_ in both),
                       overlap_us=max(0,min(b for _,_,b in both)-max(a for _,a,_ in both)),
                       pair_total_us=max(b for _,_,b in both)-min(a for _,a,_ in both)))
    check(len(tasks)==112 and len(windows)==28,'trial size')
    return tasks,windows

if __name__=='__main__':
    rows,windows=trials()
    grouped,difference=summarize(rows)
    print(json.dumps(dict(rows=rows,windows=windows,grouped=grouped,paired=difference,
          sha256=hashlib.sha256(BINARY.read_bytes()).hexdigest()),sort_keys=True,indent=2))
