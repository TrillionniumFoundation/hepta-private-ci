"""Keep a single low-priority supplementary training job and preserve actual per-attempt timing."""
import datetime,json,subprocess,sys,time
from pathlib import Path


if __name__=="__main__":
    data=Path(sys.argv[1]);out=Path(sys.argv[2]);here=Path(__file__).resolve().parent
    for seed in (17,41,73):
        for arm in (("physical","lif") if seed==41 else ("lif","physical")):
            dest=out/f"{arm}-{seed}.json"
            while not dest.is_file():
                start=time.perf_counter()
                run=subprocess.run(["taskset","-c","6",sys.executable,str(here/"wiki_shortcut.py"),
                   str(data),str(here/"receiver.json"),arm,str(seed),str(dest)])
                with (out/"attempts.jsonl").open("a") as f:
                    f.write(json.dumps({"seed":seed,"arm":arm,"returncode":run.returncode,
                      "ended_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      "seconds_including_queue":time.perf_counter()-start})+"\n")
                if run.returncode not in (0,-9):raise RuntimeError(run.returncode)
                if run.returncode:time.sleep(5)
