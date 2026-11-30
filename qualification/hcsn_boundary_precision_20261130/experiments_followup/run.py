"""Run each independent seed/receiver once and retain all process clocks."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys
import time

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--jobs",type=int,default=2)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    work=[(s,k) for s in (17,41,73) for k in ("physical","price_off","passive","lif")]
    work.append((17,"raw"))
    def run(item):
        s,k=item
        start=time.perf_counter()
        name=f"{k}_{s}.json"
        subprocess.run([sys.executable,str(Path(__file__).with_name("study.py")),"--seed",str(s),
            "--arm",k,"--data",str(a.data),"--out",str(a.out/name)],check=True)
        return dict(seed=s,arm=k,file=name,external_process_seconds=time.perf_counter()-start)
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:clocks=list(pool.map(run,work))
    (a.out/"processes.json").write_text(json.dumps(clocks,indent=2)+"\n")

if __name__=="__main__":main()
