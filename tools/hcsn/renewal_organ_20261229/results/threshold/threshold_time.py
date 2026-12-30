"""Two matching lookup tables. A timed crossover on independent synthetic inputs."""
from pathlib import Path
import sys,random,json,time,os
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from threshold_check import recover,lookup_table,need
def start():return time.perf_counter_ns(),time.thread_time_ns()
def end(t):return [a-b for a,b in zip(start(),t)]
def one(program,data):
    t=start()
    total=0
    for value,error in data:
        n=0
        def bit(k):
            nonlocal n
            n+=1
            return (value>=k)^(n==error)
        need(recover(program,bit)==value)
        total+=n
    return (total,*end(t))
def run():
    boot=[];policies=[]
    for alt in [False,True]:
        t=start()
        policies.append(lookup_table(128,alt))
        boot.append(end(t))
    receipts=[]
    for i in range(24):
        g=random.Random(47300129+i)
        cases=[(g.randrange(128),g.randrange(16)) for _ in range(4096)]
        a=g.randrange(2)
        seq=[a,1-a,1-a,a]
        receipts.append([[arm,*one(policies[arm],cases)] for arm in seq])
    sums=[[[sum(r[j] for r in pair if r[0]==arm) for j in range(1,4)] for arm in range(2)]
          for pair in receipts]
    totals=[[sum(pair[arm][j] for pair in sums) for j in range(3)] for arm in range(2)]
    wins=[sum(pair[1][j]<pair[0][j] for pair in sums) for j in range(3)]
    return dict(boot_wall_cpu_ns=boot,totals=totals,wins_of_24=wins,counts_wall_cpu=receipts)
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,separators=(',',':')))
