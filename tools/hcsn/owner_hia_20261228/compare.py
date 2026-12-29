"""Cross-check only actual Rust records. Require both SHA-256s before using full vectors."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from verify import verify,head_arrays,same,oracle,METHODS
from pack import unpack,MODES
from stage import require,digest,B,Q,PARENT
from archive import gate_words,RADIUS
from decision import score,certify

VISIBLE=('first_active_q24','first_parent_q24','first_prediction_q24','last_parent_q24')
LIMIT=1e-4
FIELDS=('hidden','parent','candidate','logits','previous')


def peak(a,b):
    return float(np.max(np.abs(np.asarray(a)-np.asarray(b))))


def rust_fields(task,expected,r,h):
    y=task['y']
    take=all(b<a for a,b in zip(*r['qualify']))
    require(type(r['take'])==bool and r['take']==take,'Rust gate and visible metrics')
    require(r['active']==(r['candidate'] if take else PARENT) and
            r['changed']==expected['changed'] and r['repo']==task['repo'] and r['split']==[8,12],
            'Rust identity or timing')
    require(r['first_prediction_q24']==2*r['last_parent_q24']-Q,'Rust previous read')
    e=r['estimates']
    require(set(e)==set(METHODS) and e['admit']==e['always' if take else 'never'] and
            e['admit'][0]*Q==r['first_active_q24'] and e['never'][0]*Q==r['first_parent_q24'] and
            e['readonly']==[(q+r['prior'])/2 for q in e['never']],'Rust choices')
    for k in METHODS:
        if k in ('last','constant','laplace'):
            require(e[k]==h['estimates'][k],'simple estimate')
        require(peak(score(e[k],y[9:16]),r['test'][k])<3e-15,'Rust test score')
    return dict(same={k:r[k]==h[k] for k in
                ('inputs','take','prior','active','candidate','hidden','logits')},
                difference_q24={k:h[k]-r[k] for k in VISIBLE},
                qualification_max=peak(r['qualify'],h['qualify']),
                estimate_max={k:peak(e[k],h['estimates'][k]) for k in METHODS},
                score_max={k:peak(r['test'][k],h['test'][k]) for k in METHODS})


def mirror_check(task,r,stream,base,child,h):
    parent=oracle(h,*base)
    candidate=oracle(h,*child)[:,0]
    active=parent.copy()
    if r['take']:
        active[8:,8]=candidate[8:]
    facts=dict(hidden_sha256=digest(h),logits_sha256=digest(active))
    facts.update(hidden_match=facts['hidden_sha256']==r['hidden'],
                 logits_match=facts['logits_sha256']==r['logits'])
    a=parent[3:7,8].tolist()
    b=candidate[3:7].tolist()
    y=task['y'][4:8]
    verdict=certify(a,b,y,gate_words(a,b,y))
    facts.update(qualification_max=peak(r['qualify'],verdict['qualify']),
                 displayed_max_q24=max(int(peak(e[8:15],np.array(r['estimates'][k])*Q))
                     for k,e in [('never',parent[:,8]),('admit',active[:,8]),('always',candidate)]))
    if not (facts['hidden_match'] and facts['logits_match']):
        return facts,None
    require(verdict['decision']==r['take'] and facts['qualification_max']<3e-15 and
            facts['displayed_max_q24']==0 and int(parent[7,8])==r['last_parent_q24'],
            'Rust metrics or prediction inconsistent with matched mirror')
    previous=np.zeros((16,8),dtype='<i8')
    previous[1:,:4]=2*active[:-1,8:12]-Q
    previous[1:,4:]=active[:-1,4:8]
    fields=dict(hidden=h,parent=parent,candidate=candidate,logits=active,previous=previous)
    diffs={}
    for name,data in fields.items():
        archive={'hidden':'h','candidate':'candidate_q24'}.get(name,name)
        start=3 if name=='candidate' else 0
        vals=np.asarray([row[archive] for row in stream[start:]],dtype='<i8')
        diffs[name]=np.abs(vals-data[start:])
    reported={name:dict(count=int(d.size),different=int(np.count_nonzero(d)),max_q24=int(d.max()),
              over_tolerance=int(np.count_nonzero(d>LIMIT*Q)),
              max_each_step=([None]*3 if name=='candidate' else [])+
                  np.max(d.reshape(len(d),-1),axis=1).tolist()) for name,d in diffs.items()}
    qmax=max(int(diffs['parent'][3:7,8].max()),int(diffs['candidate'][:4].max()))
    return facts,dict(fields=reported,qualification_q24=qmax,inside_box=qmax<=RADIUS,
                      exact_rust_qualification=verdict)


def compare(repo,directory,rust,partial=False):
    panel,target,streams,reports,_=verify(repo,directory)
    arrays=unpack(directory,streams,reports)
    base,children=head_arrays(target)
    raw=rust.read_bytes().splitlines()
    require(0<len(raw)<=B and (partial or len(raw)==B),'missing Rust records')
    records=[]
    for i,line in enumerate(raw):
        r=json.loads(line)
        t=panel[i]
        h=reports[i]
        s=sum(t['y'][:4])
        entry=target['rows'][s]
        visible=rust_fields(t,entry,r,h)
        mirror={}
        accepted=None
        for mode in MODES:
            mirror[mode],hit=mirror_check(t,r,streams[i],base,children[s],arrays[mode][i])
            if hit is not None:
                require(accepted is None or same(accepted,hit),'conflicting mirror')
                accepted=hit
        require(visible['same']['inputs'] and visible['same']['candidate'],'experiment mismatch')
        records.append(dict(repo=t['repo'],source_sha256=sha256(line).hexdigest(),visible=visible,
                            mirrors=mirror,matched=accepted))
    full=[r['matched'] for r in records if r['matched'] is not None]
    fields={}
    for name in FIELDS:
        entries=[r['fields'][name] for r in full]
        if entries:
            counts={k:sum(x[k] for x in entries) for k in ('count','different','over_tolerance')}
            maximum=max(x['max_q24'] for x in entries)
            fields[name]=dict(**counts,max_q24=maximum,max_real=maximum/Q)
    seen=[r['visible'] for r in records]
    agree={k:sum(r['same'][k] for r in seen) for k in seen[0]['same']}
    peaks=dict(selected_readouts_q24=max(abs(v) for r in seen for v in r['difference_q24'].values()),
               estimate=max(max(r['estimate_max'].values()) for r in seen),
               metric=max(max(r['score_max'].values()) for r in seen),
               qualification=max(r['qualification_max'] for r in seen))
    paired={m:sum(r['mirrors'][m]['hidden_match'] and r['mirrors'][m]['logits_match']
                  for r in records) for m in MODES}
    passed=(len(full)==len(raw)==B and all(agree[k]==B for k in agree if k not in ('hidden','logits'))
            and all(r['inside_box'] for r in full) and all(x['over_tolerance']==0 for x in fields.values())
            and peaks['selected_readouts_q24']/Q<=LIMIT and max(peaks[k] for k in
                ('estimate','metric','qualification'))<=LIMIT)
    return dict(compared=len(records),expected=B,agreed=agree,visible_max=peaks,
                matched_reconstructions=paired,dual_hash_verified=len(full),full_vector=fields,
                robust_box_count=sum(r['inside_box'] for r in full),tolerance=LIMIT,
                max_qualification_q24=max((r['qualification_q24'] for r in full),default=None),
                complete_pass=passed,records=records)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('repo','directory','rust'):
        p.add_argument(k,type=Path)
    p.add_argument('--partial',action='store_true')
    a=p.parse_args()
    result=compare(a.repo,a.directory,a.rust,a.partial)
    print(json.dumps(result,indent=2,allow_nan=False))
    if not result['complete_pass'] and not a.partial:
        raise SystemExit(1)
