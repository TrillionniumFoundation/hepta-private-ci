"""Sealed, label-free forward. Inputs are restricted to the two preregistered projections."""
from pathlib import Path
import sys,json,os
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_grid import sha,dump,norm,spans,write,need
from openpi_param import read,tablehash
from openpi_model import run
ARMS=['edited','first','initial','parent','sentence','private','literal','extract','fixed','erased','linear']
PAIRS=['edited/initial','edited/first','first/initial','edited/parent','edited/sentence','edited/private',
       'edited/literal','edited/extract','edited/fixed','edited/erased','edited/linear']
class Direct:
    def __init__(self,arr):
        self.values=arr
    def __getitem__(self,k):
        if not 0<=k<4096:raise IndexError
        return sum(v*((k>>i)&1) for i,v in enumerate(self.values))
def checked():
    files=json.loads((HERE/'openpi_program.json').read_bytes())
    for n,d in files.items():need(sha((HERE/n).read_bytes())==d,n)
    return sha(Path(__file__).read_bytes())
def load():
    ports=json.loads((HERE/'openpi_ports.json').read_bytes())
    banks={}
    for edition,name in [('initial','emit'),('first','one'),('edited','two')]:
        cells={n:ports[n]for n in ('subject','place','link','commit')}
        cells['emit']=ports[name]
        raw=read(cells)
        for k,v in cells.items():
            need(tablehash(raw[k])==v['short_sha'],'id')
        banks[edition]=raw
    banks['linear']={k:Direct(ports[k if k!='emit'else'two']['assignment']['coefficients'])for k in banks['edited']}
    return banks
def calc(text,arm,banks):
    selector='field' if arm in banks else arm
    return run(text,banks.get(arm,banks['edited']),selector)
def predict(row,banks):
    ss=row['sentence_texts'];ids=row['participants']
    need(set(row)=={'sentence_texts','participants'}and list(spans(ss))==ids,'projection')
    answers={};cost={}
    for a in ARMS:
        out,counts=calc(ss,a,banks)
        cost[a]=Counter({k:0 for k in ('subject','place','link','commit','emit')})
        for (k,v),n in counts.items():cost[a][k]+=n
        # Recompute from each strict prefix with no page size, future text or slot list.
        for t in range(1,len(ss)):
            q,_=calc(ss[:t],a,banks)
            n=len(spans(ss[:t]))
            need(q['events']==out['events'][:t]and len(q['rank'])==n,'prefix events')
            for j in range(n):
                need(q['rank'][j]==out['rank'][j][:t]and q['state'][j]==out['state'][j][:t+1],'prefix state')
            for j in range(n,len(ids)):
                need(not out['rank'][j][t-1]and out['state'][j][t]=='-','unseen')
        answers[a]=out
    need(answers['edited']==answers['linear'],'uncompiled direct control')
    for a in ('initial','first','parent'):
        for k in ('rank','state'):need(answers['edited'][k]==answers[a][k],'emission isolation')
    return answers,cost
def panel(raw,meta,folder,program,banks):
    need(sha(raw)==meta['projection']['sha256']and len(raw)==meta['projection']['bytes'],'inputs')
    out={a:[]for a in ARMS};usage={a:Counter() for a in ARMS}
    for line in raw.splitlines():
        y,c=predict(json.loads(line),banks)
        for a,z in y.items():
            out[a].append(dump(z));usage[a].update(c[a])
    need(all(len(v)==meta['counts']['pages'] for v in out.values()),'items')
    folder.mkdir(mode=0o700)
    h={a:write(folder/(a+'.jsonl'),b''.join(rows))['sha256']for a,rows in out.items()}
    b=dump(dict(program=program,input=sha(raw),outputs=h))
    write(folder/'seal.json',b)
    return dict(seal=sha(b),input=sha(raw),order_commit=meta['order_commit']),usage
def main(dev,test,dest):
    program=checked()
    plan=dict(program=program,arms=ARMS,causal=ARMS,comparisons=PAIRS)
    meta=json.loads((HERE/'openpi_projection.json').read_bytes())
    banks=load()
    dest.mkdir(mode=0o700)
    price={}
    for split,p in [('dev',dev),('test',test)]:
        plan[split],price[split]=panel(p.read_bytes(),meta[split],dest/split,program,banks)
    write(dest/'usage.json',dump(price))
    write(dest/'release.json',dump(plan))
    return plan
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True))
