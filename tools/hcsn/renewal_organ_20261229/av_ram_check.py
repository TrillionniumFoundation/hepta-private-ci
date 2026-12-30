"""Smoke check of the non-persistent variant, including absence of cross-process state."""
from pathlib import Path
from hashlib import sha256
import subprocess
import json
from av_cell_relaxed_check import parse_patch,inspect_rows,require

ROOT=Path(__file__).resolve().parent
EXE=ROOT/'target/debug/examples/av_cell_ram'


def main():
    p=parse_patch()
    events=[dict(id=i+1,pitch=i%7) for i in range(49)]
    def run(batch):
        data=json.dumps(dict(permutation=p,generation=1,events=batch))
        r=subprocess.run([str(EXE)],cwd=ROOT,capture_output=True,text=True,input=data,timeout=30,check=True)
        return json.loads(r.stdout)
    z=run(events+[events[0]])
    require(z['ok'] and z['calls']==49 and z['rows'][-1]['replayed'],'replay within batch')
    old,_,_,error=inspect_rows(z['rows'][:-1],p,z['tau_us'])
    require(not error and list(map(int,z['final']['trace_q61']))==old,'RAM state')
    fresh=run([])
    require(fresh['final']['sequence']==0,'process must start empty')
    src=ROOT/'hepta-neuron/examples/av_cell_ram.rs'
    print(json.dumps(dict(exact=49,within_batch_replayed=1,next_process_sequence=0,
        source_sha256=sha256(src.read_bytes()).hexdigest(),
        runner_sha256=sha256(Path(__file__).read_bytes()).hexdigest()),indent=2,sort_keys=True))


if __name__=='__main__':
    main()
