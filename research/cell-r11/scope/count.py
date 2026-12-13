"""Check the six-source inventory against every reachable path and summarize it."""
import hashlib,csv,json,sys,gzip,collections
from pathlib import Path
from source9 import enumerate_data,exts
def main(p):
    types=enumerate_data(p/'data')
    with gzip.open(p/'sources.csv.gz','rt') as f:
        register={r['oid']:r for r in csv.DictReader(f)}
    assert types.keys()==register.keys()
    assert all(sorted(types[h])==r['ext'].split(',') for h,r in register.items())
    summary={}
    for typ in ['union',*exts]:
        subset=[r for h,r in register.items() if typ=='union' or typ in types[h]]
        summary[typ]=dict(objects=len(subset),bytes=sum(int(r['bytes'])for r in subset),lines=sum(int(r['lines'])for r in subset))
    lookup=collections.defaultdict(set)
    with gzip.open(p/'data/pairs.jsonl.gz','rt') as f:
        for row in f:
            path,mode,oid,n=json.loads(row)
            if oid in register:lookup[oid].add(path)
    report=collections.defaultdict(list)
    for h,r in register.items():
        for k,v in json.loads(r['terms']).items():
            if k in ['CellFunctionalRoleV1','SharedTerminalRuntimeHandleV1','prepare_cell_step','commit_cell_step','hepta.hia.program.v8','AgentdSharedReplayHostV1','train_partitioned_bound_v3','learned_cell_operation_owner']:
                report[k].append((h,v,sorted(lookup[h])))
    summary['matched']={k:len(v)for k,v in report.items()}
    (Path(__file__).parent/'terms.json.gz').write_bytes(gzip.compress(json.dumps(report,sort_keys=True,separators=(',',':')).encode(),mtime=0))
    summary['digests']={}
    for key in ['current.tsv','data/pairs.jsonl.gz','data/heads.csv.gz','data/paths.csv.gz','sources.csv.gz']:
        summary['digests'][key]=hashlib.sha256((p/key).read_bytes()).hexdigest()
    (Path(__file__).parent/'totals.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(summary)
if __name__=='__main__':main(Path(sys.argv[1]))
