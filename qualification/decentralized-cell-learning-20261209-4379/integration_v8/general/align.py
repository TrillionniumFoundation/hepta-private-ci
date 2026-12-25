"""Record protocol interventions separately from new supervision."""
from test_new import *
from learner import paired
TAGS={'claude-3-7-sonnet-20250219':'c','gpt-4.1-2025-04-14':'f','o4-mini-2025-04-16':'o'}
def norm(row,dm,strip,expand,audit):
    v=list(mapped(row,dm,Counter()))
    prefix0=v[0]
    assert prefix0[1]=='reply'and not prefix0[0][4]
    # Only adjust prefix information already visible to the next decision.
    # Keys represent all visible actions in prior bundles, including unscored siblings.
    lengths=[];extra=Counter()
    for x in row['messages']:
        if x['role']!='assistant':continue
        if x.get('tool_calls'):
            names=[r['name']for r in x['tool_calls']]
            assert names[0]!='think'
            lengths.append([s for s in names if s!='think'])
        elif x.get('content'):lengths.append(['reply'])
    assert [items[0]for items in lengths]==[a for px,a in v]
    hist=[];n=0
    for j,((px,a),siblings) in enumerate(zip(v,lengths)):
        if strip and j==0:continue
        b,_,l,_,u,_=px
        history=tuple(hist)
        if not strip and not expand:assert px==(b,hist[-1]if hist else 'start',l,history,u,n)
        new=(b,hist[-1] if hist else 'start',l,history,u,n)
        audit['concurrent']+=int(len(siblings)>1)
        audit['surplus']+=len(siblings)-1
        yield new,a,len(siblings)
        prior=siblings if expand else [a]
        hist.extend(prior)
        n=n+len(prior)if a!='reply'else 0
def newrows(dm,strip=True,expand=True):
    lookup=groups();rows=[];audit=Counter()
    for t,p,why,row in iterate(dm):
        split=lookup.get(p,'unlinked')
        if split=='unlinked':continue
        ep=(p,TAGS[t],row['task_id'],row['trial'])
        for j,(prefix,a,n)in enumerate(norm(row,dm,strip,expand,audit)):
            rows.append((split,dm,ep,j,prefix,a,n))
    return rows
def run():
    heads=fit();out={};overall=defaultdict(lambda:defaultdict(dict))
    for dm,(acts,models)in heads.items():
        roster_cache[dm]=acts+(['get_flight_status']if dm=='airline'else[])
        out[dm]={}
        samples=defaultdict(list);diagnostic={}
        for t,p,why,row in iterate(dm):
            if groups0.get(p)!='test':continue
            ep=(p,TAGS[t],row['task_id'],row['trial'])
            for strip in (False,True):
                for expand in (False,True):
                    key=f'strip{int(strip)}_bundle{int(expand)}'
                    for j,(px,a,n)in enumerate(norm(row,dm,strip,expand,Counter())):
                        if j==0 and not strip:continue
                        samples[key].append(('test',dm,ep,j,px,a,n))
        for key,z in samples.items():
            X=design(z);y=np.array([acts.index(r[5])if r[5] in acts else -1 for r in z])
            ep=[r[2]for r in z];single=np.array([r[6]==1 for r in z])
            value={}
            for m,W in models.items():
                a=(X@W).argmax(1)
                v=score(ep,y,a,acts.index('reply'))
                overall[key][m].update(v.pop('by'))
                if key=='strip0_bundle0':
                    t0=json.loads((ROOT/'test.json').read_text())['domains'][dm]['test']['after_open'][m]
                    assert v['correct']==t0['correct'] and abs(v['balanced']-t0['balanced'])<1.e-11
                v.update(singleton_correct=int(((a==y)&single).sum()),concurrent_correct=int(((a==y)&~single).sum()))
                value[m]=v
            diagnostic[key]=dict(rows=len(z),multi=int((~single).sum()),no_ground_truth_class=int((y<0).sum()),
                                 impossible_exact_episode=len({r[2]for r,i,j in zip(z,single,y)if not i or j<0}),
                                 metrics=value)
        out[dm]=diagnostic
    glob={k:{m:np.mean(list(a.values()))for m,a in z.items()}for k,z in overall.items()}
    print(glob)
    (ROOT/'align.json').write_text(json.dumps(dict(results=out,summary=glob,plan=sha((ROOT/'align_plan.json').read_bytes())),indent=1,sort_keys=True)+'\n')
if __name__=='__main__':
    groups0=groups();run()
