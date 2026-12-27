"""Count the frozen research commit lines. Optionally check every parent with local repositories."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys


def check(v):
    if not v:
        raise ValueError("invalid research history")


def history(items,repositories=()):
    check(len(items)==2 and len(repositories) in (0,2))
    times = []
    counts = []
    for i,record in enumerate(items):
        prev = record["base"]
        visited = {prev}
        for sha,date in record["commits"]:
            check(len(sha)==40 and sha not in visited and int(sha,16)>=0)
            moment = datetime.fromisoformat(date.replace("Z","+00:00"))
            if repositories:
                answer = subprocess.check_output(["git","-C",str(repositories[i]),"show","-s",
                                                  "--format=%H %P %ct",sha]).decode().split()
                check(answer==[sha,prev,str(int(moment.timestamp()))])
            times.append(moment)
            visited.add(sha)
            prev = sha
        check(record["tip"]==prev)
        counts.append(len(visited)-1)
    times.sort()
    return dict(counts=counts,first=times[0].isoformat(),last=times[-1].isoformat(),
                max_interval_seconds=int(max(b-a for a,b in zip(times,times[1:])).total_seconds()),
                counts_utc=Counter(a.strftime("%Y-%m-%dT%H") for a in times))


if __name__=="__main__":
    data = json.loads(Path(__file__).with_name("commits_20h.json").read_bytes())
    print(json.dumps(history(data,sys.argv[1:]),sort_keys=True,separators=(",",":")))
