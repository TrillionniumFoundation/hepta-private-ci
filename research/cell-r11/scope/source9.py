"""Read all versions with six source suffixes. This is a lexical inventory, not a call graph."""
import sys,ast,gzip,hashlib,csv,re,json,subprocess,time
from pathlib import Path
from collections import Counter,defaultdict
from audit import Git,read_csv
base=Path(__file__).resolve().parent
exts=('rs','py','toml','md','hepta','hia')
token=re.compile(rb'\b(?:AgentdSharedReplayHostV1|SharedTerminalRuntimeHandleV1|CellRole|CellRoleV[0-9]|CellType|DecisionCell|PopulationV2|CellTypeV[0-9]|prepare_cell_step|commit_cell_step|enter_cell_step|decide_cell|freeze_terminal_cell_from_owner_v1|freeze_partitioned_terminal_cell_from_owner_v2|train_partitioned_bound_v3|learned_cell_operation_owner|LearnedCellOperationOwner|[A-Za-z_]+[Cc]ell[Rr]ole[V0-9]*|hepta\.hia\.program\.v8|PERC|PRED|CTRL|VERIFY|LEARN|ACT|MEM)\b')
def enumerate_data(root):
    urls=defaultdict(set)
    for l in gzip.open(root/'pairs.jsonl.gz'):
        path,m,i,n=json.loads(l);x=path.rsplit('.',1)[-1].lower()
        if x in exts:urls[i].add(x)
    return urls
def main(repo,folder):
    t=time.time();types=enumerate_data(base/'data')
    oms={x['oid']:int(x['bytes']) for x in read_csv(base/'data/objects.csv.gz')}
    git=Git(repo)
    folder.mkdir(exist_ok=True,parents=True)
    print("sources",len(types),sum(oms[o] for o in types),flush=True)
    files=[]
    for x in ('hia','hepta','rs','py','md','toml'):
        q=[o for o in sorted(types) if x==min(types[o],key=exts.index)]
        for j in range(0,len(q),1500):
            f=folder/f'{x}-{j:05}.csv';ids=q[j:j+1500]
            files.append(f)
            if f.exists() and [r[0] for r in csv.reader(f.open())]==ids:continue
            git.fetch(ids)
            with f.with_suffix('.new').open('w') as handle:
                wr=csv.writer(handle)
                for i in ids:
                    b=git.read(i,'blob');assert len(b)==oms[i]
                    terms=Counter(t.decode('ascii')for t in token.findall(b))
                    wr.writerow([i,','.join(sorted(types[i])),hashlib.sha256(b).hexdigest(),len(b),b.count(b'\n')+int(bool(b) and not b.endswith(b'\n')),json.dumps(terms,separators=(',',':'),sort_keys=True)])
            git.close();f.with_suffix('.new').replace(f)
            print(x,j,len(ids),round(time.time()-t,1),flush=True)
    assert git.refs()==git.inventory
    with (base/'sources.csv.gz').open('wb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0) as out:
        out.write(b'oid,ext,sha256,bytes,lines,terms\r\n')
        for f in files:out.write(f.read_bytes())
    print('verified',len(files),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
