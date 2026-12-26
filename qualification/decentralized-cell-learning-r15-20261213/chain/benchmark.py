"""Interleaved CPU/wall time of the log, V2 projection and independent check."""
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from paired import rows_from_csv
from protocol import chain_source, initialize, key, project, request, require
from roster import FAMILY, SOURCE, USE, SPEC


def run(chain, rows, batch):
    cpu, wall = process_time_ns(), perf_counter_ns()
    with TemporaryDirectory() as temp:
        base = Path(temp)/'ledger'
        initialize(base,FAMILY)
        require(request(base,FAMILY,['reserve',0,SPEC])[0]=='reserved', 'reserve')
        for i in range(0,len(rows),batch):
            status, _ = request(base,FAMILY,['grades',0,SOURCE,USE,i,rows[i:i+batch]])
            require(status=='graded','commit')
        decision = project(chain,request(base,FAMILY,['read',0])[1])
        storage = sum(p.stat().st_size for p in base.iterdir())
    return key(decision), [batch,process_time_ns()-cpu,perf_counter_ns()-wall,storage]


if __name__ == '__main__':
    backend = chain_source(sys.argv[1])
    data, _, _ = rows_from_csv(Path(sys.argv[2]))
    measures, signatures = [], set()
    for i in range(9):
        for size in ((1,44) if i%2==0 else (44,1)):
            identity, row = run(backend,data,size)
            signatures.add(identity)
            measures.append(row)
    require(len(signatures)==1,'inconsistent replay')
    medians = {s: [median(row[i] for row in measures if row[0]==s) for i in (1,2,3)] for s in (1,44)}
    print(json.dumps(dict(batch_cpu_ns_wall_ns_final_file_bytes=measures, medians=medians,
                          decision=signatures.pop()), indent=2))
