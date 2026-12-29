"""Reconstruct the decisions independently from the old, uninterrupted full replay."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from ..online_cell_20261228.controller import basic,belief,compact
from ..online_cell_20261228.replay import SIZES
from .store import read,check


KEYS = ('constant','markov','ema','rare','frequent','repeat')


def controls(y):
    d = basic(y)
    b = np.column_stack([d[k] for k in KEYS])
    k = compact(y)
    c = np.column_stack((b,k))
    return b,k,belief(b,y),belief(c,y)


def aggregate(rows):
    repos = sorted(set(r['repo'] for r in rows))
    names = list(rows[0]['loss'])
    a = {k:np.array([np.mean([r['loss'][k] for r in rows if r['repo']==repo])
                     for repo in repos]) for k in names}
    return {k:dict(macro=float(v.mean()),
              pooled=sum(r['n']*r['loss'][k] for r in rows)/sum(r['n'] for r in rows),
              chosen_better=int(np.sum(a['gated']<v-1.e-10)),
              chosen_worse=int(np.sum(a['gated']>v+1.e-10)),
              worst_loo=float(max(np.delete(a['gated']-v,i).mean() for i in range(len(v)))))
              for k,v in a.items()}


def review(panel_file,replays,output,size):
    root = output/size
    meta = json.loads((root/'run.json').read_bytes())
    panel = json.loads(panel_file.read_bytes())
    source = sha256(json.dumps([(r['repo'],r['workflow']) for r in panel]).encode()).hexdigest()
    check(meta['source']==source and meta['panel']==sha256(panel_file.read_bytes()).hexdigest()
          and meta['size']==size,'panel')
    base = json.loads((replays/(size+'.json')).read_bytes())
    check(base['panel']==meta['panel'] and base['parent']==meta['parent']
          and base['pin']==meta['drive'],'reference identity')
    with np.load(replays/(size+'.npz'),allow_pickle=False) as z:
        ref = {k:z[k] for k in ('weight','bias','inside','base','h')}
    for k,v in ref.items():
        check(sha256(v.tobytes()).hexdigest()==base['outputs'][k],'changed reference')
    offset = np.cumsum([0]+[len(r['y'])-1 for r in panel])
    obs = [np.array(r['y'],int) for r in panel]
    alt = [controls(y[:-1]) for y in obs]
    selected = np.ones(len(obs),dtype=bool)
    switched = set()
    predictions = [[] for _ in obs]
    v_count = a_count = roll = reuse = first = fresh = evidence = changes = 0
    maxdiff = {}
    def near(name,a,b):
        diff = float(abs(np.asarray(a)-np.asarray(b)).max())
        check(diff<2.e-5,name+' mismatch')
        maxdiff[name] = max(diff,maxdiff.get(name,0.))
    steps = meta['timeline']
    check(len(steps)==9,'timeline length')
    current = read(root,'version',0,steps[0]['version'],source)
    check(str(current['previous'])==str(current['receipt'])=='','parent pin')
    for j,event in enumerate(steps[:-1]):
        start,stop = 8+j*16,min(128,24+j*16)
        usage = read(root,'use',j,event['use'],source)
        nxt = read(root,'version',j+1,steps[j+1]['version'],source)
        check(str(usage['version'])==str(nxt['previous'])==event['version']
              and str(nxt['receipt'])==event['use'] and start==event['until']
              and steps[j+1]['until']==stop,'sequence')
        check(str(nxt['parent'])==str(current['parent'])==meta['parent'] and
              str(nxt['drive'])==str(current['drive'])==meta['drive'],'model changed')
        check(np.array_equal(current['selected'],usage['selected']) and
              np.array_equal(current['active'],usage['active']),'wrong receipt')
        check(current['history'].shape[1]==start and nxt['history'].shape[1]==stop
              and np.array_equal(nxt['history'][:,:start],current['history']),'prefix')
        for i,y in enumerate(obs):
            check(bool(current['active'][i])==(len(y)>start),'activity')
            if len(y)<=start:
                continue
            n = min(len(y),stop)-start
            s = slice(start-1,start+n-1)
            m = offset[i]+start-1
            v_count += 1
            a_count += int(selected[i])
            first += 1
            evidence += n
            fresh += n-1
            check(np.array_equal(nxt['labels'][i,:start+n],y[:start+n]) and
                  np.array_equal(nxt['observed'][i,:n],y[start:start+n]) and
                  bool(selected[i])==bool(usage['selected'][i]),'wrong observation or gate')
            near('h',nxt['history'][i,:start+n],ref['h'][i,:start+n])
            near('w',current['row'][i],ref['weight'][m])
            near('b',current['offset'][i],ref['bias'][m])
            candidate = np.sum(ref['h'][i,s]*ref['weight'][m],axis=1)+ref['bias'][m]
            parent = ref['base'][i,s,i%4]
            actual = candidate if selected[i] else parent
            near('first',usage['chosen'][i],actual[0])
            for kind,expect in [('candidate',candidate),('control',parent),('adopted',actual)]:
                near(kind,nxt[kind][i,:n],expect)
            act,control,cand = [nxt[k][i,:n].clip(0,1) for k in ('adopted','control','candidate')]
            changes += int(np.sum((act>=.5)!=(control>=.5)))
            b,k,bb,cc = alt[i]
            t = start-1
            compact_frozen = b[t]@cc[t,:6]+k[s]@cc[t,6:]
            constant = np.full(n,b[t]@bb[t])
            forecasts = dict(gated=act,always=cand,parent=control,compact=compact_frozen,
                             no_stem=constant,per_event=ref['inside'][offset[i]-7*i+t-7:offset[i]-7*i+t-7+n])
            predictions[i].append(forecasts)
            ytrue = y[start:start+n]
            # Independent gate calculation uses the reference predictions.
            better = np.sum((candidate.clip(0,1).astype(float)-ytrue)**2)<np.sum((parent.clip(0,1).astype(float)-ytrue)**2)
            if len(y)>stop:
                if selected[i] and not better:
                    roll += 1
                    switched.add(i)
                if not selected[i] and better:
                    check(i in switched,'impossible readoption')
                    reuse += 1
                selected[i] = better
        current = nxt
    check(not current['active'].any() and evidence==len(ref['inside'])==1805,'incomplete')
    rows = []
    for p,y,parts in zip(panel,obs,predictions,strict=True):
        losses = {}
        for k in parts[0]:
            pred = np.concatenate([s[k] for s in parts]).astype(float).clip(0,1)
            check(pred.shape==y[8:].shape and np.isfinite(pred).all(),'incomplete scores')
            losses[k] = float(np.square(pred-y[8:]).mean())
        rows.append(dict(repo=p['repo'],workflow=p['workflow'],n=len(y)-8,loss=losses))
    summary = aggregate(rows)
    check(abs(summary['per_event']['macro']-base['methods']['inside']['repository_mean'])<1e-8,
          'wrong frequency control')
    return dict(metadata=meta,new_processes=len(steps)*2-1,rows=v_count,selected=a_count,
                returned_to_parent=roll,readopted=reuse,first_decisions=first,subsequent=fresh,
                total=evidence,threshold_changes=changes,max_difference=maxdiff,
                summary=summary,streams=rows)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for k in ('panel','replay','output','dest'):
        p.add_argument(k,type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    a.dest.mkdir(exist_ok=True,parents=True)
    for size in a.sizes:
        r = review(a.panel,a.replay,a.output,size)
        print(size,r['max_difference'],{k:v['macro'] for k,v in r['summary'].items()},flush=True)
        (a.dest/(size+'.json')).write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
