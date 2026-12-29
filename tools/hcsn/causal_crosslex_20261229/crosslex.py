"""Dense 256-byte conditional probabilities on five already-used development files."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
PIN='dc855f5a501aade061dffc5b3467504e1c935d6db480b6d97878f0fbec272e2b'
sys.path.insert(0,str(ROOT.parent/'causal_lag2_audit_20261229'))
from replay import make_parent,index_stream,need,sha,TARGETS,RATES,check_files

METHODS=('edited','direct','absent','frozen','uniform_prior','ppm_c','ppm_d','ppm_c_absent')
LAGS=('0','32','128','256','all')


def sources(folder):
    ledger=(ROOT/'FREEZE.sha256').read_bytes()
    need(sha(ledger)==PIN,'frozen design')
    for line in ledger.decode('utf8').splitlines():
        h,f=line.split('  ')
        need(sha((ROOT/f).read_bytes())==h,'protocol hash')
    spec=json.loads((ROOT/'INPUTS.json').read_bytes())
    previous=json.loads((ROOT.parent/'causal_language_20261229/sources.json').read_bytes())
    need(len(spec['development'])==5 and spec['repo']==previous['repo']
         and spec['commit']==previous['commit'],'source identity')
    records=[]
    for row,stem in zip(spec['development'],previous['development'],strict=True):
        need(row['file']==stem+'.hepta' and [row['blob'],row['size']]==previous['blobs'][stem],
             'development whitelist')
        src=folder/row['file']
        need(not src.is_symlink() and src.resolve().parent==folder.resolve(),'source record')
        data=src.read_bytes()
        need(row['size']==len(data) and hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()
             ==row['blob'],'file bytes')
        blocks=[data[i:i+385] for i in range(0,len(data)-384,385)]
        records.append((row,blocks))
    need([len(x) for _,x in records]==[2,129,209,232,105],'window sizes')
    return records


class Counts:
    """Order 0..5, all suffixes updated. A fresh suffix argument marks a segment boundary."""
    def __init__(self):
        self.rows={}
        self.cells=0

    def append(self,tail,y):
        for k in range(min(5,len(tail))+1):
            key=tail[-k:] if k else b''
            row=self.rows.setdefault(key,{})
            if y not in row:
                self.cells+=1
            row[y]=row.get(y,0)+1

    def feed(self,segment):
        for j,y in enumerate(segment):
            self.append(segment[max(0,j-5):j],y)

    def context(self,tail):
        return [self.rows.get(tail[-k:] if k else b'',{}) for k in range(min(5,len(tail))+1)]


def ppm(high_to_low):
    # Full coding exclusion. Empty rows transfer all residual mass.
    c=np.zeros(256)
    d=np.zeros(256)
    unassigned=set(range(256))
    pc=pd=1.
    for row in high_to_low:
        if not row:continue
        seen=unassigned.intersection(row)
        kinds=len(seen)
        if not kinds:continue
        n=sum(row[ch] for ch in seen)
        last=kinds==len(unassigned)
        # If every remaining symbol already occurs, no escape remains.
        div_c=pc/(n if last else n+kinds)
        div_d=pd/(2*n-kinds if last else 2*n)
        for ch in seen:
            c[ch]=div_c*row[ch]
            d[ch]=div_d*(2*row[ch]-1)
        if last:return c,d
        pc=div_c*kinds
        pd=div_d*kinds
        unassigned.difference_update(seen)
    left=len(unassigned)
    c[c==0]=pc/left
    d[d==0]=pd/left
    return c,d


def forecast(prior,both,common):
    # Full vectors, not target entries. No current label available to this routine.
    a=np.empty((len(METHODS),256))
    a[0],a[1]=prior
    a[2]=a[3]=prior[0]
    a[4].fill(1/256)
    use=np.array([0,1,4])
    for k in range(1,len(both)):
        rate=RATES[k-1]
        for rows,indices in ((both,use),(common,2)):
            row=rows[k]
            if not row:continue
            counts=np.zeros(256)
            for byte,count in row.items():
                counts[byte]=count
            a[indices]=(a[indices]*rate+counts)/(rate+sum(row.values()))
    a[5],a[6]=ppm(reversed(both))
    a[7]=ppm(reversed(common))[0]
    return a


def block_scores(block,index,tables):
    data=block[64:]
    left=Counts()
    left.feed(block[:64])
    local=Counts()
    left.feed(data[:1])
    local.feed(data[:1])
    keys=index_stream(index,data[:-1])
    losses=np.empty((320,len(METHODS)))
    low=1.
    error=0.
    for t,key in enumerate(keys):
        suffix=data[max(0,t-4):t+1]
        forecasted=forecast(tables[:,key],left.context(suffix),local.context(suffix))
        low=min(low,float(forecasted.min()))
        error=max(error,float(abs(forecasted.sum(1)-1).max()))
        y=data[t+1]
        losses[t]=-np.log(forecasted[:,y])
        left.append(suffix,y)
        local.append(suffix,y)
    need(low>0 and error<1e-12 and np.isfinite(losses).all(),'invalid probability')
    values=np.stack([losses[a:b].mean(0) for a,b in TARGETS])
    return values,(low,error,len(left.rows),left.cells,len(local.rows),local.cells)


def compare(perfile):
    scores=np.stack([np.mean(s,axis=0) for s in perfile])
    all_windows=np.concatenate(perfile).mean(axis=0)
    output={}
    for i,k in enumerate(LAGS):
        arms={}
        for j,m in enumerate(METHODS):
            delta=scores[:,i,0]-scores[:,i,j]
            leave=[float(np.delete(delta,r).mean()) for r in range(len(delta))]
            arms[m]=dict(file_nats=float(scores[:,i,j].mean()),file_bpb=float(scores[:,i,j].mean()/math.log(2)),
                         window_nats=float(all_windows[i,j]),candidate_minus_arm_nats=float(delta.mean()),
                         candidate_minus_arm_bpb=float(delta.mean()/math.log(2)),
                         candidate_wins=int(np.sum(delta<0)),candidate_losses=int(np.sum(delta>0)),
                         delete_one_min=float(min(leave)),delete_one_max=float(max(leave)))
        output[k]=arms
    return output


def evaluate(folder):
    rows=sources(folder)
    check_files()
    f,tables,physical=make_parent()
    tables=np.array(tables)
    outputs=[]
    files=[]
    full=[]
    stats=[]
    for source,blocks in rows:
        values=[]
        for b in blocks:
            v,diagnostics=block_scores(b,f.index,tables)
            values.append(v)
            stats.append(diagnostics)
        batch=np.stack(values)
        outputs.append(batch)
        full.extend(blocks)
        files.append(dict(file=source['file'],windows=len(blocks),unique=len(set(blocks)),
                    remainder=source['size']%385,
                    tail=dict(zip(METHODS,batch[:,3].mean(0).tolist(),strict=True)),
                    whole=dict(zip(METHODS,batch[:,4].mean(0).tolist(),strict=True))))
    extremes=np.max(stats,axis=0)
    return dict(freeze_sha256=PIN,profile=physical,files=files,windows=len(full),unique=len(set(full)),
        unique_prefixes=len(set(b[:64] for b in full)),unique_common=len(set(b[64:] for b in full)),
        targets=320*len(full),tail_targets=64*len(full),per_method_full_distributions=320*len(full),
        total_full_distributions=320*len(full)*len(METHODS),
        min_probability=float(np.min(stats,axis=0)[0]),max_mass_error=float(extremes[1]),
        max_contexts=int(extremes[2]),max_count_cells=int(extremes[3]),
        max_without_support_contexts=int(extremes[4]),max_without_support_cells=int(extremes[5]),
        metrics=compare(outputs),actions=0,authority='DENY_ALL',scope='prior development files only')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('development_dir',type=Path)
    print(json.dumps(evaluate(ap.parse_args().development_dir),sort_keys=True,indent=2,allow_nan=False))
